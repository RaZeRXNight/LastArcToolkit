"""Shared database query helpers for filtering, sorting, pagination, and entity resolution."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, TypeVar
from uuid import UUID

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from lastarctoolkit.database.models import (
    Ability,
    BaseClass,
    Behavior,
    Book,
    Magick,
    Performance,
    Skill,
    Technick,
)

TModel = TypeVar("TModel")


def _get_or_create_book(session: Session, source: Book | UUID | str) -> Book:
    """Resolve *source* into a persisted :class:`Book` instance."""

    if isinstance(source, Book):
        if source not in session:
            session.add(source)
        session.flush()
        return source

    if isinstance(source, UUID):
        book = session.get(Book, source)
        if book is None:
            book = Book(uuid=source, name=str(source))
            session.add(book)
            session.flush()
        return book

    book = session.scalar(select(Book).where(Book.name == source))
    if book is None:
        book = Book(name=source)
        session.add(book)
        session.flush()
    return book


def _get_or_create_ability(
    session: Session,
    book: Book,
    name: str,
    description: str,
    cache: dict[str, Ability] | None = None,
) -> Ability:
    key = name.casefold()
    if cache is not None and key in cache:
        return cache[key]

    ability = session.scalar(
        select(Ability).where(
            Ability.source_id == book.uuid,
            Ability.name == name,
        )
    )
    if ability is None:
        ability = Ability(source=book, name=name, description=description)
        session.add(ability)
        session.flush()
    elif description and not ability.description:
        ability.description = description

    if cache is not None:
        cache[key] = ability
    return ability


def _get_or_create_behavior(
    session: Session,
    book: Book,
    name: str,
    description: str = "",
    cache: dict[str, Behavior] | None = None,
) -> Behavior:
    key = name.casefold()
    if cache is not None and key in cache:
        return cache[key]

    behavior = session.scalar(
        select(Behavior).where(
            Behavior.source_id == book.uuid,
            Behavior.name == name,
        )
    )
    if behavior is None:
        behavior = Behavior(source=book, name=name, description=description)
        session.add(behavior)
        session.flush()

    if cache is not None:
        cache[key] = behavior
    return behavior


def _get_or_create_technick(
    session: Session,
    book: Book,
    name: str,
    cache: dict[str, Technick] | None = None,
) -> Technick:
    key = name.casefold()
    if cache is not None and key in cache:
        return cache[key]

    technick = session.scalar(
        select(Technick).where(
            Technick.source_id == book.uuid,
            func.lower(Technick.name) == key,
        )
    )
    if technick is None:
        technick = Technick(source=book, name=name)
        session.add(technick)
        session.flush()

    if cache is not None:
        cache[key] = technick
    return technick


def _get_or_create_skill(
    session: Session,
    book: Book,
    name: str,
    cache: dict[str, Skill] | None = None,
) -> Skill:
    key = name.casefold()
    if cache is not None and key in cache:
        return cache[key]

    skill = session.scalar(
        select(Skill).where(
            Skill.source_id == book.uuid,
            func.lower(Skill.name) == key,
        )
    )
    if skill is None:
        skill = Skill(source=book, name=name)
        session.add(skill)
        session.flush()

    if cache is not None:
        cache[key] = skill
    return skill


def _get_or_create_magick(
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


def _get_or_create_performance(
    session: Session,
    book: Book,
    name: str,
    cache: dict[str, Performance] | None = None,
) -> Performance:
    key = name.casefold()
    if cache is not None and key in cache:
        return cache[key]

    performance = session.scalar(
        select(Performance).where(
            Performance.source_id == book.uuid,
            func.lower(Performance.name) == key,
        )
    )
    if performance is None:
        performance = Performance(source=book, name=name)
        session.add(performance)
        session.flush()

    if cache is not None:
        cache[key] = performance
    return performance


def _get_or_create_base_class(
    session: Session,
    book: Book,
    name: str,
    cache: dict[str, BaseClass] | None = None,
) -> BaseClass:
    key = name.casefold()
    if cache is not None and key in cache:
        return cache[key]

    base_class = session.scalar(
        select(BaseClass).where(
            BaseClass.source_id == book.uuid,
            func.lower(BaseClass.name) == key,
        )
    )
    if base_class is None:
        base_class = BaseClass(source=book, name=name)
        session.add(base_class)
        session.flush()

    if cache is not None:
        cache[key] = base_class
    return base_class


def apply_query_options(
    stmt: Select[tuple[TModel]],
    model: Any,
    *,
    source_id: UUID | None = None,
    query: str | None = None,
    search_columns: Sequence[Any] = (),
    ilike_filters: Sequence[tuple[Any, str | None]] = (),
    exact_filters: Sequence[tuple[Any, str | None]] = (),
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


__all__ = [
    "_get_or_create_ability",
    "_get_or_create_base_class",
    "_get_or_create_behavior",
    "_get_or_create_book",
    "_get_or_create_magick",
    "_get_or_create_performance",
    "_get_or_create_skill",
    "_get_or_create_technick",
    "apply_query_options",
]
