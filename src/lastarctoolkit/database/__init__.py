"""Database connection and persistence helpers for Last Arc Toolkit."""

from __future__ import annotations

import os
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from dotenv import dotenv_values
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import QueuePool, StaticPool

from lastarctoolkit.database.models import Base, Book

env: dict[str, str | None] = {**dotenv_values(".env"), **os.environ}
DEFAULT_DATABASE_URL = env.get("LASTARC_DATABASE_URL")

if not DEFAULT_DATABASE_URL:
    print("Empty Database URL, Falling Back to DEFAULT... sqlite:///lastarctoolkit.db")
    DEFAULT_DATABASE_URL = "sqlite:///lastarctoolkit.db"


def _parse_int(env_map: Mapping[str, str | None], key: str, default: int) -> int:
    raw = env_map.get(key)
    if raw is None or raw.strip() == "":
        return default
    return int(raw.strip())


def _parse_float(env_map: Mapping[str, str | None], key: str, default: float) -> float:
    raw = env_map.get(key)
    if raw is None or raw.strip() == "":
        return default
    return float(raw.strip())


def _parse_bool(env_map: Mapping[str, str | None], key: str, default: bool) -> bool:
    raw = env_map.get(key)
    if raw is None or raw.strip() == "":
        return default
    normalized = raw.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"Invalid boolean value for {key}: {raw!r}")


def _parse_echo_pool(
    env_map: Mapping[str, str | None],
    key: str,
    default: bool | str = False,
) -> bool | str:
    raw = env_map.get(key)
    if raw is None or raw.strip() == "":
        return default
    if raw.strip().lower() == "debug":
        return "debug"
    return _parse_bool(env_map, key, bool(default))


DEFAULT_POOL_SIZE = _parse_int(env, "LASTARC_DB_POOL_SIZE", 5)
DEFAULT_MAX_OVERFLOW = _parse_int(env, "LASTARC_DB_MAX_OVERFLOW", 10)
DEFAULT_POOL_TIMEOUT = _parse_float(env, "LASTARC_DB_POOL_TIMEOUT", 30.0)
DEFAULT_POOL_RECYCLE = _parse_int(env, "LASTARC_DB_POOL_RECYCLE", 1800)
DEFAULT_POOL_PRE_PING = _parse_bool(env, "LASTARC_DB_POOL_PRE_PING", True)
DEFAULT_POOL_USE_LIFO = _parse_bool(env, "LASTARC_DB_POOL_USE_LIFO", False)
DEFAULT_ECHO_POOL = _parse_echo_pool(env, "LASTARC_DB_ECHO_POOL", False)


def _normalize_url(url: str) -> str:
    if url.startswith("postgres://"):
        url = f"postgresql://{url.removeprefix('postgres://')}"
    if url.startswith("postgresql://"):
        try:
            import psycopg  # noqa: F401
        except ModuleNotFoundError:
            url = f"postgresql+psycopg2://{url.removeprefix('postgresql://')}"
    return url


def _build_engine(url: str, **engine_kwargs: Any) -> Engine:
    normalized_url = _normalize_url(url)
    kwargs: dict[str, Any] = {}
    if normalized_url.startswith("sqlite"):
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
    return create_engine(normalized_url, **kwargs)


engine: Engine = _build_engine(DEFAULT_DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
_initialized_engines: set[int] = set()


def configure_database(url: str = DEFAULT_DATABASE_URL, **engine_kwargs: Any) -> Engine:
    """Configure the module-level SQLAlchemy engine and session factory."""

    global engine, SessionLocal
    engine = _build_engine(url, **engine_kwargs)
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
    return engine


def init_db(target_engine: Engine | None = None, *, force: bool = False) -> Engine:
    """Create all declared database tables on *target_engine* (or the default engine)."""

    active_engine = target_engine or engine
    engine_id = id(active_engine)
    if force or engine_id not in _initialized_engines:
        Base.metadata.create_all(active_engine)
        _initialized_engines.add(engine_id)
    return active_engine


def reset_database(target_engine: Engine | None = None) -> Engine:
    """Drop all declared database tables and recreate an empty schema."""

    active_engine = target_engine or engine
    Base.metadata.drop_all(active_engine)
    Base.metadata.create_all(active_engine)
    _initialized_engines.add(id(active_engine))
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

        active_session.commit()
        return book

    if session is not None:
        return _populate(session)

    init_db()
    with get_session() as managed_session:
        return _populate(managed_session)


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
