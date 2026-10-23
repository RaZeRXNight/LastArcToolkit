"""Create and read queries for Technick entities."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lastarctoolkit.database.models import Book, Technick
from lastarctoolkit.database.query.monster import _get_or_create_book


def create_technick(
    session: Session,
    source: Book | UUID | str,
    data: dict[str, Any],
) -> Technick:
    """Create or update a :class:`Technick` record from a parsed technick dict."""

    book = _get_or_create_book(session, source)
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

    book = _get_or_create_book(session, source)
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

    stmt = select(Technick).where(Technick.name == name)
    if source_id is not None:
        stmt = stmt.where(Technick.source_id == source_id)
    return session.scalar(stmt)


def get_technicks(
    session: Session,
    source_id: UUID | None = None,
) -> list[Technick]:
    """Return all :class:`Technick` records (optionally filtered by *source_id*)."""

    stmt = select(Technick).order_by(Technick.id)
    if source_id is not None:
        stmt = stmt.where(Technick.source_id == source_id)
    return list(session.scalars(stmt).all())


__all__ = [
    "create_technick",
    "create_technicks",
    "get_technick_by_id",
    "get_technick_by_name",
    "get_technicks",
]
