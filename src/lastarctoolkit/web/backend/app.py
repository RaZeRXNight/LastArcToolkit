"""FastAPI application serving the Last Arc Toolkit query API and Svelte SPA."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from lastarctoolkit.database import init_db
from lastarctoolkit.shared.database_query import (
    get_element_query_registry,
    query_elements,
    resolve_element_type,
)

DEFAULT_FRONTEND_DIST_DIR = (
    Path(__file__).resolve().parent.parent / "frontend" / "dist"
)

_RESERVED_QUERY_PARAMS = frozenset(
    {"type", "element_type", "sort_by", "sort_order", "limit", "offset"}
)
_INT_FILTER_KEYS = frozenset({"mp_cost"})
_BOOL_FILTER_KEYS = frozenset({"trained_only", "armour_check_penalty"})
_UUID_FILTER_KEYS = frozenset({"source_id"})


def _parse_int_param(name: str, value: str | None) -> int | None:
    if value is None or not value.strip():
        return None
    try:
        return int(value.strip())
    except ValueError as exc:
        raise ValueError(
            f"Invalid integer for '{name}': '{value}'."
        ) from exc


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
        raise ValueError(
            f"Invalid UUID for '{name}': '{value}'."
        ) from exc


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


def create_app(frontend_dist_dir: Path | None = None) -> FastAPI:
    """Create and configure the Last Arc Toolkit FastAPI application."""

    dist_dir = (
        Path(frontend_dist_dir)
        if frontend_dist_dir is not None
        else DEFAULT_FRONTEND_DIST_DIR
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        init_db()
        yield

    fastapi_app = FastAPI(
        title="Last Arc Toolkit API",
        version="0.1.0",
        description="Compendium query API and web server for Last Arc Toolkit.",
        lifespan=lifespan,
    )

    fastapi_app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        allow_credentials=True,
        allow_methods=["GET", "OPTIONS"],
        allow_headers=["*"],
    )

    @fastapi_app.get("/api/query/schema")
    def get_query_schema() -> dict[str, Any]:
        """Return available element types and their supported filters and sort fields."""

        registry = get_element_query_registry()
        return {
            "elements": {
                spec.element_type.value: {
                    "allowed_filters": list(spec.allowed_filters),
                    "sort_fields": list(spec.sort_fields),
                }
                for spec in registry.values()
            }
        }

    @fastapi_app.get("/api/query")
    def query_endpoint(
        request: Request,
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
            str | None,
            Query(description="Filter by source Book UUID."),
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
            Query(description="Filter skills by whether they are trained-only ('true' or 'false')."),
        ] = None,
        armour_check_penalty: Annotated[
            str | None,
            Query(description="Filter skills by whether armour check penalty applies ('true' or 'false')."),
        ] = None,
        check: Annotated[
            str | None,
            Query(description="Case-insensitive substring match on performance check."),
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
    ) -> dict[str, Any]:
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
                "source_id": source_id,
                "cr": cr,
                "monster_type": monster_type,
                "size": size,
                "alignment": alignment,
                "level": level,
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
            }

            filters: dict[str, Any] = {}
            for key, raw_val in explicit_filters.items():
                coerced = _coerce_filter_value(key, raw_val)
                if coerced is not None:
                    filters[key] = coerced

            for key, raw_val in request.query_params.items():
                if key in _RESERVED_QUERY_PARAMS or key in explicit_filters:
                    continue
                coerced = _coerce_filter_value(key, raw_val)
                if coerced is not None:
                    filters[key] = coerced

            resolved_sort_by = (
                sort_by.strip() if sort_by and sort_by.strip() else "id"
            )
            resolved_sort_order = (
                sort_order.strip().lower()
                if sort_order and sort_order.strip()
                else "asc"
            )

            results = query_elements(
                resolved_type,
                filters=filters,
                sort_by=resolved_sort_by,
                sort_order=resolved_sort_order,
                limit=parsed_limit,
                offset=parsed_offset,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        return {
            "type": resolved_type.value,
            "count": len(results),
            "results": results,
        }

    assets_dir = dist_dir / "assets"
    if assets_dir.is_dir():
        fastapi_app.mount(
            "/assets",
            StaticFiles(directory=str(assets_dir)),
            name="assets",
        )

    @fastapi_app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str) -> Any:
        """Serve static files or fallback to the Svelte SPA index.html."""

        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not Found")

        if dist_dir.is_dir():
            if full_path:
                candidate = (dist_dir / full_path).resolve()
                if (
                    candidate.is_file()
                    and candidate.is_relative_to(dist_dir.resolve())
                ):
                    return FileResponse(candidate)

            index_file = dist_dir / "index.html"
            if index_file.is_file():
                return FileResponse(index_file)

        return JSONResponse(
            status_code=200,
            content={
                "status": "ok",
                "message": (
                    "Last Arc Toolkit API is running. "
                    "Build the Svelte frontend in src/lastarctoolkit/web/frontend to serve the UI."
                ),
            },
        )

    return fastapi_app


app = create_app()

__all__ = ["DEFAULT_FRONTEND_DIST_DIR", "app", "create_app"]
