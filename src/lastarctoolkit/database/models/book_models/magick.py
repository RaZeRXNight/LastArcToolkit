"""SQLAlchemy models for parsed magick schools, spells, DC effects, and High Arcana."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    Column,
    ForeignKey,
    Index,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base
from .books import Book

if TYPE_CHECKING:
    from .equipage import Equipage, MagickEquipage
    from .monsters import Monster


monster_magicks = Table(
    "monster_magicks",
    Base.metadata,
    Column(
        "monster_id", ForeignKey("monsters.id", ondelete="CASCADE"), primary_key=True
    ),
    Column(
        "magick_id",
        ForeignKey("magicks.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    ),
    Column("sort_order", Integer, nullable=True),
)


class MagickSchool(Base):
    """A school of magick defined in ``Chapter 8: Magick``."""

    __tablename__ = "magick_schools"
    __table_args__ = (UniqueConstraint("source_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[UUID] = mapped_column(
        ForeignKey("books.uuid", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, default="")

    source: Mapped[Book] = relationship(back_populates="magick_schools")
    magicks: Mapped[list[Magick]] = relationship(back_populates="school")


class Magick(Base):
    """A spell entry extracted from ``Chapter 8: Magick``."""

    __tablename__ = "magicks"
    __table_args__ = (UniqueConstraint("source_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[UUID] = mapped_column(
        ForeignKey("books.uuid", ondelete="CASCADE")
    )
    school_id: Mapped[int | None] = mapped_column(
        ForeignKey("magick_schools.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255))
    mp_cost: Mapped[int] = mapped_column(Integer, default=0)
    description: Mapped[str | None] = mapped_column(Text, default="")
    time: Mapped[str | None] = mapped_column(Text, default="")
    target: Mapped[str | None] = mapped_column(Text, default="")
    check: Mapped[str | None] = mapped_column(Text, default="")
    special: Mapped[str | None] = mapped_column(Text, default="")

    source: Mapped[Book] = relationship(back_populates="magicks")
    school: Mapped[MagickSchool | None] = relationship(back_populates="magicks")
    dc_effects: Mapped[list[MagickDCEffect]] = relationship(
        back_populates="magick",
        cascade="all, delete-orphan",
        order_by="MagickDCEffect.sort_order",
    )
    monsters: Mapped[list[Monster]] = relationship(
        secondary=monster_magicks, back_populates="magicks"
    )
    equipage_links: Mapped[list[MagickEquipage]] = relationship(
        back_populates="magick", cascade="all, delete-orphan"
    )
    equipage: Mapped[list[Equipage]] = relationship(
        secondary="magick_equipage", viewonly=True
    )


class MagickDCEffect(Base):
    """A DC threshold outcome for a :class:`Magick` spell check."""

    __tablename__ = "magick_dc_effects"
    __table_args__ = (UniqueConstraint("magick_id", "sort_order"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    magick_id: Mapped[int] = mapped_column(
        ForeignKey("magicks.id", ondelete="CASCADE")
    )
    dc: Mapped[int] = mapped_column(Integer)
    description: Mapped[str] = mapped_column(Text, default="")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    magick: Mapped[Magick] = relationship(back_populates="dc_effects")


class HighArcana(Base):
    """A High Arcana entry extracted from ``Chapter 8: Magick``."""

    __tablename__ = "high_arcana"
    __table_args__ = (UniqueConstraint("source_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[UUID] = mapped_column(
        ForeignKey("books.uuid", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, default="")

    source: Mapped[Book] = relationship(back_populates="high_arcana")


Index(
    "ix_magick_schools_source_lower_name",
    MagickSchool.source_id,
    func.lower(MagickSchool.name),
)
Index(
    "ix_magicks_source_lower_name",
    Magick.source_id,
    func.lower(Magick.name),
)
Index("ix_magicks_lower_name", func.lower(Magick.name))
Index(
    "ix_high_arcana_source_lower_name",
    HighArcana.source_id,
    func.lower(HighArcana.name),
)
