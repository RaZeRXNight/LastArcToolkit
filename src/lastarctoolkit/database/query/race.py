"""Create and read queries for Race entities."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from lastarctoolkit.database.models.book_models import (
    Book,
    Race,
    RacialTrait,
    Technick,
)
from lastarctoolkit.database.query.book import get_or_create_book
from lastarctoolkit.database.query.technick import (
    create_technick,
    get_technick_by_name,
)
from lastarctoolkit.shared.database_query import apply_query_options


def create_race(
    session: Session,
    source: Book | UUID | str,
    data: dict[str, Any],
    *,
    _caches: dict[str, dict[str, Any]] | None = None,
) -> Race:
    """Create or update a :class:`Race` record from a parsed race dict."""

    book = get_or_create_book(session, source)
    name = str(data.get("name", "")).strip()
    if not name:
        raise ValueError("Race data must include a non-empty 'name'.")

    race = session.scalar(
        select(Race).where(
            Race.source_id == book.uuid,
            func.lower(Race.name) == name.casefold(),
        )
    )
    if race is None:
        race = Race(source=book, name=name)
        session.add(race)
    else:
        race.name = name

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
        key = t_name.casefold()
        technick = (
            technick_cache.get(key) if technick_cache is not None else None
        )
        if technick is None:
            technick = get_technick_by_name(
                session, t_name, source_id=book.uuid
            ) or create_technick(session, book, {"name": t_name})
            if technick_cache is not None:
                technick_cache[key] = technick
        technicks.append(technick)
    race.technicks = technicks

    session.flush()
    return race


def create_races(
    session: Session,
    source: Book | UUID | str,
    races_data: Iterable[dict[str, Any]],
) -> list[Race]:
    """Persist an iterable of parsed race dicts for *source*."""

    book = get_or_create_book(session, source)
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

    stmt = select(Race).where(func.lower(Race.name) == name.casefold())
    if source_id is not None:
        stmt = stmt.where(Race.source_id == source_id)
    return session.scalar(stmt.order_by(Race.id.asc()))


_RACE_SORT_COLUMNS: dict[str, Any] = {
    "id": Race.id,
    "name": Race.name,
}


def get_races(
    session: Session,
    source_id: UUID | Sequence[UUID] | None = None,
    *,
    query: str | None = None,
    name: str | None = None,
    sort_by: str = "id",
    sort_order: str = "asc",
    limit: int | None = None,
    offset: int | None = None,
) -> list[Race]:
    """Return :class:`Race` records matching the supplied filters."""

    stmt = apply_query_options(
        select(Race).options(
            selectinload(Race.traits),
            selectinload(Race.technicks),
        ),
        Race,
        source_id=source_id,
        query=query,
        search_columns=(Race.name,),
        ilike_filters=((Race.name, name),),
        sort_columns=_RACE_SORT_COLUMNS,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )
    return list(session.scalars(stmt).all())


def race_to_dict(race: Race) -> dict[str, Any]:
    """Serialize a :class:`Race` model into the parser dictionary schema."""

    result: dict[str, Any] = {
        "name": race.name,
        "metadata": dict(race.race_metadata or {}),
        "traits": [
            {"name": trait.name, "description": trait.description}
            for trait in race.traits
        ],
    }
    if race.technicks:
        result["technicks"] = [t.name for t in race.technicks]
    return result


__all__ = [
    "create_race",
    "create_races",
    "get_race_by_id",
    "get_race_by_name",
    "get_races",
    "race_to_dict",
]
