"""Database connection and persistence helpers for Last Arc Toolkit."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import logging
from pathlib import Path
from threading import Lock
from typing import Any
from weakref import WeakSet

from sqlalchemy import Engine, create_engine, event, inspect, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool, QueuePool, StaticPool

from lastarctoolkit.database.models.base import Base
from lastarctoolkit.database.models.book_models import Book
from lastarctoolkit.shared.settings import settings

logger = logging.getLogger(__name__)

DEFAULT_DATABASE_URL = settings.lastarc_database_url

if not DEFAULT_DATABASE_URL:
    logger.info(
        "Empty Database URL, falling back to default sqlite:///lastarctoolkit.db"
    )
    DEFAULT_DATABASE_URL = "sqlite:///lastarctoolkit.db"

DEFAULT_POOL_SIZE = settings.lastarc_db_pool_size
DEFAULT_MAX_OVERFLOW = settings.lastarc_db_max_overflow
DEFAULT_POOL_TIMEOUT = settings.lastarc_db_pool_timeout
DEFAULT_POOL_RECYCLE = settings.lastarc_db_pool_recycle
DEFAULT_POOL_PRE_PING = settings.lastarc_db_pool_pre_ping
DEFAULT_POOL_USE_LIFO = settings.lastarc_db_pool_use_lifo
DEFAULT_ECHO_POOL = settings.lastarc_db_echo_pool
DEFAULT_USE_NULL_POOL = settings.lastarc_db_use_null_pool
DEFAULT_DISABLE_PREPARED_STATEMENTS = (
    settings.lastarc_db_disable_prepared_statements
)
DEFAULT_STATEMENT_TIMEOUT_MS = settings.lastarc_db_statement_timeout_ms
DEFAULT_IDLE_IN_TRANSACTION_TIMEOUT_MS = (
    settings.lastarc_db_idle_in_transaction_timeout_ms
)


def _normalize_url(url: str) -> str:
    if url.startswith("postgres://"):
        url = f"postgresql://{url.removeprefix('postgres://')}"
    if url.startswith("postgresql://"):
        rest = url.removeprefix("postgresql://")
        try:
            import psycopg  # noqa: F401
        except ModuleNotFoundError:
            url = f"postgresql+psycopg2://{rest}"
        else:
            url = f"postgresql+psycopg://{rest}"
    return url


def _configure_sqlite_connection(
    dbapi_connection: Any, _connection_record: Any
) -> None:
    # Disable pysqlite's implicit transaction management so SQLAlchemy controls
    # explicit BEGIN/COMMIT/ROLLBACK boundaries and SAVEPOINTs nest inside a
    # real outer transaction instead of committing on RELEASE.
    dbapi_connection.isolation_level = None
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
    finally:
        cursor.close()


def _begin_sqlite_transaction(conn: Any) -> None:
    raw_conn = getattr(conn.connection, "driver_connection", None)
    if raw_conn is None or not getattr(raw_conn, "in_transaction", False):
        conn.exec_driver_sql("BEGIN")


def _build_postgres_connect_args(
    normalized_url: str,
    existing_connect_args: dict[str, Any] | None = None,
    *,
    statement_timeout_ms: int = DEFAULT_STATEMENT_TIMEOUT_MS,
    idle_in_transaction_timeout_ms: int = DEFAULT_IDLE_IN_TRANSACTION_TIMEOUT_MS,
    disable_prepared_statements: bool = DEFAULT_DISABLE_PREPARED_STATEMENTS,
) -> dict[str, Any]:
    """Build PostgreSQL driver ``connect_args`` with safety timeouts and PgBouncer support."""

    connect_args = dict(existing_connect_args or {})

    option_tokens: list[str] = []
    existing_options = str(connect_args.get("options") or "").strip()
    if existing_options:
        option_tokens.append(existing_options)

    if (
        statement_timeout_ms > 0
        and "statement_timeout" not in existing_options
    ):
        option_tokens.append(f"-c statement_timeout={int(statement_timeout_ms)}")
    if (
        idle_in_transaction_timeout_ms > 0
        and "idle_in_transaction_session_timeout" not in existing_options
    ):
        option_tokens.append(
            f"-c idle_in_transaction_session_timeout={int(idle_in_transaction_timeout_ms)}"
        )

    if option_tokens:
        connect_args["options"] = " ".join(option_tokens)

    # psycopg3 enables server-side prepared statements automatically; disable them
    # when running behind PgBouncer / Supabase Transaction Mode (:6543).
    if (
        disable_prepared_statements
        and normalized_url.startswith("postgresql+psycopg://")
        and "prepare_threshold" not in connect_args
    ):
        connect_args["prepare_threshold"] = None

    return connect_args


def _build_engine(url: str, **engine_kwargs: Any) -> Engine:
    normalized_url = _normalize_url(url)
    kwargs: dict[str, Any] = {}
    is_sqlite = normalized_url.startswith("sqlite")
    caller_kwargs = dict(engine_kwargs)
    use_null_pool = bool(
        caller_kwargs.pop("use_null_pool", DEFAULT_USE_NULL_POOL)
    )
    disable_prepared_statements = bool(
        caller_kwargs.pop(
            "disable_prepared_statements",
            DEFAULT_DISABLE_PREPARED_STATEMENTS or use_null_pool,
        )
    )
    statement_timeout_ms = int(
        caller_kwargs.pop("statement_timeout_ms", DEFAULT_STATEMENT_TIMEOUT_MS)
    )
    idle_in_transaction_timeout_ms = int(
        caller_kwargs.pop(
            "idle_in_transaction_timeout_ms",
            DEFAULT_IDLE_IN_TRANSACTION_TIMEOUT_MS,
        )
    )

    if is_sqlite:
        kwargs["connect_args"] = {"check_same_thread": False}
        if normalized_url in {"sqlite://", "sqlite:///:memory:"}:
            kwargs["poolclass"] = StaticPool
        kwargs.update(caller_kwargs)
    else:
        caller_poolclass = caller_kwargs.get("poolclass")
        effective_null_pool = use_null_pool or caller_poolclass is NullPool
        if effective_null_pool:
            kwargs["poolclass"] = NullPool
        else:
            kwargs.update(
                {
                    "poolclass": QueuePool,
                    "pool_size": DEFAULT_POOL_SIZE,
                    "max_overflow": DEFAULT_MAX_OVERFLOW,
                    "pool_timeout": DEFAULT_POOL_TIMEOUT,
                    "pool_recycle": DEFAULT_POOL_RECYCLE,
                    "pool_pre_ping": DEFAULT_POOL_PRE_PING,
                    "pool_use_lifo": DEFAULT_POOL_USE_LIFO,
                    "echo_pool": DEFAULT_ECHO_POOL,
                }
            )
        caller_connect_args = caller_kwargs.pop("connect_args", None)
        kwargs.update(caller_kwargs)
        pg_connect_args = _build_postgres_connect_args(
            normalized_url,
            caller_connect_args,
            statement_timeout_ms=statement_timeout_ms,
            idle_in_transaction_timeout_ms=idle_in_transaction_timeout_ms,
            disable_prepared_statements=disable_prepared_statements,
        )
        if pg_connect_args:
            kwargs["connect_args"] = pg_connect_args

    built_engine = create_engine(normalized_url, **kwargs)
    if is_sqlite:
        event.listen(built_engine, "connect", _configure_sqlite_connection)
        event.listen(built_engine, "begin", _begin_sqlite_transaction)
    return built_engine


engine: Engine = _build_engine(DEFAULT_DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
_initialized_engines: WeakSet[Engine] = WeakSet()
_init_lock = Lock()


def _is_in_memory_sqlite_url(url: str) -> bool:
    normalized = url.strip().lower()
    if not normalized.startswith("sqlite"):
        return False
    return ":memory:" in normalized or normalized.rstrip("/") in {
        "sqlite:",
        "sqlite://",
    }


def _is_in_memory_sqlite_engine(target: Any) -> bool:
    active_engine = getattr(target, "engine", target)
    url = getattr(active_engine, "url", None)
    if url is None:
        return False
    return _is_in_memory_sqlite_url(url.render_as_string(hide_password=False))


def _invalidate_catalog_caches(*, clear_remote: bool = True) -> None:
    """Clear rulebook/catalog caches (fingerprint, HTTP query cache, options)."""

    from lastarctoolkit.web.backend.apis.caching import invalidate_catalog_caches

    invalidate_catalog_caches(clear_remote=clear_remote)


def configure_database(url: str = DEFAULT_DATABASE_URL, **engine_kwargs: Any) -> Engine:
    """Configure the module-level SQLAlchemy engine and session factory."""

    global engine, SessionLocal
    with _init_lock:
        previous_engine = engine
        new_engine = _build_engine(url, **engine_kwargs)
        engine = new_engine
        SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
        _initialized_engines.discard(previous_engine)
    previous_engine.dispose()
    _invalidate_catalog_caches(clear_remote=not _is_in_memory_sqlite_url(url))
    return engine


def _apply_schema_upgrades(active_engine: Engine) -> None:
    """Apply lightweight additive column upgrades for pre-existing tables."""

    inspector = inspect(active_engine)
    json_col_type = (
        "JSONB" if active_engine.dialect.name == "postgresql" else "JSON"
    )
    if inspector.has_table("encounter_states"):
        existing_cols = {
            col["name"] for col in inspector.get_columns("encounter_states")
        }
        if "revision" not in existing_cols:
            with active_engine.begin() as conn:
                conn.execute(
                    text(
                        "ALTER TABLE encounter_states "
                        "ADD COLUMN revision INTEGER NOT NULL DEFAULT 0"
                    )
                )

    if inspector.has_table("base_classes"):
        existing_cols = {
            col["name"] for col in inspector.get_columns("base_classes")
        }
        additions: list[tuple[str, str]] = [
            ("class_tier", "VARCHAR(32) NOT NULL DEFAULT 'base'"),
            ("requirements", json_col_type),
            ("class_features", json_col_type),
            ("available_talent_trees", json_col_type),
            ("extra_sections", json_col_type),
        ]
        missing = [
            (col_name, col_ddl)
            for col_name, col_ddl in additions
            if col_name not in existing_cols
        ]
        if missing:
            with active_engine.begin() as conn:
                for col_name, col_ddl in missing:
                    conn.execute(
                        text(
                            f"ALTER TABLE base_classes ADD COLUMN {col_name} {col_ddl}"
                        )
                    )


def init_db(target_engine: Engine | None = None, *, force: bool = False) -> Engine:
    """Create all declared database tables on *target_engine* (or the default engine)."""

    active_engine = target_engine or engine
    if not force and active_engine in _initialized_engines:
        return active_engine
    with _init_lock:
        if force or active_engine not in _initialized_engines:
            Base.metadata.create_all(active_engine)
            _apply_schema_upgrades(active_engine)
            _initialized_engines.add(active_engine)
    return active_engine


def reset_database(target_engine: Engine | None = None) -> Engine:
    """Drop all declared database tables and recreate an empty schema."""

    active_engine = target_engine or engine
    with _init_lock:
        Base.metadata.drop_all(active_engine)
        Base.metadata.create_all(active_engine)
        _initialized_engines.add(active_engine)
    _invalidate_catalog_caches(clear_remote=not _is_in_memory_sqlite_engine(active_engine))
    return active_engine


@contextmanager
def get_session(target_engine: Engine | None = None) -> Iterator[Session]:
    """Yield a SQLAlchemy :class:`~sqlalchemy.orm.Session`."""

    if target_engine is not None:
        with Session(target_engine, expire_on_commit=False) as session:
            yield session
    else:
        with SessionLocal() as session:
            yield session


def _next_book_timestamp(previous: datetime | None) -> datetime:
    """Return a UTC timestamp strictly greater than *previous* (microsecond precision)."""

    now = datetime.now(timezone.utc)
    if previous is not None:
        prev_utc = (
            previous.replace(tzinfo=timezone.utc)
            if previous.tzinfo is None
            else previous.astimezone(timezone.utc)
        )
        if now <= prev_utc:
            now = prev_utc + timedelta(microseconds=1)
    return now


def populate_database(
    parsed_data: dict[str, Any],
    source_name: str = "Unknown Source",
    session: Session | None = None,
) -> Book:
    """Persist extracted PDF sections under a :class:`Book` source."""

    from lastarctoolkit.database.query import (
        create_aeons,
        create_classes,
        create_equipage,
        create_magicks,
        create_monsters,
        create_performances,
        create_races,
        create_skills,
        create_supplemental_talents,
        create_technicks,
        get_or_create_book,
        link_equipage_crafting_materials,
        link_monster_loot_to_equipage,
    )

    def _populate(active_session: Session) -> Book:
        book = get_or_create_book(active_session, source_name)

        # Persist foundational definitions first so relationships from classes,
        # races, equipage, and monsters link to canonical records.
        skills = parsed_data.get("skills") or []
        if skills:
            create_skills(active_session, book, skills)

        technicks = parsed_data.get("technicks") or []
        if technicks:
            create_technicks(active_session, book, technicks)

        magick = parsed_data.get("magick")
        if magick:
            create_magicks(active_session, book, magick)

        performances = parsed_data.get("performances") or []
        if performances:
            create_performances(active_session, book, performances)

        races = parsed_data.get("races") or []
        if races:
            create_races(active_session, book, races)

        classes = parsed_data.get("classes") or []
        if classes:
            create_classes(active_session, book, classes)

        advanced_classes = parsed_data.get("advanced_classes") or []
        if advanced_classes:
            normalized_advanced = [
                {**item, "class_tier": item.get("class_tier") or "advanced"}
                for item in advanced_classes
                if isinstance(item, dict)
            ]
            if normalized_advanced:
                create_classes(active_session, book, normalized_advanced)

        supplemental_talents = parsed_data.get("supplemental_talents") or []
        if supplemental_talents:
            create_supplemental_talents(
                active_session, book, supplemental_talents
            )

        equipage = parsed_data.get("equipage")
        if equipage:
            create_equipage(active_session, book, equipage)
            link_equipage_crafting_materials(active_session)

        aeons = parsed_data.get("aeons") or []
        if aeons:
            create_aeons(active_session, book, aeons)

        monsters = parsed_data.get("monsters") or []
        if monsters:
            create_monsters(active_session, book, monsters)

        if equipage or monsters:
            link_monster_loot_to_equipage(active_session)

        book.last_updated = _next_book_timestamp(book.last_updated)
        active_session.flush()
        return book

    if session is not None:
        book = _populate(session)
        _invalidate_catalog_caches(
            clear_remote=not _is_in_memory_sqlite_engine(session.get_bind())
        )
        return book

    init_db()
    with get_session() as managed_session:
        book = _populate(managed_session)
        managed_session.commit()
    _invalidate_catalog_caches(clear_remote=not _is_in_memory_sqlite_engine(engine))
    return book


_POSTGRES_TRGM_SEARCH_TARGETS: tuple[tuple[str, str], ...] = (
    ("monsters", "name"),
    ("monsters", "description"),
    ("races", "name"),
    ("base_classes", "name"),
    ("supplemental_talent_trees", "name"),
    ("supplemental_talent_trees", "target_class_name"),
    ("supplemental_talents", "name"),
    ("skills", "name"),
    ("technicks", "name"),
    ("magicks", "name"),
    ("magick_schools", "name"),
    ("high_arcana", "name"),
    ("performances", "name"),
    ("equipage", "name"),
    ("equipage", "description"),
    ("aeons", "name"),
    ("aeons", "description"),
)


def build_postgres_trgm_index_ddl() -> list[str]:
    """Return PostgreSQL DDL enabling ``pg_trgm`` and concurrent GIN search indexes.

    Each ``CREATE INDEX CONCURRENTLY`` statement must execute outside a transaction
    (autocommit isolation) to avoid blocking concurrent reads and writes.
    """

    statements = ["CREATE EXTENSION IF NOT EXISTS pg_trgm"]
    for table_name, column_name in _POSTGRES_TRGM_SEARCH_TARGETS:
        idx_name = f"ix_{table_name}_{column_name}_trgm"
        statements.append(
            f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {idx_name} "
            f"ON {table_name} USING gin ({column_name} gin_trgm_ops)"
        )
    return statements


def apply_postgres_trgm_indexes(target_engine: Engine | None = None) -> list[str]:
    """Create PostgreSQL ``pg_trgm`` GIN indexes concurrently in autocommit mode."""

    active_engine = target_engine or engine
    if active_engine.dialect.name != "postgresql":
        return []
    ddl_statements = build_postgres_trgm_index_ddl()
    with active_engine.connect().execution_options(
        isolation_level="AUTOCOMMIT"
    ) as conn:
        for stmt in ddl_statements:
            conn.execute(text(stmt))
    return ddl_statements


def build_supabase_rls_lockdown_ddl(
    table_names: list[str] | None = None,
) -> list[str]:
    """Return idempotent PostgreSQL DDL enabling RLS and revoking PostgREST role access.

    Last Arc Toolkit authorizes users through its FastAPI backend rather than direct
    Supabase PostgREST access. Enabling RLS with no permissive policies for ``anon``
    and ``authenticated`` (plus revoking table privileges from those roles) blocks
    accidental direct client exposure on Supabase deployments while preserving full
    access for the backend's direct Postgres role.
    """

    # Ensure all ORM models are registered on Base.metadata before enumerating tables.
    import lastarctoolkit.database.models  # noqa: F401

    targets = (
        sorted(table_names)
        if table_names is not None
        else sorted(Base.metadata.tables.keys())
    )
    statements: list[str] = []
    for table_name in targets:
        statements.append(
            f'ALTER TABLE "{table_name}" ENABLE ROW LEVEL SECURITY'
        )
        statements.append(
            f"DO $$ BEGIN "
            f"IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN "
            f'REVOKE ALL ON TABLE "{table_name}" FROM anon; '
            f"END IF; "
            f"IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN "
            f'REVOKE ALL ON TABLE "{table_name}" FROM authenticated; '
            f"END IF; "
            f"END $$"
        )
    return statements


def apply_supabase_rls_lockdown(target_engine: Engine | None = None) -> list[str]:
    """Apply RLS lockdown statements on PostgreSQL engines (no-op on SQLite)."""

    active_engine = target_engine or engine
    if active_engine.dialect.name != "postgresql":
        return []
    ddl_statements = build_supabase_rls_lockdown_ddl()
    with active_engine.begin() as conn:
        for stmt in ddl_statements:
            conn.execute(text(stmt))
    return ddl_statements


def get_source_name(path: str) -> str:
    """Derive a canonical book name from a PDF file path."""

    return Path(path).name or path


__all__ = [
    "DEFAULT_DATABASE_URL",
    "DEFAULT_DISABLE_PREPARED_STATEMENTS",
    "DEFAULT_ECHO_POOL",
    "DEFAULT_IDLE_IN_TRANSACTION_TIMEOUT_MS",
    "DEFAULT_MAX_OVERFLOW",
    "DEFAULT_POOL_PRE_PING",
    "DEFAULT_POOL_RECYCLE",
    "DEFAULT_POOL_SIZE",
    "DEFAULT_POOL_TIMEOUT",
    "DEFAULT_POOL_USE_LIFO",
    "DEFAULT_STATEMENT_TIMEOUT_MS",
    "DEFAULT_USE_NULL_POOL",
    "SessionLocal",
    "apply_postgres_trgm_indexes",
    "apply_supabase_rls_lockdown",
    "build_postgres_trgm_index_ddl",
    "build_supabase_rls_lockdown_ddl",
    "configure_database",
    "engine",
    "get_session",
    "get_source_name",
    "init_db",
    "populate_database",
    "reset_database",
]
