"""Future SQLAlchemy schema for parsed technick entries.

The technick persistence model is intentionally a stub while the extraction
format is being established in
:mod:`lastarctoolkit.dataExtractors.parsers.technickParser`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Column, ForeignKey, String, Table, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base
from .books import Book

if TYPE_CHECKING:
    from .monsters import Monster

monster_technicks = Table(
    "monster_technicks",
    Base.metadata,
    Column(
        "monster_id", ForeignKey("monsters.id", ondelete="CASCADE"), primary_key=True
    ),
    Column(
        "technick_id", ForeignKey("technicks.id", ondelete="CASCADE"), primary_key=True
    ),
)


class Technick(Base):
    """A reusable technick available to monsters and player characters."""

    __tablename__ = "technicks"
    __table_args__ = (UniqueConstraint("source_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[UUID] = mapped_column(
        ForeignKey("books.uuid", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(255))

    source: Mapped[Book] = relationship(back_populates="technicks")
    monsters: Mapped[list[Monster]] = relationship(
        secondary=monster_technicks, back_populates="technicks"
    )
