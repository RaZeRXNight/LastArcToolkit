"""SQLAlchemy models for parsed Aeons (Primals) and Special Summons."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base, JSONBVariant
from .books import Book


class Aeon(Base):
    """A summonable Aeon (Primal) or Special Summon extracted from ``Chapter 13/6: Aeons``."""

    __tablename__ = "aeons"
    __table_args__ = (
        UniqueConstraint("source_id", "name"),
        CheckConstraint(
            "category IN ('primal', 'special_summon')",
            name="ck_aeons_category",
        ),
        Index("ix_aeons_source_category", "source_id", "category"),
        Index("ix_aeons_source_affinity", "source_id", "affinity"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[UUID] = mapped_column(
        ForeignKey("books.uuid", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(255))
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    category: Mapped[str] = mapped_column(
        String(32), default="primal", server_default="primal"
    )
    affinity: Mapped[str | None] = mapped_column(String(64), nullable=True)
    idol_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    idol_availability: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    idol_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    summon_cost: Mapped[str | None] = mapped_column(String(255), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, default="")
    speed: Mapped[str | None] = mapped_column(Text, default="")
    size: Mapped[str | None] = mapped_column(Text, default="")
    spells: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONBVariant, default=list
    )
    technicks: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONBVariant, default=list
    )
    stat_progression: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONBVariant, default=list
    )
    table_notes: Mapped[list[str] | None] = mapped_column(
        JSONBVariant, default=list
    )

    source: Mapped[Book] = relationship(back_populates="aeons")
    abilities: Mapped[list[AeonAbility]] = relationship(
        back_populates="aeon",
        cascade="all, delete-orphan",
        order_by="AeonAbility.sort_order",
    )


class AeonAbility(Base):
    """A passive, active, or ultimate ability belonging to an :class:`Aeon`."""

    __tablename__ = "aeon_abilities"
    __table_args__ = (UniqueConstraint("aeon_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    aeon_id: Mapped[int] = mapped_column(
        ForeignKey("aeons.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text, default="")
    is_ultimate: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false"
    )
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    aeon: Mapped[Aeon] = relationship(back_populates="abilities")


Index(
    "ix_aeons_source_lower_name",
    Aeon.source_id,
    func.lower(Aeon.name),
)
Index("ix_aeons_lower_name", func.lower(Aeon.name))
