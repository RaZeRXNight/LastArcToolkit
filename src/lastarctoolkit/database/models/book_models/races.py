"""SQLAlchemy models for parsed race and racial-trait entries."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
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

from ..base import Base, JSONBVariant
from .books import Book

if TYPE_CHECKING:
    from ..web_models.characters import Character
    from .technicks import Technick


racial_technicks = Table(
    "racial_technicks",
    Base.metadata,
    Column(
        "race_id", ForeignKey("races.id", ondelete="CASCADE"), primary_key=True
    ),
    Column(
        "technick_id",
        ForeignKey("technicks.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    ),
)


class Race(Base):
    """A playable race and its labelled metadata extracted from a source book."""

    __tablename__ = "races"
    __table_args__ = (UniqueConstraint("source_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[UUID] = mapped_column(
        ForeignKey("books.uuid", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(255))
    race_metadata: Mapped[dict[str, Any] | None] = mapped_column(
        "metadata", JSONBVariant, default=dict
    )

    source: Mapped[Book] = relationship(back_populates="races")
    traits: Mapped[list[RacialTrait]] = relationship(
        back_populates="race",
        cascade="all, delete-orphan",
        order_by="RacialTrait.sort_order",
    )
    technicks: Mapped[list[Technick]] = relationship(
        secondary=racial_technicks, back_populates="races"
    )
    characters: Mapped[list[Character]] = relationship(back_populates="race")

    def __init__(self, **kwargs: Any) -> None:
        if "metadata" in kwargs and "race_metadata" not in kwargs:
            kwargs["race_metadata"] = kwargs.pop("metadata")
        super().__init__(**kwargs)


class RacialTrait(Base):
    """A named racial trait belonging to a :class:`Race`."""

    __tablename__ = "racial_traits"
    __table_args__ = (UniqueConstraint("race_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    race_id: Mapped[int] = mapped_column(
        ForeignKey("races.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text, default="")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    race: Mapped[Race] = relationship(back_populates="traits")


Index(
    "ix_races_source_lower_name",
    Race.source_id,
    func.lower(Race.name),
)
Index("ix_races_lower_name", func.lower(Race.name))
