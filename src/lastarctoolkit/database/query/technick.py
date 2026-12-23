"""Create and read queries for Technick entities."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from lastarctoolkit.database.models.book_models import Book, Technick
from lastarctoolkit.database.query.book import get_or_create_book
from lastarctoolkit.shared.database_query import apply_query_options


def create_technick(
    session: Session,
    source: Book | UUID | str,
    data: dict[str, Any],
) -> Technick:
    """Create or update a :class:`Technick` record from a parsed technick dict."""

    book = get_or_create_book(session, source)
    name = str(data.get("name", "")).strip()
    if not name:
        raise ValueError("Technick data must include a non-empty 'name'.")

    technick = session.scalar(
        select(Technick).where(
            Technick.source_id == book.uuid,
            func.lower(Technick.name) == name.casefold(),
        )
    )
    if technick is None:
        technick = Technick(source=book, name=name)
        session.add(technick)
    else:
        technick.name = name

    technick.description = str(data.get("description") or "").strip()
    prerequisites = data.get("prerequisites")
    technick.prerequisites = (
        [str(item).strip() for item in prerequisites if str(item).strip()]
        if isinstance(prerequisites, list)
        else []
    )
    technick.special = str(data.get("special") or "").strip()

    session.flush()
    return technick


def create_technicks(
    session: Session,
    source: Book | UUID | str,
    technicks_data: Iterable[dict[str, Any]],
) -> list[Technick]:
    """Persist an iterable of parsed technick dicts for *source*."""

    book = get_or_create_book(session, source)
    created: list[Technick] = []
    for item in technicks_data:
        if not isinstance(item, dict) or not str(item.get("name", "")).strip():
            continue
        created.append(create_technick(session, book, item))
    return created


def get_technick_by_id(session: Session, technick_id: int) -> Technick | None:
    """Return the :class:`Technick` with primary key *technick_id*, or ``None``."""

    return session.get(Technick, technick_id)


def get_technick_by_name(
    session: Session,
    name: str,
    source_id: UUID | None = None,
) -> Technick | None:
    """Return the :class:`Technick` matching *name* (optionally scoped to *source_id*)."""

    stmt = select(Technick).where(func.lower(Technick.name) == name.casefold())
    if source_id is not None:
        stmt = stmt.where(Technick.source_id == source_id)
    return session.scalar(stmt.order_by(Technick.id.asc()))


_TECHNICK_SORT_COLUMNS: dict[str, Any] = {
    "id": Technick.id,
    "name": Technick.name,
}


def get_technicks(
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
) -> list[Technick]:
    """Return :class:`Technick` records matching the supplied filters."""

    base_stmt = select(Technick)
    if not include_stubs:
        base_stmt = base_stmt.where(
            or_(
                func.trim(func.coalesce(Technick.description, "")) != "",
                func.trim(func.coalesce(Technick.special, "")) != "",
            )
        )

    stmt = apply_query_options(
        base_stmt,
        Technick,
        source_id=source_id,
        query=query,
        search_columns=(
            Technick.name,
            Technick.description,
            Technick.special,
        ),
        ilike_filters=((Technick.name, name),),
        sort_columns=_TECHNICK_SORT_COLUMNS,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )
    return list(session.scalars(stmt).all())


def technick_to_dict(technick: Technick) -> dict[str, Any]:
    """Serialize a :class:`Technick` model into the parser dictionary schema."""

    return {
        "name": technick.name,
        "description": technick.description or "",
        "prerequisites": list(technick.prerequisites or []),
        "special": technick.special or "",
    }


__all__ = [
    "create_technick",
    "create_technicks",
    "get_technick_by_id",
    "get_technick_by_name",
    "get_technicks",
    "technick_to_dict",
]
