"""Shared database query validation, filtering, sorting, and dispatching helpers."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeVar
from uuid import UUID

from sqlalchemy import Select, false, func, or_
from sqlalchemy.orm import Session

from lastarctoolkit.shared.constants import (
    ALLOWED_SORT_ORDERS,
    DEFAULT_QUERY_LIMIT,
    DEFAULT_QUERY_OFFSET,
    DEFAULT_SORT_BY,
    DEFAULT_SORT_ORDER,
    ELEMENT_ALLOWED_FILTERS,
    ELEMENT_SORT_FIELDS,
    ELEMENT_TYPE_ALIASES,
    MAX_QUERY_LIMIT,
    MIN_QUERY_LIMIT,
    ElementType,
)

TModel = TypeVar("TModel")


def resolve_uuid(value: UUID | str) -> UUID:
    """Convert *value* into a :class:`~uuid.UUID`, raising ``ValueError`` if invalid."""

    return value if isinstance(value, UUID) else UUID(str(value).strip())


def _escape_like(value: str) -> str:
    """Escape SQL LIKE wildcard characters (``\\``, ``%``, ``_``)."""

    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def resolve_pagination(
    limit: int | None = None,
    offset: int | None = None,
) -> tuple[int, int]:
    """Validate and resolve *limit* and *offset* against forced pagination bounds."""

    if isinstance(limit, bool):
        raise ValueError(f"limit must be an integer, got {limit!r}")
    if isinstance(offset, bool):
        raise ValueError(f"offset must be an integer, got {offset!r}")

    resolved_limit = DEFAULT_QUERY_LIMIT if limit is None else limit
    if resolved_limit < MIN_QUERY_LIMIT or resolved_limit > MAX_QUERY_LIMIT:
        raise ValueError(
            f"limit must be between {MIN_QUERY_LIMIT} and {MAX_QUERY_LIMIT}, got {limit}"
        )

    resolved_offset = DEFAULT_QUERY_OFFSET if offset is None else offset
    if resolved_offset < 0:
        raise ValueError(f"offset must be >= 0, got {offset}")

    return resolved_limit, resolved_offset


def apply_query_options(
    stmt: Select[tuple[TModel]],
    model: Any,
    *,
    source_id: UUID | Sequence[UUID] | None = None,
    query: str | None = None,
    search_columns: Sequence[Any] = (),
    ilike_filters: Sequence[tuple[Any, str | None]] = (),
    exact_filters: Sequence[tuple[Any, str | None]] = (),
    eq_filters: Sequence[tuple[Any, Any]] = (),
    bool_filters: Sequence[tuple[Any, bool | None]] = (),
    sort_columns: dict[str, Any] | None = None,
    sort_by: str = DEFAULT_SORT_BY,
    sort_order: str = DEFAULT_SORT_ORDER,
    limit: int | None = None,
    offset: int | None = None,
) -> Select[tuple[TModel]]:
    """Validate and apply filtering, sorting, and forced pagination to *stmt*."""

    if sort_order not in ALLOWED_SORT_ORDERS:
        raise ValueError(
            f"Unsupported sort_order '{sort_order}'. Expected 'asc' or 'desc'."
        )
    resolved_limit, resolved_offset = resolve_pagination(
        limit=limit,
        offset=offset,
    )

    resolved_sort_columns = (
        sort_columns if sort_columns is not None else {"id": model.id}
    )
    column = resolved_sort_columns.get(sort_by)
    if column is None:
        raise ValueError(f"Unsupported sort_by '{sort_by}'")

    if source_id is not None:
        if isinstance(source_id, (UUID, str)):
            stmt = stmt.where(model.source_id == resolve_uuid(source_id))
        else:
            unique_source_ids = tuple(
                dict.fromkeys(resolve_uuid(sid) for sid in source_id)
            )
            if not unique_source_ids:
                stmt = stmt.where(false())
            elif len(unique_source_ids) == 1:
                stmt = stmt.where(model.source_id == unique_source_ids[0])
            else:
                stmt = stmt.where(model.source_id.in_(unique_source_ids))

    cleaned_query = query.strip() if isinstance(query, str) else ""
    if cleaned_query and search_columns:
        pattern = f"%{_escape_like(cleaned_query)}%"
        stmt = stmt.where(
            or_(*[col.ilike(pattern, escape="\\") for col in search_columns])
        )

    for col, value in ilike_filters:
        cleaned = value.strip() if isinstance(value, str) else ""
        if cleaned:
            stmt = stmt.where(
                col.ilike(f"%{_escape_like(cleaned)}%", escape="\\")
            )

    for col, value in exact_filters:
        cleaned = value.strip() if isinstance(value, str) else ""
        if cleaned:
            stmt = stmt.where(func.lower(col) == cleaned.lower())

    for col, value in eq_filters:
        if value is not None:
            stmt = stmt.where(col == value)

    for col, value in bool_filters:
        if value is not None:
            stmt = stmt.where(col.is_(value))

    ordering = (
        column.desc().nulls_last()
        if sort_order == "desc"
        else column.asc().nulls_last()
    )
    stmt = stmt.order_by(ordering, model.id.asc())

    stmt = stmt.offset(resolved_offset).limit(resolved_limit)

    return stmt


@dataclass(frozen=True)
class ElementQuerySpec:
    """Configuration for querying and serializing a specific element type."""

    element_type: ElementType
    db_query: Callable[..., Iterable[Any]]
    serializer: Callable[[Any], dict[str, Any]]
    pdf_extractor: Callable[[Any], list[dict[str, Any]]]
    allowed_filters: tuple[str, ...]
    sort_fields: tuple[str, ...]


def _extract_pdf_classes(parser: Any) -> list[dict[str, Any]]:
    base = list(parser.parseClasses())
    adv_fn = getattr(parser, "parseAdvancedClasses", None)
    advanced = list(adv_fn()) if callable(adv_fn) else []
    return [*base, *advanced]


def _extract_pdf_aeons(parser: Any) -> list[dict[str, Any]]:
    fn = getattr(parser, "parseAeons", None)
    return list(fn()) if callable(fn) else []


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
        aeon_to_dict,
        class_to_dict,
        equipage_to_dict,
        get_aeons,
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
            allowed_filters=ELEMENT_ALLOWED_FILTERS[ElementType.monsters],
            sort_fields=ELEMENT_SORT_FIELDS[ElementType.monsters],
        ),
        ElementType.races: ElementQuerySpec(
            element_type=ElementType.races,
            db_query=get_races,
            serializer=race_to_dict,
            pdf_extractor=lambda parser: list(parser.parseRaces()),
            allowed_filters=ELEMENT_ALLOWED_FILTERS[ElementType.races],
            sort_fields=ELEMENT_SORT_FIELDS[ElementType.races],
        ),
        ElementType.classes: ElementQuerySpec(
            element_type=ElementType.classes,
            db_query=get_classes,
            serializer=class_to_dict,
            pdf_extractor=_extract_pdf_classes,
            allowed_filters=ELEMENT_ALLOWED_FILTERS[ElementType.classes],
            sort_fields=ELEMENT_SORT_FIELDS[ElementType.classes],
        ),
        ElementType.equipage: ElementQuerySpec(
            element_type=ElementType.equipage,
            db_query=get_equipage,
            serializer=equipage_to_dict,
            pdf_extractor=_extract_pdf_equipage,
            allowed_filters=ELEMENT_ALLOWED_FILTERS[ElementType.equipage],
            sort_fields=ELEMENT_SORT_FIELDS[ElementType.equipage],
        ),
        ElementType.skills: ElementQuerySpec(
            element_type=ElementType.skills,
            db_query=get_skills,
            serializer=skill_to_dict,
            pdf_extractor=lambda parser: list(parser.parseSkills()),
            allowed_filters=ELEMENT_ALLOWED_FILTERS[ElementType.skills],
            sort_fields=ELEMENT_SORT_FIELDS[ElementType.skills],
        ),
        ElementType.technicks: ElementQuerySpec(
            element_type=ElementType.technicks,
            db_query=get_technicks,
            serializer=technick_to_dict,
            pdf_extractor=lambda parser: list(parser.parseTechnicks()),
            allowed_filters=ELEMENT_ALLOWED_FILTERS[ElementType.technicks],
            sort_fields=ELEMENT_SORT_FIELDS[ElementType.technicks],
        ),
        ElementType.magick: ElementQuerySpec(
            element_type=ElementType.magick,
            db_query=get_magicks,
            serializer=magick_to_dict,
            pdf_extractor=_extract_pdf_spells,
            allowed_filters=ELEMENT_ALLOWED_FILTERS[ElementType.magick],
            sort_fields=ELEMENT_SORT_FIELDS[ElementType.magick],
        ),
        ElementType.magick_schools: ElementQuerySpec(
            element_type=ElementType.magick_schools,
            db_query=get_magick_schools,
            serializer=magick_school_to_dict,
            pdf_extractor=_extract_pdf_schools,
            allowed_filters=ELEMENT_ALLOWED_FILTERS[ElementType.magick_schools],
            sort_fields=ELEMENT_SORT_FIELDS[ElementType.magick_schools],
        ),
        ElementType.high_arcana: ElementQuerySpec(
            element_type=ElementType.high_arcana,
            db_query=get_high_arcana,
            serializer=high_arcana_to_dict,
            pdf_extractor=_extract_pdf_high_arcana,
            allowed_filters=ELEMENT_ALLOWED_FILTERS[ElementType.high_arcana],
            sort_fields=ELEMENT_SORT_FIELDS[ElementType.high_arcana],
        ),
        ElementType.performances: ElementQuerySpec(
            element_type=ElementType.performances,
            db_query=get_performances,
            serializer=performance_to_dict,
            pdf_extractor=lambda parser: list(parser.parsePerformances()),
            allowed_filters=ELEMENT_ALLOWED_FILTERS[ElementType.performances],
            sort_fields=ELEMENT_SORT_FIELDS[ElementType.performances],
        ),
        ElementType.aeons: ElementQuerySpec(
            element_type=ElementType.aeons,
            db_query=get_aeons,
            serializer=aeon_to_dict,
            pdf_extractor=_extract_pdf_aeons,
            allowed_filters=ELEMENT_ALLOWED_FILTERS[ElementType.aeons],
            sort_fields=ELEMENT_SORT_FIELDS[ElementType.aeons],
        ),
    }
    return _ELEMENT_QUERY_REGISTRY


def resolve_element_type(element_type: ElementType | str) -> ElementType:
    """Resolve *element_type* (or an alias) into a canonical :class:`ElementType`."""

    if isinstance(element_type, ElementType):
        return element_type

    normalized = str(element_type).strip().lower()
    resolved = ELEMENT_TYPE_ALIASES.get(normalized)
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


def _serialize_record(
    spec: ElementQuerySpec,
    record: Any,
    *,
    include_metadata: bool = False,
) -> dict[str, Any]:
    data = spec.serializer(record)
    if not include_metadata:
        return data
    serialized = dict(data)
    record_id = getattr(record, "id", None)
    if record_id is not None:
        serialized["id"] = record_id
    record_source_id = getattr(record, "source_id", None)
    if record_source_id is not None:
        serialized["source_id"] = str(record_source_id)
    if spec.element_type == ElementType.classes:
        serialized.setdefault(
            "class_tier", getattr(record, "class_tier", None) or "base"
        )
    return serialized


def _attach_supplemental_trees_to_class_results(
    session: Session,
    serialized_rows: list[dict[str, Any]],
    *,
    source_id: Any = None,
) -> None:
    """Attach matching supplemental talent trees to serialized class query rows."""

    if not serialized_rows:
        return

    from sqlalchemy import select
    from sqlalchemy.orm import joinedload, selectinload

    from lastarctoolkit.database.models.book_models import SupplementalTalentTree

    class_names_lower = {
        str(row.get("name") or "").strip().casefold()
        for row in serialized_rows
        if str(row.get("name") or "").strip()
    }
    if not class_names_lower:
        return

    stmt = (
        select(SupplementalTalentTree)
        .options(
            selectinload(SupplementalTalentTree.talents),
            joinedload(SupplementalTalentTree.source),
        )
        .where(func.lower(SupplementalTalentTree.target_class_name).in_(class_names_lower))
        .order_by(
            SupplementalTalentTree.sort_order.asc(),
            SupplementalTalentTree.id.asc(),
        )
    )
    if source_id is not None:
        if isinstance(source_id, (UUID, str)):
            stmt = stmt.where(
                SupplementalTalentTree.source_id == resolve_uuid(source_id)
            )
        else:
            uids = tuple(dict.fromkeys(resolve_uuid(sid) for sid in source_id))
            if uids:
                stmt = stmt.where(SupplementalTalentTree.source_id.in_(uids))

    trees = list(session.scalars(stmt).all())
    by_class: dict[str, list[dict[str, Any]]] = {}
    for tree in trees:
        key = tree.target_class_name.strip().casefold()
        by_class.setdefault(key, []).append(
            {
                "id": tree.id,
                "name": tree.name,
                "target_class": tree.target_class_name,
                "target_class_tier": tree.target_class_tier or "base",
                "description": tree.description or "",
                "talents": [
                    {
                        "name": t.name,
                        "description": t.description or "",
                        "prerequisites": list(t.prerequisites or []),
                    }
                    for t in tree.talents
                ],
                "source": (
                    {"uuid": str(tree.source.uuid), "name": tree.source.name}
                    if tree.source is not None
                    else None
                ),
            }
        )

    for row in serialized_rows:
        key = str(row.get("name") or "").strip().casefold()
        row["supplemental_talent_trees"] = list(by_class.get(key) or [])


def _run_db_query_and_serialize(
    session: Session,
    spec: ElementQuerySpec,
    *,
    active_filters: Mapping[str, Any],
    sort_by: str,
    sort_order: str,
    limit: int,
    offset: int,
    include_metadata: bool,
) -> list[dict[str, Any]]:
    records = spec.db_query(
        session,
        **active_filters,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )
    serialized = [
        _serialize_record(spec, record, include_metadata=include_metadata)
        for record in records
    ]
    if include_metadata and spec.element_type == ElementType.classes:
        _attach_supplemental_trees_to_class_results(
            session,
            serialized,
            source_id=active_filters.get("source_id"),
        )
    return serialized


def validate_element_query_params(
    element_type: ElementType | str,
    *,
    filters: Mapping[str, Any] | None = None,
    sort_by: str = DEFAULT_SORT_BY,
    sort_order: str = DEFAULT_SORT_ORDER,
) -> tuple[ElementQuerySpec, dict[str, Any]]:
    """Validate *filters*, *sort_by*, and *sort_order* for *element_type* without running a DB query."""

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

    if sort_order not in ALLOWED_SORT_ORDERS:
        raise ValueError(
            f"Unsupported sort_order '{sort_order}'. Expected 'asc' or 'desc'."
        )

    if sort_by not in spec.sort_fields:
        valid_sort = ", ".join(spec.sort_fields)
        raise ValueError(
            f"Unsupported sort_by '{sort_by}' for '{spec.element_type.value}'. "
            f"Allowed sort fields: {valid_sort}."
        )

    return spec, active_filters


def query_elements(
    element_type: ElementType | str,
    *,
    filters: Mapping[str, Any] | None = None,
    sort_by: str = DEFAULT_SORT_BY,
    sort_order: str = DEFAULT_SORT_ORDER,
    limit: int | None = None,
    offset: int | None = None,
    session: Session | None = None,
    path: str | Path | None = None,
    pdf_parser_cls: Callable[[str], Any] | None = None,
    include_metadata: bool = False,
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
                sort_by != DEFAULT_SORT_BY,
                sort_order != DEFAULT_SORT_ORDER,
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

    spec, active_filters = validate_element_query_params(
        spec.element_type,
        filters=active_filters,
        sort_by=sort_by,
        sort_order=sort_order,
    )

    resolved_limit, resolved_offset = resolve_pagination(
        limit=limit,
        offset=offset,
    )

    if session is not None:
        return _run_db_query_and_serialize(
            session,
            spec,
            active_filters=active_filters,
            sort_by=sort_by,
            sort_order=sort_order,
            limit=resolved_limit,
            offset=resolved_offset,
            include_metadata=include_metadata,
        )

    from lastarctoolkit.database import get_session, init_db

    init_db()
    with get_session() as managed_session:
        return _run_db_query_and_serialize(
            managed_session,
            spec,
            active_filters=active_filters,
            sort_by=sort_by,
            sort_order=sort_order,
            limit=resolved_limit,
            offset=resolved_offset,
            include_metadata=include_metadata,
        )


__all__ = [
    "ElementQuerySpec",
    "ElementType",
    "apply_query_options",
    "get_element_query_registry",
    "get_element_query_spec",
    "query_elements",
    "resolve_element_type",
    "resolve_pagination",
    "resolve_uuid",
    "validate_element_query_params",
]
