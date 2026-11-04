"""Create and read queries for Equipage entities."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lastarctoolkit.database.models import (
    Book,
    Equipage,
    Magick,
    MagickEquipage,
)
from lastarctoolkit.database.query.monster import _get_or_create_book

_COMMON_EQUIPAGE_KEYS = frozenset(
    {
        "name",
        "category",
        "cost",
        "availability",
        "description",
        "crafting",
        "cursed_item",
        "bulk",
        "properties",
        "magicks",
        "magick_links",
    }
)


def _resolve_magick(
    session: Session,
    book: Book,
    name: str,
    cache: dict[str, Magick] | None = None,
) -> Magick:
    key = name.casefold()
    if cache is not None and key in cache:
        return cache[key]

    magick = session.scalar(
        select(Magick).where(
            Magick.source_id == book.uuid,
            func.lower(Magick.name) == key,
        )
    )
    if magick is None:
        magick = Magick(source=book, name=name)
        session.add(magick)
        session.flush()

    if cache is not None:
        cache[key] = magick
    return magick


def create_equipage_item(
    session: Session,
    source: Book | UUID | str,
    data: dict[str, Any],
    *,
    default_category: str = "General Equipment",
    _magick_cache: dict[str, Magick] | None = None,
) -> Equipage:
    """Create or update an :class:`Equipage` record from a parsed item dict."""

    book = _get_or_create_book(session, source)
    name = str(data.get("name", "")).strip()
    if not name:
        raise ValueError("Equipage data must include a non-empty 'name'.")

    category = str(data.get("category") or default_category).strip()

    item = session.scalar(
        select(Equipage).where(
            Equipage.source_id == book.uuid,
            Equipage.category == category,
            func.lower(Equipage.name) == name.casefold(),
        )
    )
    if item is None:
        item = Equipage(source=book, name=name, category=category)
        session.add(item)
    else:
        item.name = name

    item.cost = str(data.get("cost") or "").strip()
    item.availability = (
        str(data["availability"]).strip()
        if data.get("availability") is not None
        else None
    )
    item.description = (
        str(data["description"]).strip()
        if data.get("description") is not None
        else None
    )
    item.crafting = (
        str(data["crafting"]).strip() if data.get(
            "crafting") is not None else None
    )
    item.cursed_item = (
        str(data["cursed_item"]).strip()
        if data.get("cursed_item") is not None
        else None
    )
    item.bulk = str(data["bulk"]).strip() if data.get(
        "bulk") is not None else None

    properties = dict(data.get("properties") or {})
    for key, value in data.items():
        if key not in _COMMON_EQUIPAGE_KEYS and value is not None:
            properties[key] = value
    item.properties = properties

    raw_links = data.get("magick_links") or data.get("magicks") or []
    if raw_links:
        item.magick_links.clear()
        session.flush()
        seen_magicks: set[str] = set()
        for link_entry in raw_links:
            if isinstance(link_entry, dict):
                m_name = str(
                    link_entry.get("name") or link_entry.get("magick") or ""
                ).strip()
                rel_type = link_entry.get("relationship_type")
                rel_desc = link_entry.get("description")
            else:
                m_name = str(link_entry).strip()
                rel_type = None
                rel_desc = None
            if not m_name or m_name.casefold() in seen_magicks:
                continue
            seen_magicks.add(m_name.casefold())
            magick = _resolve_magick(
                session, book, m_name, cache=_magick_cache)
            item.magick_links.append(
                MagickEquipage(
                    magick=magick,
                    relationship_type=rel_type,
                    description=rel_desc,
                )
            )

    session.flush()
    return item


def create_equipage(
    session: Session,
    source: Book | UUID | str,
    equipage_data: Iterable[dict[str, Any]] | dict[str, Iterable[dict[str, Any]]],
) -> list[Equipage]:
    """Persist parsed equipage records (a list of item dicts or a category-keyed dict)."""

    book = _get_or_create_book(session, source)
    magick_cache: dict[str, Magick] = {}
    created: list[Equipage] = []

    if isinstance(equipage_data, dict):
        for category, items in equipage_data.items():
            if not isinstance(items, Iterable):
                continue
            for item in items:
                if not isinstance(item, dict) or not str(item.get("name", "")).strip():
                    continue
                created.append(
                    create_equipage_item(
                        session,
                        book,
                        item,
                        default_category=str(category),
                        _magick_cache=magick_cache,
                    )
                )
        return created

    for item in equipage_data:
        if not isinstance(item, dict) or not str(item.get("name", "")).strip():
            continue
        created.append(
            create_equipage_item(session, book, item,
                                 _magick_cache=magick_cache)
        )
    return created


def get_equipage_by_id(session: Session, equipage_id: int) -> Equipage | None:
    """Return the :class:`Equipage` with primary key *equipage_id*, or ``None``."""

    return session.get(Equipage, equipage_id)


def get_equipage_by_name(
    session: Session,
    name: str,
    source_id: UUID | None = None,
    category: str | None = None,
) -> Equipage | None:
    """Return the :class:`Equipage` matching *name* (optionally scoped to *source_id* and *category*)."""

    stmt = select(Equipage).where(Equipage.name == name)
    if source_id is not None:
        stmt = stmt.where(Equipage.source_id == source_id)
    if category is not None:
        stmt = stmt.where(Equipage.category == category)
    return session.scalar(stmt)


def get_equipage(
    session: Session,
    source_id: UUID | None = None,
    category: str | None = None,
) -> list[Equipage]:
    """Return all :class:`Equipage` records (optionally filtered by *source_id* and *category*)."""

    stmt = select(Equipage).order_by(Equipage.id)
    if source_id is not None:
        stmt = stmt.where(Equipage.source_id == source_id)
    if category is not None:
        stmt = stmt.where(Equipage.category == category)
    return list(session.scalars(stmt).all())


__all__ = [
    "create_equipage",
    "create_equipage_item",
    "get_equipage",
    "get_equipage_by_id",
    "get_equipage_by_name",
]
