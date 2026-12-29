"""Create and read queries for Performance entities."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from lastarctoolkit.database.models.book_models import (
    Book,
    Performance,
    PerformanceDCEffect,
)
from lastarctoolkit.database.query.book import get_or_create_book
from lastarctoolkit.shared.database_query import apply_query_options


def create_performance(
    session: Session,
    source: Book | UUID | str,
    data: dict[str, Any],
) -> Performance:
    """Create or update a :class:`Performance` record from a parsed performance dict."""

    book = get_or_create_book(session, source)
    name = str(data.get("name", "")).strip()
    if not name:
        raise ValueError("Performance data must include a non-empty 'name'.")

    performance = session.scalar(
        select(Performance).where(
            Performance.source_id == book.uuid,
            func.lower(Performance.name) == name.casefold(),
        )
    )
    if performance is None:
        performance = Performance(source=book, name=name)
        session.add(performance)
    else:
        performance.name = name

    performance.description = str(data.get("description") or "").strip()
    performance.check = str(data.get("check") or "").strip()
    performance.special = str(data.get("special") or "").strip()

    performance.dc_effects.clear()
    session.flush()

    for sort_order, entry in enumerate(data.get("dc_effects") or []):
        if not isinstance(entry, dict) or "dc" not in entry:
            continue
        performance.dc_effects.append(
            PerformanceDCEffect(
                dc=int(entry["dc"]),
                description=str(entry.get("description") or "").strip(),
                sort_order=int(entry.get("sort_order", sort_order)),
            )
        )

    session.flush()
    return performance


def create_performances(
    session: Session,
    source: Book | UUID | str,
    performances_data: Iterable[dict[str, Any]],
) -> list[Performance]:
    """Persist an iterable of parsed performance dicts for *source*."""

    book = get_or_create_book(session, source)
    created: list[Performance] = []
    for item in performances_data:
        if not isinstance(item, dict) or not str(item.get("name", "")).strip():
            continue
        created.append(create_performance(session, book, item))
    return created


def get_performance_by_id(
    session: Session, performance_id: int
) -> Performance | None:
    """Return the :class:`Performance` with primary key *performance_id*, or ``None``."""

    return session.get(Performance, performance_id)


def get_performance_by_name(
    session: Session,
    name: str,
    source_id: UUID | None = None,
) -> Performance | None:
    """Return the :class:`Performance` matching *name* (optionally scoped to *source_id*)."""

    stmt = select(Performance).where(
        func.lower(Performance.name) == name.casefold()
    )
    if source_id is not None:
        stmt = stmt.where(Performance.source_id == source_id)
    return session.scalar(stmt.order_by(Performance.id.asc()))


_PERFORMANCE_SORT_COLUMNS: dict[str, Any] = {
    "id": Performance.id,
    "name": Performance.name,
    "check": Performance.check,
}


def get_performances(
    session: Session,
    source_id: UUID | Sequence[UUID] | None = None,
    *,
    query: str | None = None,
    name: str | None = None,
    check: str | None = None,
    sort_by: str = "id",
    sort_order: str = "asc",
    limit: int | None = None,
    offset: int | None = None,
    include_stubs: bool = False,
) -> list[Performance]:
    """Return :class:`Performance` records matching the supplied filters."""

    base_stmt = select(Performance).options(selectinload(Performance.dc_effects))
    if not include_stubs:
        base_stmt = base_stmt.where(
            or_(
                func.trim(func.coalesce(Performance.description, "")) != "",
                func.trim(func.coalesce(Performance.check, "")) != "",
                func.trim(func.coalesce(Performance.special, "")) != "",
                Performance.dc_effects.any(),
            )
        )

    stmt = apply_query_options(
        base_stmt,
        Performance,
        source_id=source_id,
        query=query,
        search_columns=(
            Performance.name,
            Performance.description,
            Performance.special,
        ),
        ilike_filters=(
            (Performance.name, name),
            (Performance.check, check),
        ),
        sort_columns=_PERFORMANCE_SORT_COLUMNS,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )
    return list(session.scalars(stmt).all())


def performance_to_dict(performance: Performance) -> dict[str, Any]:
    """Serialize a :class:`Performance` model into the parser dictionary schema."""

    return {
        "name": performance.name,
        "description": performance.description or "",
        "check": performance.check or "",
        "dc_effects": [
            {"dc": effect.dc, "description": effect.description or ""}
            for effect in performance.dc_effects
        ],
        "special": performance.special or "",
    }


__all__ = [
    "create_performance",
    "create_performances",
    "get_performance_by_id",
    "get_performance_by_name",
    "get_performances",
    "performance_to_dict",
]
