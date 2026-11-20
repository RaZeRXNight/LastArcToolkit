"""Create and read queries for Book entities."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from lastarctoolkit.database.models.book_models import Book


def get_book_by_id(session: Session, book_uuid: UUID) -> Book | None:
    """Return the :class:`Book` with primary key *book_uuid*, or ``None``."""

    return session.get(Book, book_uuid)


def get_book_by_name(session: Session, name: str) -> Book | None:
    """Return the :class:`Book` matching *name*, or ``None``."""

    return session.scalar(select(Book).where(Book.name == name))


def create_book(
    session: Session,
    name: str,
    *,
    book_uuid: UUID | None = None,
) -> Book:
    """Create or retrieve a :class:`Book` record."""

    if book_uuid is not None:
        book = get_book_by_id(session, book_uuid)
        if book is None:
            book = Book(uuid=book_uuid, name=name)
            session.add(book)
            session.flush()
        return book

    book = get_book_by_name(session, name)
    if book is None:
        book = Book(name=name)
        session.add(book)
        session.flush()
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


__all__ = [
    "create_book",
    "get_book_by_id",
    "get_book_by_name",
    "get_or_create_book",
]
