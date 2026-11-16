"""Shared database query validation, filtering, sorting, and dispatching helpers."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any, TypeVar
from uuid import UUID

from sqlalchemy import Select, func, or_
from sqlalchemy.orm import Session

TModel = TypeVar("TModel")


def apply_query_options(
    stmt: Select[tuple[TModel]],
    model: Any,
    *,
    source_id: UUID | None = None,
    query: str | None = None,
    search_columns: Sequence[Any] = (),
    ilike_filters: Sequence[tuple[Any, str | None]] = (),
    exact_filters: Sequence[tuple[Any, str | None]] = (),
    eq_filters: Sequence[tuple[Any, Any]] = (),
    bool_filters: Sequence[tuple[Any, bool | None]] = (),
    sort_columns: dict[str, Any] | None = None,
    sort_by: str = "id",
    sort_order: str = "asc",
    limit: int | None = None,
    offset: int | None = None,
) -> Select[tuple[TModel]]:
    """Validate and apply filtering, sorting, and pagination to *stmt*."""

    if sort_order not in ("asc", "desc"):
        raise ValueError(
            f"Unsupported sort_order '{sort_order}'. Expected 'asc' or 'desc'."
        )
    if limit is not None and limit < 0:
        raise ValueError(f"limit must be >= 0, got {limit}")
    if offset is not None and offset < 0:
        raise ValueError(f"offset must be >= 0, got {offset}")

    resolved_sort_columns = (
        sort_columns if sort_columns is not None else {"id": model.id}
    )
    column = resolved_sort_columns.get(sort_by)
    if column is None:
        raise ValueError(f"Unsupported sort_by '{sort_by}'")

    if source_id is not None:
        stmt = stmt.where(model.source_id == source_id)

    if query and search_columns:
        pattern = f"%{query}%"
        stmt = stmt.where(or_(*[col.ilike(pattern) for col in search_columns]))

    for col, value in ilike_filters:
        if value:
            stmt = stmt.where(col.ilike(f"%{value}%"))

    for col, value in exact_filters:
        if value:
            stmt = stmt.where(func.lower(col) == value.lower())

    for col, value in eq_filters:
        if value is not None:
            stmt = stmt.where(col == value)

    for col, value in bool_filters:
        if value is not None:
            stmt = stmt.where(col.is_(value))

    ordering = column.desc() if sort_order == "desc" else column.asc()
    stmt = stmt.order_by(ordering, model.id.asc())

    if offset is not None:
        stmt = stmt.offset(offset)

    if limit is not None:
        stmt = stmt.limit(limit)

    return stmt


class ElementType(str, Enum):
    """Supported compendium element types for database and PDF queries."""

    monsters = "monsters"
    races = "races"
    classes = "classes"
    equipage = "equipage"
    skills = "skills"
    technicks = "technicks"
    magick = "magick"
    magick_schools = "magick_schools"
    high_arcana = "high_arcana"
    performances = "performances"


_ELEMENT_TYPE_ALIASES: dict[str, ElementType] = {
    "monster": ElementType.monsters,
    "monsters": ElementType.monsters,
    "race": ElementType.races,
    "races": ElementType.races,
    "class": ElementType.classes,
    "classes": ElementType.classes,
    "base_classes": ElementType.classes,
    "equipage": ElementType.equipage,
    "skill": ElementType.skills,
    "skills": ElementType.skills,
    "technick": ElementType.technicks,
    "technicks": ElementType.technicks,
    "magick": ElementType.magick,
    "magicks": ElementType.magick,
    "spells": ElementType.magick,
    "magick_schools": ElementType.magick_schools,
    "magick-schools": ElementType.magick_schools,
    "schools": ElementType.magick_schools,
    "high_arcana": ElementType.high_arcana,
    "high-arcana": ElementType.high_arcana,
    "performance": ElementType.performances,
    "performances": ElementType.performances,
}


@dataclass(frozen=True)
class ElementQuerySpec:
    """Configuration for querying and serializing a specific element type."""

    element_type: ElementType
    db_query: Callable[..., Iterable[Any]]
    serializer: Callable[[Any], dict[str, Any]]
    pdf_extractor: Callable[[Any], list[dict[str, Any]]]
    allowed_filters: tuple[str, ...]
    sort_fields: tuple[str, ...]


def _extract_pdf_equipage(parser: Any) -> list[dict[str, Any]]:
    raw = parser.parseEquipage()
    if isinstance(raw, dict):
        items: list[dict[str, Any]] = []
        for category, cat_items in raw.items():
            if not isinstance(cat_items, Iterable):
                continue
            for item in cat_items:
                if isinstance(item, dict):
                    entry = dict(item)
                    entry.setdefault("category", str(category))
                    items.append(entry)
        return items
    return list(raw)


def _extract_pdf_spells(parser: Any) -> list[dict[str, Any]]:
    raw = parser.parseMagick()
    if isinstance(raw, dict):
        return list(raw.get("spells") or raw.get("magicks") or [])
    return list(raw)


def _extract_pdf_schools(parser: Any) -> list[dict[str, Any]]:
    raw = parser.parseMagick()
    if isinstance(raw, dict):
        return list(raw.get("schools") or [])
    return []


def _extract_pdf_high_arcana(parser: Any) -> list[dict[str, Any]]:
    raw = parser.parseMagick()
    if isinstance(raw, dict):
        return list(raw.get("high_arcana") or [])
    return []


_ELEMENT_QUERY_REGISTRY: dict[ElementType, ElementQuerySpec] | None = None


def get_element_query_registry() -> dict[ElementType, ElementQuerySpec]:
    """Return the mapping of :class:`ElementType` to :class:`ElementQuerySpec`."""

    global _ELEMENT_QUERY_REGISTRY
    if _ELEMENT_QUERY_REGISTRY is not None:
        return _ELEMENT_QUERY_REGISTRY

    from lastarctoolkit.database.query import (
        class_to_dict,
        equipage_to_dict,
        get_classes,
        get_equipage,
        get_high_arcana,
        get_magick_schools,
        get_magicks,
        get_monsters,
        get_performances,
        get_races,
        get_skills,
        get_technicks,
        high_arcana_to_dict,
        magick_school_to_dict,
        magick_to_dict,
        monster_to_dict,
        performance_to_dict,
        race_to_dict,
        skill_to_dict,
        technick_to_dict,
    )

    _ELEMENT_QUERY_REGISTRY = {
        ElementType.monsters: ElementQuerySpec(
            element_type=ElementType.monsters,
            db_query=get_monsters,
            serializer=monster_to_dict,
            pdf_extractor=lambda parser: list(parser.parseMonsters()),
            allowed_filters=(
                "source_id",
                "query",
                "name",
                "cr",
                "monster_type",
                "size",
                "alignment",
                "level",
            ),
            sort_fields=(
                "id",
                "name",
                "cr",
                "xp",
                "hp",
                "mp",
                "level",
                "size",
                "type",
                "alignment",
            ),
        ),
        ElementType.races: ElementQuerySpec(
            element_type=ElementType.races,
            db_query=get_races,
            serializer=race_to_dict,
            pdf_extractor=lambda parser: list(parser.parseRaces()),
            allowed_filters=("source_id", "query", "name"),
            sort_fields=("id", "name"),
        ),
        ElementType.classes: ElementQuerySpec(
            element_type=ElementType.classes,
            db_query=get_classes,
            serializer=class_to_dict,
            pdf_extractor=lambda parser: list(parser.parseClasses()),
            allowed_filters=(
                "source_id",
                "query",
                "name",
                "hit_points",
                "mana_points",
            ),
            sort_fields=(
                "id",
                "name",
                "hit_points",
                "mana_points",
                "initiative",
            ),
        ),
        ElementType.equipage: ElementQuerySpec(
            element_type=ElementType.equipage,
            db_query=get_equipage,
            serializer=equipage_to_dict,
            pdf_extractor=_extract_pdf_equipage,
            allowed_filters=(
                "source_id",
                "query",
                "name",
                "category",
                "availability",
                "cost",
                "bulk",
            ),
            sort_fields=(
                "id",
                "name",
                "category",
                "cost",
                "availability",
                "bulk",
            ),
        ),
        ElementType.skills: ElementQuerySpec(
            element_type=ElementType.skills,
            db_query=get_skills,
            serializer=skill_to_dict,
            pdf_extractor=lambda parser: list(parser.parseSkills()),
            allowed_filters=(
                "source_id",
                "query",
                "name",
                "attribute",
                "trained_only",
                "armour_check_penalty",
            ),
            sort_fields=("id", "name", "attribute", "trained_only"),
        ),
        ElementType.technicks: ElementQuerySpec(
            element_type=ElementType.technicks,
            db_query=get_technicks,
            serializer=technick_to_dict,
            pdf_extractor=lambda parser: list(parser.parseTechnicks()),
            allowed_filters=("source_id", "query", "name"),
            sort_fields=("id", "name"),
        ),
        ElementType.magick: ElementQuerySpec(
            element_type=ElementType.magick,
            db_query=get_magicks,
            serializer=magick_to_dict,
            pdf_extractor=_extract_pdf_spells,
            allowed_filters=(
                "source_id",
                "query",
                "name",
                "school",
                "mp_cost",
                "time",
                "target",
            ),
            sort_fields=("id", "name", "mp_cost", "school", "time", "target"),
        ),
        ElementType.magick_schools: ElementQuerySpec(
            element_type=ElementType.magick_schools,
            db_query=get_magick_schools,
            serializer=magick_school_to_dict,
            pdf_extractor=_extract_pdf_schools,
            allowed_filters=("source_id", "query", "name"),
            sort_fields=("id", "name"),
        ),
        ElementType.high_arcana: ElementQuerySpec(
            element_type=ElementType.high_arcana,
            db_query=get_high_arcana,
            serializer=high_arcana_to_dict,
            pdf_extractor=_extract_pdf_high_arcana,
            allowed_filters=("source_id", "query", "name"),
            sort_fields=("id", "name"),
        ),
        ElementType.performances: ElementQuerySpec(
            element_type=ElementType.performances,
            db_query=get_performances,
            serializer=performance_to_dict,
            pdf_extractor=lambda parser: list(parser.parsePerformances()),
            allowed_filters=("source_id", "query", "name", "check"),
            sort_fields=("id", "name", "check"),
        ),
    }
    return _ELEMENT_QUERY_REGISTRY


def resolve_element_type(element_type: ElementType | str) -> ElementType:
    """Resolve *element_type* (or an alias) into a canonical :class:`ElementType`."""

    if isinstance(element_type, ElementType):
        return element_type

    normalized = str(element_type).strip().lower()
    resolved = _ELEMENT_TYPE_ALIASES.get(normalized)
    if resolved is None:
        valid = ", ".join(e.value for e in ElementType)
        raise ValueError(
            f"Unsupported element type '{element_type}'. Expected one of: {valid}."
        )
    return resolved


def get_element_query_spec(
    element_type: ElementType | str,
) -> ElementQuerySpec:
    """Return the :class:`ElementQuerySpec` for *element_type*."""

    resolved = resolve_element_type(element_type)
    return get_element_query_registry()[resolved]


def query_elements(
    element_type: ElementType | str,
    *,
    filters: Mapping[str, Any] | None = None,
    sort_by: str = "id",
    sort_order: str = "asc",
    limit: int | None = None,
    offset: int | None = None,
    session: Session | None = None,
    path: str | Path | None = None,
    pdf_parser_cls: Callable[[str], Any] | None = None,
) -> list[dict[str, Any]]:
    """Query and serialize compendium elements by *element_type* from the DB or a PDF."""

    spec = get_element_query_spec(element_type)
    active_filters = {
        key: value
        for key, value in (filters or {}).items()
        if value is not None
    }

    unsupported_filters = [
        key for key in active_filters if key not in spec.allowed_filters
    ]
    if unsupported_filters:
        unsupported_str = ", ".join(sorted(unsupported_filters))
        allowed_str = ", ".join(spec.allowed_filters)
        raise ValueError(
            f"Unsupported filter(s) for '{spec.element_type.value}': "
            f"{unsupported_str}. Allowed filters: {allowed_str}."
        )

    if path is not None:
        db_options_provided = any(
            [
                bool(active_filters),
                sort_by != "id",
                sort_order != "asc",
                limit is not None,
                offset is not None,
            ]
        )
        if db_options_provided:
            raise ValueError(
                "Querying, sorting, and pagination options are only "
                "supported when querying the database "
                "(cannot be combined with --path)."
            )
        if pdf_parser_cls is None:
            from lastarctoolkit.dataExtractors import pdfParserV1

            pdf_parser_cls = pdfParserV1
        parser = pdf_parser_cls(str(path))
        return spec.pdf_extractor(parser)

    if sort_by not in spec.sort_fields:
        valid_sort = ", ".join(spec.sort_fields)
        raise ValueError(
            f"Unsupported sort_by '{sort_by}' for '{spec.element_type.value}'. "
            f"Allowed sort fields: {valid_sort}."
        )

    if session is not None:
        records = spec.db_query(
            session,
            **active_filters,
            sort_by=sort_by,
            sort_order=sort_order,
            limit=limit,
            offset=offset,
        )
        return [spec.serializer(record) for record in records]

    from lastarctoolkit.database import get_session, init_db

    init_db()
    with get_session() as managed_session:
        records = spec.db_query(
            managed_session,
            **active_filters,
            sort_by=sort_by,
            sort_order=sort_order,
            limit=limit,
            offset=offset,
        )
        return [spec.serializer(record) for record in records]


__all__ = [
    "ElementQuerySpec",
    "ElementType",
    "apply_query_options",
    "get_element_query_registry",
    "get_element_query_spec",
    "query_elements",
    "resolve_element_type",
]
