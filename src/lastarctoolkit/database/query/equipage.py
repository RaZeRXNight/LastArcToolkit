"""Create and read queries for Equipage entities."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
import re
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from lastarctoolkit.database.models.book_models import (
    Book,
    Equipage,
    Magick,
    MagickEquipage,
)
from lastarctoolkit.database.query.book import get_or_create_book
from lastarctoolkit.database.query.magick import (
    create_magick,
    get_magick_by_name,
)
from lastarctoolkit.shared.database_query import apply_query_options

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
        "performances",
    }
)

_LEARN_EFFECT_PATTERN = re.compile(r"^\s*learn\s+([^.\n]+?)\.?\s*$", re.IGNORECASE)
_SCROLL_PREFIX_PATTERN = re.compile(r"^(?:magick\s+|spell\s+)?scroll\s+of\s+", re.IGNORECASE)
_SCROLL_SUFFIX_PATTERN = re.compile(r"\s+(?:magick\s+|spell\s+)?scroll$", re.IGNORECASE)
_SCORE_PREFIX_PATTERN = re.compile(r"^(?:orchestral\s+)?score\s+of\s+", re.IGNORECASE)
_SCORE_SUFFIX_PATTERN = re.compile(r"\s+(?:orchestral\s+)?score$", re.IGNORECASE)


def is_magick_scroll_category(category: str | None) -> bool:
    """Return ``True`` when *category* represents a Magick / Spell Scroll table."""

    normalized = (category or "").strip().casefold()
    if not normalized:
        return False
    return (
        normalized.endswith("magick scrolls")
        or normalized.endswith("magick scroll")
        or normalized in {"spell scrolls", "spell scroll"}
    )


def is_orchestral_score_category(category: str | None) -> bool:
    """Return ``True`` when *category* represents the Orchestral Scores table."""

    normalized = (category or "").strip().casefold()
    return normalized in {"orchestral scores", "orchestral score"}


def extract_scroll_or_score_target(
    name: str,
    category: str | None,
    *,
    effect: str | None = None,
    description: str | None = None,
    magicks: Sequence[str] | None = None,
    performances: Sequence[str] | None = None,
) -> tuple[str, str] | None:
    """Resolve ``('magick' | 'performances', target_name)`` for scroll/score equipage."""

    if is_magick_scroll_category(category):
        if magicks:
            for m_name in magicks:
                cleaned = str(m_name).strip()
                if cleaned:
                    return ("magick", cleaned)
        for text in (effect, description):
            if text:
                match = _LEARN_EFFECT_PATTERN.match(text)
                if match and match.group(1).strip():
                    return ("magick", match.group(1).strip())
        cleaned_name = _SCROLL_SUFFIX_PATTERN.sub(
            "", _SCROLL_PREFIX_PATTERN.sub("", (name or "").strip())
        ).strip()
        return ("magick", cleaned_name) if cleaned_name else None

    if is_orchestral_score_category(category):
        if performances:
            for p_name in performances:
                cleaned = str(p_name).strip()
                if cleaned:
                    return ("performances", cleaned)
        for text in (effect, description):
            if text:
                match = _LEARN_EFFECT_PATTERN.match(text)
                if match and match.group(1).strip():
                    return ("performances", match.group(1).strip())
        cleaned_name = _SCORE_SUFFIX_PATTERN.sub(
            "", _SCORE_PREFIX_PATTERN.sub("", (name or "").strip())
        ).strip()
        return ("performances", cleaned_name) if cleaned_name else None

    return None


def _resolve_magick(
    session: Session,
    book: Book,
    name: str,
    cache: dict[str, Magick] | None = None,
) -> Magick:
    key = name.casefold()
    if cache is not None and key in cache:
        return cache[key]
    magick = get_magick_by_name(session, name, source_id=book.uuid) or create_magick(
        session, book, {"name": name}
    )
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

    book = get_or_create_book(session, source)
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

    has_links_key = "magick_links" in data or "magicks" in data
    raw_links = data.get("magick_links") or data.get("magicks") or []
    if has_links_key:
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

    book = get_or_create_book(session, source)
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

    stmt = select(Equipage).where(func.lower(Equipage.name) == name.casefold())
    if source_id is not None:
        stmt = stmt.where(Equipage.source_id == source_id)
    if category is not None:
        stmt = stmt.where(Equipage.category == category)
    return session.scalar(stmt.order_by(Equipage.id.asc()))


_EQUIPAGE_SORT_COLUMNS: dict[str, Any] = {
    "id": Equipage.id,
    "name": Equipage.name,
    "category": Equipage.category,
    "cost": Equipage.cost,
    "availability": Equipage.availability,
    "bulk": Equipage.bulk,
}


def get_equipage(
    session: Session,
    source_id: UUID | Sequence[UUID] | None = None,
    category: str | None = None,
    *,
    query: str | None = None,
    name: str | None = None,
    availability: str | None = None,
    cost: str | None = None,
    bulk: str | None = None,
    sort_by: str = "id",
    sort_order: str = "asc",
    limit: int | None = None,
    offset: int | None = None,
) -> list[Equipage]:
    """Return :class:`Equipage` records matching the supplied filters."""

    stmt = apply_query_options(
        select(Equipage).options(
            selectinload(Equipage.magick_links).joinedload(
                MagickEquipage.magick
            )
        ),
        Equipage,
        source_id=source_id,
        query=query,
        search_columns=(
            Equipage.name,
            Equipage.category,
            Equipage.description,
        ),
        ilike_filters=(
            (Equipage.name, name),
            (Equipage.category, category),
            (Equipage.bulk, bulk),
        ),
        exact_filters=(
            (Equipage.availability, availability),
            (Equipage.cost, cost),
        ),
        sort_columns=_EQUIPAGE_SORT_COLUMNS,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )
    return list(session.scalars(stmt).all())


def equipage_to_dict(item: Equipage) -> dict[str, Any]:
    """Serialize an :class:`Equipage` model into the parser dictionary schema."""

    result: dict[str, Any] = dict(item.properties) if item.properties else {}
    result["name"] = item.name
    result["category"] = item.category
    result["cost"] = item.cost or ""
    if item.availability is not None:
        result["availability"] = item.availability
    if item.description is not None:
        result["description"] = item.description
    if item.crafting is not None or "description" in result or "availability" in result:
        result["crafting"] = item.crafting
    if item.cursed_item is not None:
        result["cursed_item"] = item.cursed_item
    if item.bulk is not None:
        result["bulk"] = item.bulk
    if item.magick_links:
        result["magicks"] = [
            link.magick.name for link in item.magick_links if link.magick
        ]
    target = extract_scroll_or_score_target(
        item.name,
        item.category,
        effect=result.get("effect") if isinstance(result.get("effect"), str) else None,
        description=item.description,
        magicks=result.get("magicks"),
    )
    if target is not None:
        target_type, target_name = target
        if target_type == "magick" and not result.get("magicks"):
            result["magicks"] = [target_name]
        elif target_type == "performances" and not result.get("performances"):
            result["performances"] = [target_name]
    return result


__all__ = [
    "create_equipage",
    "create_equipage_item",
    "equipage_to_dict",
    "extract_scroll_or_score_target",
    "get_equipage",
    "get_equipage_by_id",
    "get_equipage_by_name",
    "is_magick_scroll_category",
    "is_orchestral_score_category",
]
