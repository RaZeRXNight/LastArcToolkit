"""SQLAlchemy models for Encounters, Encounter States, and Encounter Monsters."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base, JSONBVariant

if TYPE_CHECKING:
    from ..book_models.monsters import Monster
    from .auth import User
    from .campaigns import Campaign, CampaignEncounter


class Encounter(Base):
    """A tactical encounter definition with party configuration and monster roster."""

    __tablename__ = "encounters"
    __table_args__ = (
        CheckConstraint("player_count >= 1", name="player_count_positive"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    creator_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text, default="")
    player_count: Mapped[int] = mapped_column(
        Integer, default=4, nullable=False
    )
    player_levels: Mapped[list[int] | None] = mapped_column(
        JSONBVariant, default=list
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    creator: Mapped[User | None] = relationship(
        back_populates="created_encounters"
    )
    state: Mapped[EncounterState | None] = relationship(
        back_populates="encounter",
        uselist=False,
        cascade="all, delete-orphan",
    )
    encounter_monsters: Mapped[list[EncounterMonster]] = relationship(
        back_populates="encounter", cascade="all, delete-orphan"
    )
    monsters: Mapped[list[Monster]] = relationship(
        secondary="encounter_monsters", viewonly=True
    )
    campaign_links: Mapped[list[CampaignEncounter]] = relationship(
        back_populates="encounter", cascade="all, delete-orphan"
    )
    campaigns: Mapped[list[Campaign]] = relationship(
        secondary="campaign_encounters", viewonly=True
    )


class EncounterState(Base):
    """Live combat tracker state associated 1:1 with an :class:`Encounter`."""

    __tablename__ = "encounter_states"
    __table_args__ = (
        CheckConstraint("round_number >= 1", name="round_number_positive"),
        CheckConstraint(
            "active_turn_index >= 0", name="active_turn_index_non_negative"
        ),
        CheckConstraint("revision >= 0", name="revision_non_negative"),
    )

    encounter_id: Mapped[UUID] = mapped_column(
        ForeignKey("encounters.id", ondelete="CASCADE"),
        primary_key=True,
    )
    status: Mapped[str] = mapped_column(
        String(32), default="building", nullable=False
    )
    round_number: Mapped[int] = mapped_column(
        Integer, default=1, nullable=False
    )
    active_turn_index: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )
    revision: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )
    combatants: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONBVariant, default=list
    )
    log: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONBVariant, default=list
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    encounter: Mapped[Encounter] = relationship(back_populates="state")


class EncounterMonster(Base):
    """Association assigning a monster and its count to an :class:`Encounter`."""

    __tablename__ = "encounter_monsters"
    __table_args__ = (
        CheckConstraint("count >= 1", name="count_positive"),
    )

    encounter_id: Mapped[UUID] = mapped_column(
        ForeignKey("encounters.id", ondelete="CASCADE"),
        primary_key=True,
    )
    monster_id: Mapped[int] = mapped_column(
        ForeignKey("monsters.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    )
    creator_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    custom_name: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    encounter: Mapped[Encounter] = relationship(
        back_populates="encounter_monsters"
    )
    monster: Mapped[Monster] = relationship(
        back_populates="encounter_monsters"
    )
    creator: Mapped[User | None] = relationship(
        back_populates="created_encounter_monsters"
    )
