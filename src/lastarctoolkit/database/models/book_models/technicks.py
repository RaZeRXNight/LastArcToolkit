"""SQLAlchemy models for parsed technick entries."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    Column,
    ForeignKey,
    Index,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base, JSONBVariant
from .books import Book
from .races import racial_technicks

if TYPE_CHECKING:
    from .classes import BaseClass, ClassTechnick
    from .monsters import Monster
    from .races import Race

monster_technicks = Table(
    "monster_technicks",
    Base.metadata,
    Column(
        "monster_id", ForeignKey("monsters.id", ondelete="CASCADE"), primary_key=True
    ),
    Column(
        "technick_id",
        ForeignKey("technicks.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    ),
)


class Technick(Base):
    """A reusable technick available to races, classes, and monsters."""

    __tablename__ = "technicks"
    __table_args__ = (UniqueConstraint("source_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[UUID] = mapped_column(
        ForeignKey("books.uuid", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text, default="")
    prerequisites: Mapped[list[str] | None] = mapped_column(
        JSONBVariant, default=list
    )
    special: Mapped[str | None] = mapped_column(Text, default="")

    source: Mapped[Book] = relationship(back_populates="technicks")
    races: Mapped[list[Race]] = relationship(
        secondary=racial_technicks, back_populates="technicks"
    )
    class_technicks: Mapped[list[ClassTechnick]] = relationship(
        back_populates="technick", cascade="all, delete-orphan"
    )
    base_classes: Mapped[list[BaseClass]] = relationship(
        secondary="class_technicks", viewonly=True
    )
    monsters: Mapped[list[Monster]] = relationship(
        secondary=monster_technicks, back_populates="technicks"
    )


Index(
    "ix_technicks_source_lower_name",
    Technick.source_id,
    func.lower(Technick.name),
)
Index("ix_technicks_lower_name", func.lower(Technick.name))
