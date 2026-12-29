"""SQLAlchemy models for parsed bardic performance entries."""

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
    from .monsters import Monster


monster_performances = Table(
    "monster_performances",
    Base.metadata,
    Column(
        "monster_id", ForeignKey("monsters.id", ondelete="CASCADE"), primary_key=True
    ),
    Column(
        "performance_id",
        ForeignKey("performances.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    ),
)


class Performance(Base):
    """A bardic performance entry extracted from ``Chapter 9: Performances``."""

    __tablename__ = "performances"
    __table_args__ = (UniqueConstraint("source_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[UUID] = mapped_column(
        ForeignKey("books.uuid", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text, default="")
    check: Mapped[str | None] = mapped_column(Text, default="")
    special: Mapped[str | None] = mapped_column(Text, default="")

    source: Mapped[Book] = relationship(back_populates="performances")
    dc_effects: Mapped[list[PerformanceDCEffect]] = relationship(
        back_populates="performance",
        cascade="all, delete-orphan",
        order_by="PerformanceDCEffect.sort_order",
    )
    monsters: Mapped[list[Monster]] = relationship(
        secondary=monster_performances, back_populates="performances"
    )


class PerformanceDCEffect(Base):
    """A DC threshold outcome for a :class:`Performance` check."""

    __tablename__ = "performance_dc_effects"
    __table_args__ = (UniqueConstraint("performance_id", "sort_order"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    performance_id: Mapped[int] = mapped_column(
        ForeignKey("performances.id", ondelete="CASCADE")
    )
    dc: Mapped[int] = mapped_column(Integer)
    description: Mapped[str] = mapped_column(Text, default="")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    performance: Mapped[Performance] = relationship(back_populates="dc_effects")


Index(
    "ix_performances_source_lower_name",
    Performance.source_id,
    func.lower(Performance.name),
)
Index("ix_performances_lower_name", func.lower(Performance.name))
