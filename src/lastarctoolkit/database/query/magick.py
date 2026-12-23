"""Create and read queries for MagickSchool, Magick, and HighArcana entities."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, contains_eager, selectinload

from lastarctoolkit.database.models.book_models import (
    Book,
    HighArcana,
    Magick,
    MagickDCEffect,
    MagickSchool,
)
from lastarctoolkit.database.query.book import get_or_create_book
from lastarctoolkit.shared.database_query import apply_query_options


def create_magick_school(
    session: Session,
    source: Book | UUID | str,
    data: dict[str, Any],
    *,
    _cache: dict[str, MagickSchool] | None = None,
) -> MagickSchool:
    """Create or update a :class:`MagickSchool` record."""

    book = get_or_create_book(session, source)
    name = str(data.get("name", "")).strip()
    if not name:
        raise ValueError("Magick school data must include a non-empty 'name'.")

    key = name.casefold()
    school = _cache.get(key) if _cache else None
    if school is None:
        school = session.scalar(
            select(MagickSchool).where(
                MagickSchool.source_id == book.uuid,
                func.lower(MagickSchool.name) == key,
            )
        )
    if school is None:
        school = MagickSchool(source=book, name=name)
        session.add(school)
    else:
        school.name = name

    description = str(data.get("description") or "").strip()
    if description or not school.description:
        school.description = description

    session.flush()
    if _cache is not None:
        _cache[key] = school
    return school


def create_magick(
    session: Session,
    source: Book | UUID | str,
    data: dict[str, Any],
    *,
    _school_cache: dict[str, MagickSchool] | None = None,
) -> Magick:
    """Create or update a :class:`Magick` spell record from a parsed spell dict."""

    book = get_or_create_book(session, source)
    name = str(data.get("name", "")).strip()
    if not name:
        raise ValueError("Magick data must include a non-empty 'name'.")

    magick = session.scalar(
        select(Magick).where(
            Magick.source_id == book.uuid,
            func.lower(Magick.name) == name.casefold(),
        )
    )
    if magick is None:
        magick = Magick(source=book, name=name)
        session.add(magick)
    else:
        magick.name = name

    school_val = data.get("school")
    if isinstance(school_val, MagickSchool):
        magick.school = school_val
    elif isinstance(school_val, str) and school_val.strip():
        magick.school = create_magick_school(
            session,
            book,
            {"name": school_val.strip()},
            _cache=_school_cache,
        )
    elif school_val is None and "school_id" in data:
        magick.school_id = data["school_id"]

    magick.mp_cost = int(data.get("mp_cost") or 0)
    magick.description = str(data.get("description") or "").strip()
    magick.time = str(data.get("time") or "").strip()
    magick.target = str(data.get("target") or "").strip()
    magick.check = str(data.get("check") or "").strip()
    magick.special = str(data.get("special") or "").strip()

    magick.dc_effects.clear()
    session.flush()

    for sort_order, entry in enumerate(data.get("dc_effects") or []):
        if not isinstance(entry, dict) or "dc" not in entry:
            continue
        magick.dc_effects.append(
            MagickDCEffect(
                dc=int(entry["dc"]),
                description=str(entry.get("description") or "").strip(),
                sort_order=int(entry.get("sort_order", sort_order)),
            )
        )

    session.flush()
    return magick


def create_high_arcana(
    session: Session,
    source: Book | UUID | str,
    data: dict[str, Any],
) -> HighArcana:
    """Create or update a :class:`HighArcana` record."""

    book = get_or_create_book(session, source)
    name = str(data.get("name", "")).strip()
    if not name:
        raise ValueError("High Arcana data must include a non-empty 'name'.")

    arcana = session.scalar(
        select(HighArcana).where(
            HighArcana.source_id == book.uuid,
            func.lower(HighArcana.name) == name.casefold(),
        )
    )
    if arcana is None:
        arcana = HighArcana(source=book, name=name)
        session.add(arcana)
    else:
        arcana.name = name

    arcana.description = str(data.get("description") or "").strip()
    session.flush()
    return arcana


def create_magicks(
    session: Session,
    source: Book | UUID | str,
    magick_data: dict[str, Any] | Iterable[dict[str, Any]],
) -> list[Magick]:
    """Persist parsed magick data (either the ``magickParser`` dict or an iterable of spell dicts)."""

    book = get_or_create_book(session, source)
    school_cache: dict[str, MagickSchool] = {}

    if isinstance(magick_data, dict):
        for school_entry in magick_data.get("schools") or []:
            if (
                isinstance(school_entry, dict)
                and str(school_entry.get("name", "")).strip()
            ):
                create_magick_school(
                    session, book, school_entry, _cache=school_cache
                )

        spells_iter = (
            magick_data.get("spells") or magick_data.get("magicks") or []
        )
        created = [
            create_magick(session, book, spell, _school_cache=school_cache)
            for spell in spells_iter
            if isinstance(spell, dict) and str(spell.get("name", "")).strip()
        ]

        for arcana_entry in magick_data.get("high_arcana") or []:
            if (
                isinstance(arcana_entry, dict)
                and str(arcana_entry.get("name", "")).strip()
            ):
                create_high_arcana(session, book, arcana_entry)

        return created

    return [
        create_magick(session, book, spell, _school_cache=school_cache)
        for spell in magick_data
        if isinstance(spell, dict) and str(spell.get("name", "")).strip()
    ]


def get_magick_by_id(session: Session, magick_id: int) -> Magick | None:
    """Return the :class:`Magick` with primary key *magick_id*, or ``None``."""

    return session.get(Magick, magick_id)


def get_magick_by_name(
    session: Session,
    name: str,
    source_id: UUID | None = None,
) -> Magick | None:
    """Return the :class:`Magick` matching *name* (optionally scoped to *source_id*)."""

    stmt = select(Magick).where(func.lower(Magick.name) == name.casefold())
    if source_id is not None:
        stmt = stmt.where(Magick.source_id == source_id)
    return session.scalar(stmt.order_by(Magick.id.asc()))


_MAGICK_SORT_COLUMNS: dict[str, Any] = {
    "id": Magick.id,
    "name": Magick.name,
    "mp_cost": Magick.mp_cost,
    "school": MagickSchool.name,
    "time": Magick.time,
    "target": Magick.target,
}

_MAGICK_SCHOOL_SORT_COLUMNS: dict[str, Any] = {
    "id": MagickSchool.id,
    "name": MagickSchool.name,
}

_HIGH_ARCANA_SORT_COLUMNS: dict[str, Any] = {
    "id": HighArcana.id,
    "name": HighArcana.name,
}


def get_magicks(
    session: Session,
    source_id: UUID | Sequence[UUID] | None = None,
    *,
    query: str | None = None,
    name: str | None = None,
    school: str | None = None,
    mp_cost: int | None = None,
    time: str | None = None,
    target: str | None = None,
    sort_by: str = "id",
    sort_order: str = "asc",
    limit: int | None = None,
    offset: int | None = None,
    include_stubs: bool = False,
) -> list[Magick]:
    """Return :class:`Magick` records matching the supplied filters."""

    stmt = (
        select(Magick)
        .outerjoin(MagickSchool, Magick.school_id == MagickSchool.id)
        .options(
            contains_eager(Magick.school),
            selectinload(Magick.dc_effects),
        )
    )
    if not include_stubs:
        stmt = stmt.where(
            or_(
                func.trim(func.coalesce(Magick.description, "")) != "",
                func.trim(func.coalesce(Magick.time, "")) != "",
                func.trim(func.coalesce(Magick.target, "")) != "",
                func.trim(func.coalesce(Magick.check, "")) != "",
                func.trim(func.coalesce(Magick.special, "")) != "",
                Magick.dc_effects.any(),
            )
        )
    stmt = apply_query_options(
        stmt,
        Magick,
        source_id=source_id,
        query=query,
        search_columns=(
            Magick.name,
            Magick.description,
            Magick.special,
            MagickSchool.name,
        ),
        ilike_filters=(
            (Magick.name, name),
            (MagickSchool.name, school),
            (Magick.time, time),
            (Magick.target, target),
        ),
        eq_filters=((Magick.mp_cost, mp_cost),),
        sort_columns=_MAGICK_SORT_COLUMNS,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )
    return list(session.scalars(stmt).all())


def get_magick_schools(
    session: Session,
    source_id: UUID | Sequence[UUID] | None = None,
    *,
    query: str | None = None,
    name: str | None = None,
    sort_by: str = "id",
    sort_order: str = "asc",
    limit: int | None = None,
    offset: int | None = None,
    include_stubs: bool = False,
) -> list[MagickSchool]:
    """Return :class:`MagickSchool` records matching the supplied filters."""

    base_stmt = select(MagickSchool)
    if not include_stubs:
        base_stmt = base_stmt.where(
            func.trim(func.coalesce(MagickSchool.description, "")) != ""
        )

    stmt = apply_query_options(
        base_stmt,
        MagickSchool,
        source_id=source_id,
        query=query,
        search_columns=(
            MagickSchool.name,
            MagickSchool.description,
        ),
        ilike_filters=((MagickSchool.name, name),),
        sort_columns=_MAGICK_SCHOOL_SORT_COLUMNS,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )
    return list(session.scalars(stmt).all())


def get_high_arcana(
    session: Session,
    source_id: UUID | Sequence[UUID] | None = None,
    *,
    query: str | None = None,
    name: str | None = None,
    sort_by: str = "id",
    sort_order: str = "asc",
    limit: int | None = None,
    offset: int | None = None,
    include_stubs: bool = False,
) -> list[HighArcana]:
    """Return :class:`HighArcana` records matching the supplied filters."""

    base_stmt = select(HighArcana)
    if not include_stubs:
        base_stmt = base_stmt.where(
            func.trim(func.coalesce(HighArcana.description, "")) != ""
        )

    stmt = apply_query_options(
        base_stmt,
        HighArcana,
        source_id=source_id,
        query=query,
        search_columns=(
            HighArcana.name,
            HighArcana.description,
        ),
        ilike_filters=((HighArcana.name, name),),
        sort_columns=_HIGH_ARCANA_SORT_COLUMNS,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )
    return list(session.scalars(stmt).all())


def magick_to_dict(magick: Magick) -> dict[str, Any]:
    """Serialize a :class:`Magick` spell model into the parser dictionary schema."""

    return {
        "name": magick.name,
        "school": magick.school.name if magick.school is not None else "",
        "mp_cost": int(magick.mp_cost or 0),
        "description": magick.description or "",
        "time": magick.time or "",
        "target": magick.target or "",
        "check": magick.check or "",
        "dc_effects": [
            {"dc": effect.dc, "description": effect.description or ""}
            for effect in magick.dc_effects
        ],
        "special": magick.special or "",
    }


def magick_school_to_dict(school: MagickSchool) -> dict[str, str]:
    """Serialize a :class:`MagickSchool` model into the parser dictionary schema."""

    return {
        "name": school.name,
        "description": school.description or "",
    }


def high_arcana_to_dict(arcana: HighArcana) -> dict[str, str]:
    """Serialize a :class:`HighArcana` model into the parser dictionary schema."""

    return {
        "name": arcana.name,
        "description": arcana.description or "",
    }


__all__ = [
    "create_high_arcana",
    "create_magick",
    "create_magick_school",
    "create_magicks",
    "get_high_arcana",
    "get_magick_by_id",
    "get_magick_by_name",
    "get_magick_schools",
    "get_magicks",
    "high_arcana_to_dict",
    "magick_school_to_dict",
    "magick_to_dict",
]
