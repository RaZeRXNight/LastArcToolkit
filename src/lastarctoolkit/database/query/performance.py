"""Create and read queries for Performance entities."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lastarctoolkit.database.models import (
    Book,
    Performance,
    PerformanceDCEffect,
)
from lastarctoolkit.database.query.monster import _get_or_create_book


def create_performance(
    session: Session,
    source: Book | UUID | str,
    data: dict[str, Any],
) -> Performance:
    """Create or update a :class:`Performance` record from a parsed performance dict."""

    book = _get_or_create_book(session, source)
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

    book = _get_or_create_book(session, source)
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

    stmt = select(Performance).where(Performance.name == name)
    if source_id is not None:
        stmt = stmt.where(Performance.source_id == source_id)
    return session.scalar(stmt)


def get_performances(
    session: Session,
    source_id: UUID | None = None,
) -> list[Performance]:
    """Return all :class:`Performance` records (optionally filtered by *source_id*)."""

    stmt = select(Performance).order_by(Performance.id)
    if source_id is not None:
        stmt = stmt.where(Performance.source_id == source_id)
    return list(session.scalars(stmt).all())


__all__ = [
    "create_performance",
    "create_performances",
    "get_performance_by_id",
    "get_performance_by_name",
    "get_performances",
]
