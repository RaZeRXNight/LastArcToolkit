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
from sqlalchemy.pool import QueuePool, StaticPool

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


def _build_engine(url: str, **engine_kwargs: Any) -> Engine:
    normalized_url = _normalize_url(url)
    kwargs: dict[str, Any] = {}
    is_sqlite = normalized_url.startswith("sqlite")
    if is_sqlite:
        kwargs["connect_args"] = {"check_same_thread": False}
        if normalized_url in {"sqlite://", "sqlite:///:memory:"}:
            kwargs["poolclass"] = StaticPool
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
    kwargs.update(engine_kwargs)
    built_engine = create_engine(normalized_url, **kwargs)
    if is_sqlite:
        event.listen(built_engine, "connect", _configure_sqlite_connection)
        event.listen(built_engine, "begin", _begin_sqlite_transaction)
    return built_engine


engine: Engine = _build_engine(DEFAULT_DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
_initialized_engines: WeakSet[Engine] = WeakSet()
_init_lock = Lock()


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
    from lastarctoolkit.database.query.character import (
        clear_character_builder_options_cache,
    )

    clear_character_builder_options_cache()
    return engine


def _apply_schema_upgrades(active_engine: Engine) -> None:
    """Apply lightweight additive column upgrades for pre-existing tables."""

    inspector = inspect(active_engine)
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
    from lastarctoolkit.database.query.character import (
        clear_character_builder_options_cache,
    )

    clear_character_builder_options_cache()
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
        create_classes,
        create_equipage,
        create_magicks,
        create_monsters,
        create_performances,
        create_races,
        create_skills,
        create_technicks,
        get_or_create_book,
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

        equipage = parsed_data.get("equipage")
        if equipage:
            create_equipage(active_session, book, equipage)

        monsters = parsed_data.get("monsters") or []
        if monsters:
            create_monsters(active_session, book, monsters)

        book.last_updated = _next_book_timestamp(book.last_updated)
        active_session.flush()
        from lastarctoolkit.database.query.character import (
            clear_character_builder_options_cache,
        )

        clear_character_builder_options_cache()
        return book

    if session is not None:
        return _populate(session)

    init_db()
    with get_session() as managed_session:
        book = _populate(managed_session)
        managed_session.commit()
        return book


def get_source_name(path: str) -> str:
    """Derive a canonical book name from a PDF file path."""

    return Path(path).name or path


__all__ = [
    "DEFAULT_DATABASE_URL",
    "DEFAULT_ECHO_POOL",
    "DEFAULT_MAX_OVERFLOW",
    "DEFAULT_POOL_PRE_PING",
    "DEFAULT_POOL_RECYCLE",
    "DEFAULT_POOL_SIZE",
    "DEFAULT_POOL_TIMEOUT",
    "DEFAULT_POOL_USE_LIFO",
    "SessionLocal",
    "configure_database",
    "engine",
    "get_session",
    "get_source_name",
    "init_db",
    "populate_database",
    "reset_database",
]
