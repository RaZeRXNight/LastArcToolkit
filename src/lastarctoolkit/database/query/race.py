"""Create and read queries for Race entities."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from lastarctoolkit.database.models import Book, Race, RacialTrait, Technick
from lastarctoolkit.database.query.monster import (
    _get_or_create_book,
    _get_or_create_technick,
)


def create_race(
    session: Session,
    source: Book | UUID | str,
    data: dict[str, Any],
    *,
    _caches: dict[str, dict[str, Any]] | None = None,
) -> Race:
    """Create or update a :class:`Race` record from a parsed race dict."""

    book = _get_or_create_book(session, source)
    name = str(data.get("name", "")).strip()
    if not name:
        raise ValueError("Race data must include a non-empty 'name'.")

    race = session.scalar(
        select(Race).where(
            Race.source_id == book.uuid,
            Race.name == name,
        )
    )
    if race is None:
        race = Race(source=book, name=name)
        session.add(race)

    metadata = data.get("metadata") or data.get("race_metadata") or {}
    race.race_metadata = dict(metadata) if isinstance(metadata, dict) else {}

    race.traits.clear()
    session.flush()

    raw_traits = data.get("traits") or []
    seen_traits: set[str] = set()
    for sort_order, entry in enumerate(raw_traits):
        if not isinstance(entry, dict):
            continue
        trait_name = str(entry.get("name", "")).strip()
        if not trait_name or trait_name.casefold() in seen_traits:
            continue
        seen_traits.add(trait_name.casefold())
        race.traits.append(
            RacialTrait(
                name=trait_name,
                description=str(entry.get("description", "")).strip(),
                sort_order=int(entry.get("sort_order", sort_order)),
            )
        )

    technick_cache = _caches.get("technicks") if _caches else None
    raw_technicks = data.get("technicks") or []
    technicks: list[Technick] = []
    seen_technicks: set[str] = set()
    for entry in raw_technicks:
        t_name = (
            str(entry.get("name", "")).strip()
            if isinstance(entry, dict)
            else str(entry).strip()
        )
        if not t_name or t_name.casefold() in seen_technicks:
            continue
        seen_technicks.add(t_name.casefold())
        technicks.append(
            _get_or_create_technick(
                session, book, t_name, cache=technick_cache)
        )
    race.technicks = technicks

    session.flush()
    return race


def create_races(
    session: Session,
    source: Book | UUID | str,
    races_data: Iterable[dict[str, Any]],
) -> list[Race]:
    """Persist an iterable of parsed race dicts for *source*."""

    book = _get_or_create_book(session, source)
    caches: dict[str, dict[str, Any]] = {"technicks": {}}
    created: list[Race] = []
    for item in races_data:
        if not isinstance(item, dict) or not str(item.get("name", "")).strip():
            continue
        created.append(create_race(session, book, item, _caches=caches))
    return created


def get_race_by_id(session: Session, race_id: int) -> Race | None:
    """Return the :class:`Race` with primary key *race_id*, or ``None``."""

    return session.get(Race, race_id)


def get_race_by_name(
    session: Session,
    name: str,
    source_id: UUID | None = None,
) -> Race | None:
    """Return the :class:`Race` matching *name* (optionally scoped to *source_id*)."""

    stmt = select(Race).where(Race.name == name)
    if source_id is not None:
        stmt = stmt.where(Race.source_id == source_id)
    return session.scalar(stmt)


def get_races(
    session: Session,
    source_id: UUID | None = None,
) -> list[Race]:
    """Return all :class:`Race` records (optionally filtered by *source_id*)."""

    stmt = select(Race).order_by(Race.id)
    if source_id is not None:
        stmt = stmt.where(Race.source_id == source_id)
    return list(session.scalars(stmt).all())


__all__ = [
    "create_race",
    "create_races",
    "get_race_by_id",
    "get_race_by_name",
    "get_races",
]
