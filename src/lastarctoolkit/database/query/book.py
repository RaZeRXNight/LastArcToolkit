"""Create and read queries for Book entities."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from lastarctoolkit.database.models.book_models import Book
from lastarctoolkit.shared.database_query import resolve_uuid as _resolve_uuid


def get_book_by_id(session: Session, book_uuid: UUID | str) -> Book | None:
    """Return the :class:`Book` with primary key *book_uuid*, or ``None``."""

    try:
        resolved_uuid = _resolve_uuid(book_uuid)
    except ValueError:
        return None
    return session.get(Book, resolved_uuid)


def get_book_by_name(session: Session, name: str) -> Book | None:
    """Return the :class:`Book` matching *name*, or ``None``."""

    return session.scalar(select(Book).where(Book.name == name))


def get_books(session: Session) -> list[Book]:
    """Return all :class:`Book` records ordered by name."""

    return list(
        session.scalars(
            select(Book).order_by(Book.name.asc(), Book.created_at.asc())
        ).all()
    )


def create_book(
    session: Session,
    name: str,
    *,
    book_uuid: UUID | None = None,
) -> Book:
    """Create or retrieve a :class:`Book` record (race-safe on unique ``name``)."""

    if book_uuid is not None:
        book = get_book_by_id(session, book_uuid)
        if book is None:
            try:
                with session.begin_nested():
                    book = Book(uuid=book_uuid, name=name)
                    session.add(book)
                    session.flush()
            except IntegrityError:
                book = get_book_by_id(session, book_uuid) or get_book_by_name(
                    session, name
                )
                if book is None:
                    raise
        return book

    book = get_book_by_name(session, name)
    if book is None:
        try:
            with session.begin_nested():
                book = Book(name=name)
                session.add(book)
                session.flush()
        except IntegrityError:
            book = get_book_by_name(session, name)
            if book is None:
                raise
    return book


def get_or_create_book(session: Session, source: Book | UUID | str) -> Book:
    """Resolve *source* into a persisted :class:`Book` instance."""

    if isinstance(source, Book):
        if source not in session:
            session.add(source)
        session.flush()
        return source

    if isinstance(source, UUID):
        return create_book(session, str(source), book_uuid=source)

    return create_book(session, source)


def book_to_dict(book: Book) -> dict[str, Any]:
    """Serialize a :class:`Book` model to a dictionary."""

    return {
        "uuid": str(book.uuid),
        "name": book.name,
        "created_at": book.created_at.isoformat() if book.created_at else None,
        "last_updated": (
            book.last_updated.isoformat() if book.last_updated else None
        ),
    }


__all__ = [
    "book_to_dict",
    "create_book",
    "get_book_by_id",
    "get_book_by_name",
    "get_books",
    "get_or_create_book",
]
