"""Compendium query API endpoints for Last Arc Toolkit."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, HTTPException, Path, Query, Request

from lastarctoolkit.database.query.compendium_item import (
    get_compendium_item_detail,
    get_high_arcana_compatibility_payload,
)

from lastarctoolkit.shared.constants import (
    BOOL_FILTER_KEYS,
    DEFAULT_QUERY_LIMIT,
    DEFAULT_QUERY_OFFSET,
    INT_FILTER_KEYS,
    MAX_QUERY_LIMIT,
    MIN_QUERY_LIMIT,
    RESERVED_QUERY_PARAMS,
    UUID_FILTER_KEYS,
)
from lastarctoolkit.shared.database_query import (
    get_element_query_registry,
    query_elements,
    resolve_element_type,
    resolve_pagination,
    validate_element_query_params,
)
from lastarctoolkit.web.backend.apis.auth import DbSessionDep
from lastarctoolkit.web.backend.apis.caching import (
    PUBLIC_SCHEMA_CACHE_CONTROL,
    build_query_cache_key,
    build_weak_etag,
    check_not_modified,
    get_catalog_fingerprint,
    get_engine_cache_key,
    is_request_debug,
    make_cached_json_response,
    store_and_build_json_response,
)
from lastarctoolkit.web.backend.apis.query_cache import (
    CachedHttpResponse,
    query_response_cache,
    serialize_json_bytes,
)

router = APIRouter(prefix="/v1/api", tags=["compendium"])
compendium_router = router

_RESERVED_QUERY_PARAMS = RESERVED_QUERY_PARAMS
_INT_FILTER_KEYS = INT_FILTER_KEYS
_BOOL_FILTER_KEYS = BOOL_FILTER_KEYS
_UUID_FILTER_KEYS = UUID_FILTER_KEYS


def _parse_int_param(name: str, value: str | None) -> int | None:
    if value is None or not value.strip():
        return None
    try:
        return int(value.strip())
    except ValueError as exc:
        raise ValueError(f"Invalid integer for '{name}': '{value}'.") from exc


def _parse_bool_param(name: str, value: str | None) -> bool | None:
    if value is None or not value.strip():
        return None
    normalized = value.strip().lower()
    if normalized in {"true", "1", "yes"}:
        return True
    if normalized in {"false", "0", "no"}:
        return False
    raise ValueError(
        f"Invalid boolean for '{name}': '{value}'. Expected 'true' or 'false'."
    )


def _parse_uuid_param(name: str, value: str | None) -> UUID | None:
    if value is None or not value.strip():
        return None
    try:
        return UUID(value.strip())
    except ValueError as exc:
        raise ValueError(f"Invalid UUID for '{name}': '{value}'.") from exc


def _parse_uuid_list_param(
    name: str,
    values: list[str] | None,
) -> UUID | list[UUID] | None:
    if not values:
        return None
    parsed: list[UUID] = []
    seen: set[UUID] = set()
    for raw in values:
        for token in raw.split(","):
            cleaned = token.strip()
            if not cleaned:
                continue
            uid = _parse_uuid_param(name, cleaned)
            if uid is not None and uid not in seen:
                seen.add(uid)
                parsed.append(uid)
    if not parsed:
        return None
    if len(parsed) == 1:
        return parsed[0]
    return parsed


def _coerce_filter_value(key: str, raw_value: str | None) -> Any:
    if raw_value is None or not raw_value.strip():
        return None
    if key in _INT_FILTER_KEYS:
        return _parse_int_param(key, raw_value)
    if key in _BOOL_FILTER_KEYS:
        return _parse_bool_param(key, raw_value)
    if key in _UUID_FILTER_KEYS:
        return _parse_uuid_param(key, raw_value)
    return raw_value.strip()


def _canonicalize_query_filters(filters: dict[str, Any]) -> dict[str, Any]:
    canonical: dict[str, Any] = {}
    for key, value in filters.items():
        if key == "source_id":
            if isinstance(value, list):
                canonical[key] = sorted(str(item) for item in value)
            else:
                canonical[key] = str(value)
        elif isinstance(value, str):
            canonical[key] = value.casefold()
        else:
            canonical[key] = value
    return canonical


@router.get("/query/schema")
def get_query_schema(
    request: Request,
) -> Any:
    """Return available element types and their supported filters and sort fields."""

    debug = is_request_debug(request)
    cache_key = build_query_cache_key("static", "schema", "query-schema")
    cached = query_response_cache.get(cache_key)
    if cached is not None:
        not_modified = check_not_modified(
            request,
            etag=cached.etag,
            cache_control=cached.cache_control,
        )
        if not_modified is not None:
            return not_modified
        return make_cached_json_response(
            cached,
            debug=debug,
            cache_status="HIT",
        )

    registry = get_element_query_registry()
    payload = {
        "pagination": {
            "default_limit": DEFAULT_QUERY_LIMIT,
            "max_limit": MAX_QUERY_LIMIT,
            "min_limit": MIN_QUERY_LIMIT,
            "default_offset": DEFAULT_QUERY_OFFSET,
        },
        "elements": {
            spec.element_type.value: {
                "allowed_filters": list(spec.allowed_filters),
                "sort_fields": list(spec.sort_fields),
            }
            for spec in registry.values()
        },
    }
    etag = build_weak_etag("schema", "query-schema", payload)
    entry = CachedHttpResponse(
        body=serialize_json_bytes(payload),
        etag=etag,
        cache_control=PUBLIC_SCHEMA_CACHE_CONTROL,
    )
    query_response_cache.put(cache_key, entry)

    not_modified = check_not_modified(
        request,
        etag=etag,
        cache_control=PUBLIC_SCHEMA_CACHE_CONTROL,
    )
    if not_modified is not None:
        return not_modified
    return make_cached_json_response(
        entry,
        debug=debug,
        cache_status="MISS",
    )


@router.get("/query")
def query_endpoint(
    request: Request,
    session: DbSessionDep,
    element_type: Annotated[
        str | None,
        Query(
            alias="type",
            description="Type of element to query (e.g. 'monsters', 'classes', 'equipage').",
        ),
    ] = None,
    query: Annotated[
        str | None,
        Query(
            description="Case-insensitive substring search across the element's text fields."
        ),
    ] = None,
    name: Annotated[
        str | None,
        Query(description="Case-insensitive substring match on element name."),
    ] = None,
    source_id: Annotated[
        list[str] | None,
        Query(
            description="Filter by one or more source Book UUIDs (repeatable or comma-separated)."
        ),
    ] = None,
    cr: Annotated[
        str | None,
        Query(description="Case-insensitive exact match on monster challenge rating."),
    ] = None,
    monster_type: Annotated[
        str | None,
        Query(description="Case-insensitive substring match on monster type."),
    ] = None,
    size: Annotated[
        str | None,
        Query(description="Case-insensitive exact match on monster size."),
    ] = None,
    alignment: Annotated[
        str | None,
        Query(description="Case-insensitive substring match on monster alignment."),
    ] = None,
    level: Annotated[
        str | None,
        Query(description="Case-insensitive exact match on monster level."),
    ] = None,
    class_tier: Annotated[
        str | None,
        Query(
            description="Case-insensitive exact match on class tier ('base' or 'advanced')."
        ),
    ] = None,
    hit_points: Annotated[
        str | None,
        Query(description="Case-insensitive substring match on class hit points."),
    ] = None,
    mana_points: Annotated[
        str | None,
        Query(description="Case-insensitive substring match on class mana points."),
    ] = None,
    category: Annotated[
        str | None,
        Query(description="Case-insensitive substring match on equipage category."),
    ] = None,
    availability: Annotated[
        str | None,
        Query(description="Case-insensitive exact match on equipage availability."),
    ] = None,
    cost: Annotated[
        str | None,
        Query(description="Case-insensitive exact match on equipage cost."),
    ] = None,
    bulk: Annotated[
        str | None,
        Query(description="Case-insensitive substring match on equipage bulk."),
    ] = None,
    school: Annotated[
        str | None,
        Query(description="Case-insensitive substring match on magick school."),
    ] = None,
    mp_cost: Annotated[
        str | None,
        Query(description="Exact integer match on spell MP cost."),
    ] = None,
    time: Annotated[
        str | None,
        Query(description="Case-insensitive substring match on spell casting time."),
    ] = None,
    target: Annotated[
        str | None,
        Query(description="Case-insensitive substring match on spell target."),
    ] = None,
    attribute: Annotated[
        str | None,
        Query(description="Case-insensitive exact match on skill attribute."),
    ] = None,
    trained_only: Annotated[
        str | None,
        Query(
            description="Filter skills by whether they are trained-only ('true' or 'false')."
        ),
    ] = None,
    armour_check_penalty: Annotated[
        str | None,
        Query(
            description="Filter skills by whether armour check penalty applies ('true' or 'false')."
        ),
    ] = None,
    check: Annotated[
        str | None,
        Query(description="Case-insensitive substring match on performance check."),
    ] = None,
    affinity: Annotated[
        str | None,
        Query(description="Case-insensitive exact match on Aeon elemental affinity."),
    ] = None,
    idol_availability: Annotated[
        str | None,
        Query(description="Case-insensitive exact match on Aeon idol availability."),
    ] = None,
    sort_by: Annotated[
        str | None,
        Query(description="Column to sort results by."),
    ] = "id",
    sort_order: Annotated[
        str | None,
        Query(description="Sort order ('asc' or 'desc')."),
    ] = "asc",
    limit: Annotated[
        str | None,
        Query(description="Maximum number of entries to return."),
    ] = None,
    offset: Annotated[
        str | None,
        Query(description="Number of entries to skip before returning results."),
    ] = None,
) -> Any:
    """Query compendium elements using the shared master query dispatcher."""

    raw_type = element_type or request.query_params.get("element_type")
    if raw_type is None or not raw_type.strip():
        raise HTTPException(
            status_code=400,
            detail="Missing required query parameter 'type'.",
        )

    try:
        resolved_type = resolve_element_type(raw_type)
        parsed_limit = _parse_int_param("limit", limit)
        parsed_offset = _parse_int_param("offset", offset)

        explicit_filters: dict[str, str | None] = {
            "query": query,
            "name": name,
            "cr": cr,
            "monster_type": monster_type,
            "size": size,
            "alignment": alignment,
            "level": level,
            "class_tier": class_tier,
            "hit_points": hit_points,
            "mana_points": mana_points,
            "category": category,
            "availability": availability,
            "cost": cost,
            "bulk": bulk,
            "school": school,
            "mp_cost": mp_cost,
            "time": time,
            "target": target,
            "attribute": attribute,
            "trained_only": trained_only,
            "armour_check_penalty": armour_check_penalty,
            "check": check,
            "affinity": affinity,
            "idol_availability": idol_availability,
        }

        filters: dict[str, Any] = {}
        parsed_source_ids = _parse_uuid_list_param("source_id", source_id)
        if parsed_source_ids is not None:
            filters["source_id"] = parsed_source_ids

        for key, raw_val in explicit_filters.items():
            coerced = _coerce_filter_value(key, raw_val)
            if coerced is not None:
                filters[key] = coerced

        for key, raw_val in request.query_params.items():
            if (
                key in _RESERVED_QUERY_PARAMS
                or key in explicit_filters
                or key == "source_id"
            ):
                continue
            coerced = _coerce_filter_value(key, raw_val)
            if coerced is not None:
                filters[key] = coerced

        resolved_limit, resolved_offset = resolve_pagination(
            parsed_limit, parsed_offset
        )
        resolved_sort_by = sort_by.strip() if sort_by and sort_by.strip() else "id"
        resolved_sort_order = (
            sort_order.strip().lower() if sort_order and sort_order.strip() else "asc"
        )
        # Validate filters, sort_by, and sort_order before touching ETag or cache
        # so malformed requests never pollute the frequency sketch or cache.
        validate_element_query_params(
            resolved_type,
            filters=filters,
            sort_by=resolved_sort_by,
            sort_order=resolved_sort_order,
        )

        debug = is_request_debug(request)
        fingerprint = get_catalog_fingerprint(session)
        engine_key = get_engine_cache_key(session)
        canonical_params = {
            "type": resolved_type.value,
            "filters": _canonicalize_query_filters(filters),
            "sort_by": resolved_sort_by,
            "sort_order": resolved_sort_order,
            "limit": resolved_limit,
            "offset": resolved_offset,
        }
        etag = build_weak_etag(fingerprint, "query", canonical_params)
        not_modified = check_not_modified(request, etag=etag)
        if not_modified is not None:
            return not_modified

        cache_key = build_query_cache_key(
            engine_key, fingerprint, "query", canonical_params
        )
        cached = query_response_cache.get(cache_key)
        if cached is not None:
            return make_cached_json_response(
                cached,
                debug=debug,
                cache_status="HIT",
            )

        results = query_elements(
            resolved_type,
            filters=filters,
            sort_by=resolved_sort_by,
            sort_order=resolved_sort_order,
            limit=resolved_limit,
            offset=resolved_offset,
            session=session,
            include_metadata=True,
        )

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return store_and_build_json_response(
        cache_key,
        {
            "type": resolved_type.value,
            "count": len(results),
            "results": results,
        },
        etag=etag,
        debug=debug,
    )


@router.get("/compendium/high-arcana/compatibility")
def high_arcana_compatibility_endpoint(
    request: Request,
    session: DbSessionDep,
    spell_id: Annotated[
        int | None,
        Query(ge=1, description="Spell ID to check compatible High Arcana for."),
    ] = None,
    high_arcana_id: Annotated[
        int | None,
        Query(ge=1, description="High Arcana ID to check compatible spells for."),
    ] = None,
    source_id: Annotated[
        str | None,
        Query(description="Optional Book UUID scope."),
    ] = None,
) -> Any:
    """Calculate compatibility between High Arcana and Magick spells."""

    try:
        if spell_id is None and high_arcana_id is None:
            raise ValueError(
                "Provide at least one of 'spell_id' or 'high_arcana_id'."
            )
        parsed_source = _parse_uuid_param("source_id", source_id)
        debug = is_request_debug(request)
        fingerprint = get_catalog_fingerprint(session)
        engine_key = get_engine_cache_key(session)
        canonical_params = {
            "spell_id": spell_id,
            "high_arcana_id": high_arcana_id,
            "source_id": parsed_source,
        }
        etag = build_weak_etag(
            fingerprint,
            "high-arcana-compat",
            canonical_params,
        )
        not_modified = check_not_modified(request, etag=etag)
        if not_modified is not None:
            return not_modified

        cache_key = build_query_cache_key(
            engine_key,
            fingerprint,
            "high-arcana-compat",
            canonical_params,
        )
        cached = query_response_cache.get(cache_key)
        if cached is not None:
            return make_cached_json_response(
                cached,
                debug=debug,
                cache_status="HIT",
            )

        payload = get_high_arcana_compatibility_payload(
            session,
            spell_id=spell_id,
            high_arcana_id=high_arcana_id,
            source_id=parsed_source,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return store_and_build_json_response(
        cache_key,
        payload,
        etag=etag,
        debug=debug,
    )


@router.get("/compendium/{element_type}/{identifier}")
def compendium_item_endpoint(
    request: Request,
    session: DbSessionDep,
    element_type: Annotated[
        str,
        Path(description="Compendium category (e.g. 'monsters', 'equipage', 'magick')."),
    ],
    identifier: Annotated[
        str,
        Path(description="Entry numeric ID, '{id}-{slug}', or name/slug."),
    ],
    source_id: Annotated[
        str | None,
        Query(description="Optional Book UUID to disambiguate duplicate names."),
    ] = None,
) -> Any:
    """Retrieve a single Compendium entry with adjacent, related, and High Arcana context."""

    try:
        resolved_type = resolve_element_type(element_type)
        parsed_source = _parse_uuid_param("source_id", source_id)
        debug = is_request_debug(request)
        fingerprint = get_catalog_fingerprint(session)
        engine_key = get_engine_cache_key(session)
        canonical_params = {
            "type": resolved_type.value,
            "identifier": identifier.strip(),
            "source_id": parsed_source,
        }
        etag = build_weak_etag(
            fingerprint,
            "compendium-item",
            canonical_params,
        )
        not_modified = check_not_modified(request, etag=etag)
        if not_modified is not None:
            return not_modified

        cache_key = build_query_cache_key(
            engine_key,
            fingerprint,
            "compendium-item",
            canonical_params,
        )
        cached = query_response_cache.get(cache_key)
        if cached is not None:
            return make_cached_json_response(
                cached,
                debug=debug,
                cache_status="HIT",
            )

        detail = get_compendium_item_detail(
            session,
            resolved_type.value,
            identifier,
            source_id=parsed_source,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if detail is None:
        raise HTTPException(status_code=404, detail="Compendium entry not found.")

    return store_and_build_json_response(
        cache_key,
        detail,
        etag=etag,
        debug=debug,
    )


__all__ = [
    "compendium_item_endpoint",
    "compendium_router",
    "get_query_schema",
    "high_arcana_compatibility_endpoint",
    "query_endpoint",
    "router",
]
