"""Create and read queries for Aeon (Primal) and Special Summon entities."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from lastarctoolkit.database.models.book_models import Aeon, AeonAbility, Book
from lastarctoolkit.database.query.book import get_or_create_book
from lastarctoolkit.shared.database_query import apply_query_options

_ALLOWED_CATEGORIES = frozenset({"primal", "special_summon"})


def create_aeon(
    session: Session,
    source: Book | UUID | str,
    data: dict[str, Any],
) -> Aeon:
    """Create or update an :class:`Aeon` record from a parsed aeon dict."""

    book = get_or_create_book(session, source)
    name = str(data.get("name") or "").strip()
    if not name:
        raise ValueError("Aeon data must include a non-empty 'name'.")

    aeon = session.scalar(
        select(Aeon).where(
            Aeon.source_id == book.uuid,
            func.lower(Aeon.name) == name.casefold(),
        )
    )
    if aeon is None:
        aeon = Aeon(source=book, name=name)
        session.add(aeon)
    else:
        aeon.name = name

    raw_category = str(data.get("category") or "primal").strip().lower()
    aeon.category = (
        raw_category if raw_category in _ALLOWED_CATEGORIES else "primal"
    )
    aeon.title = (
        str(data["title"]).strip() if data.get("title") is not None else None
    )
    aeon.affinity = (
        str(data["affinity"]).strip()
        if data.get("affinity") is not None
        else None
    )
    aeon.idol_name = (
        str(data["idol_name"]).strip()
        if data.get("idol_name") is not None
        else None
    )
    aeon.idol_availability = (
        str(data["idol_availability"]).strip()
        if data.get("idol_availability") is not None
        else None
    )
    aeon.idol_description = (
        str(data["idol_description"]).strip()
        if data.get("idol_description") is not None
        else None
    )
    aeon.summon_cost = (
        str(data["summon_cost"]).strip()
        if data.get("summon_cost") is not None
        else None
    )
    aeon.description = str(data.get("description") or "").strip()
    aeon.speed = str(data.get("speed") or "").strip()
    aeon.size = str(data.get("size") or "").strip()
    aeon.spells = list(data.get("spells") or [])
    aeon.technicks = list(data.get("technicks") or [])
    aeon.stat_progression = list(data.get("stat_progression") or [])
    aeon.table_notes = [
        str(note).strip()
        for note in (data.get("table_notes") or [])
        if str(note).strip()
    ]

    aeon.abilities.clear()
    session.flush()

    seen_abilities: set[str] = set()
    for sort_order, ab_entry in enumerate(data.get("abilities") or []):
        if not isinstance(ab_entry, dict):
            continue
        ab_name = str(ab_entry.get("name") or "").strip()
        if not ab_name or ab_name.casefold() in seen_abilities:
            continue
        seen_abilities.add(ab_name.casefold())
        aeon.abilities.append(
            AeonAbility(
                name=ab_name,
                description=str(ab_entry.get("description") or "").strip(),
                is_ultimate=bool(ab_entry.get("is_ultimate", False)),
                sort_order=int(ab_entry.get("sort_order", sort_order)),
            )
        )

    session.flush()
    return aeon


def create_aeons(
    session: Session,
    source: Book | UUID | str,
    aeons_data: Iterable[dict[str, Any]],
) -> list[Aeon]:
    """Persist an iterable of parsed aeon dicts for *source*."""

    book = get_or_create_book(session, source)
    created: list[Aeon] = []
    for item in aeons_data:
        if not isinstance(item, dict) or not str(item.get("name") or "").strip():
            continue
        created.append(create_aeon(session, book, item))
    return created


def get_aeon_by_id(session: Session, aeon_id: int) -> Aeon | None:
    """Return the :class:`Aeon` with primary key *aeon_id*, or ``None``."""

    return session.scalar(
        select(Aeon)
        .options(selectinload(Aeon.abilities))
        .where(Aeon.id == aeon_id)
    )


def get_aeon_by_name(
    session: Session,
    name: str,
    source_id: UUID | None = None,
) -> Aeon | None:
    """Return the :class:`Aeon` matching *name* (optionally scoped to *source_id*)."""

    stmt = (
        select(Aeon)
        .options(selectinload(Aeon.abilities))
        .where(func.lower(Aeon.name) == name.casefold())
    )
    if source_id is not None:
        stmt = stmt.where(Aeon.source_id == source_id)
    return session.scalar(stmt.order_by(Aeon.id.asc()))


_AEON_SORT_COLUMNS: dict[str, Any] = {
    "id": Aeon.id,
    "name": Aeon.name,
    "category": Aeon.category,
    "affinity": Aeon.affinity,
    "idol_availability": Aeon.idol_availability,
}


def get_aeons(
    session: Session,
    source_id: UUID | Sequence[UUID] | None = None,
    *,
    query: str | None = None,
    name: str | None = None,
    category: str | None = None,
    affinity: str | None = None,
    idol_availability: str | None = None,
    sort_by: str = "id",
    sort_order: str = "asc",
    limit: int | None = None,
    offset: int | None = None,
) -> list[Aeon]:
    """Return :class:`Aeon` records matching the supplied filters."""

    stmt = apply_query_options(
        select(Aeon).options(selectinload(Aeon.abilities)),
        Aeon,
        source_id=source_id,
        query=query,
        search_columns=(
            Aeon.name,
            Aeon.title,
            Aeon.description,
            Aeon.idol_name,
        ),
        ilike_filters=((Aeon.name, name),),
        exact_filters=(
            (Aeon.category, category),
            (Aeon.affinity, affinity),
            (Aeon.idol_availability, idol_availability),
        ),
        sort_columns=_AEON_SORT_COLUMNS,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )
    return list(session.scalars(stmt).all())


def aeon_to_dict(aeon: Aeon) -> dict[str, Any]:
    """Serialize an :class:`Aeon` model into the parser dictionary schema."""

    return {
        "name": aeon.name,
        "title": aeon.title,
        "category": aeon.category or "primal",
        "affinity": aeon.affinity,
        "idol_name": aeon.idol_name,
        "idol_availability": aeon.idol_availability,
        "idol_description": aeon.idol_description,
        "summon_cost": aeon.summon_cost,
        "description": aeon.description or "",
        "speed": aeon.speed or "",
        "size": aeon.size or "",
        "spells": list(aeon.spells or []),
        "technicks": list(aeon.technicks or []),
        "abilities": [
            {
                "name": ab.name,
                "description": ab.description or "",
                "is_ultimate": bool(ab.is_ultimate),
            }
            for ab in aeon.abilities
        ],
        "stat_progression": list(aeon.stat_progression or []),
        "table_notes": list(aeon.table_notes or []),
    }


__all__ = [
    "aeon_to_dict",
    "create_aeon",
    "create_aeons",
    "get_aeon_by_id",
    "get_aeon_by_name",
    "get_aeons",
]
