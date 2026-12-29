"""SQLAlchemy models for Campaigns and their Character, Encounter, and Book links."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base

if TYPE_CHECKING:
    from ..book_models.books import Book
    from .auth import User
    from .characters import Character
    from .encounters import Encounter


class Campaign(Base):
    """A campaign organizing characters, encounters, and enabled book sources."""

    __tablename__ = "campaigns"
    __table_args__ = (
        Index(
            "ix_campaigns_public_created_at",
            "created_at",
            postgresql_where=text("public IS TRUE"),
            sqlite_where=text("public = 1"),
        ),
    )

    campaign_id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    creator_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(
        String(255), default="Untitled Campaign", index=True
    )
    description: Mapped[str | None] = mapped_column(Text, default="")
    public: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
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

    creator: Mapped[User] = relationship(back_populates="created_campaigns")
    campaign_characters: Mapped[list[CampaignCharacter]] = relationship(
        back_populates="campaign", cascade="all, delete-orphan"
    )
    characters: Mapped[list[Character]] = relationship(
        secondary="campaign_characters", viewonly=True
    )
    campaign_encounters: Mapped[list[CampaignEncounter]] = relationship(
        back_populates="campaign", cascade="all, delete-orphan"
    )
    encounters: Mapped[list[Encounter]] = relationship(
        secondary="campaign_encounters", viewonly=True
    )
    campaign_sources: Mapped[list[CampaignSource]] = relationship(
        back_populates="campaign", cascade="all, delete-orphan"
    )
    sources: Mapped[list[Book]] = relationship(
        secondary="campaign_sources", viewonly=True
    )


class CampaignCharacter(Base):
    """Association linking a character and its owning user to a campaign."""

    __tablename__ = "campaign_characters"

    campaign_id: Mapped[UUID] = mapped_column(
        ForeignKey("campaigns.campaign_id", ondelete="CASCADE"),
        primary_key=True,
    )
    character_id: Mapped[UUID] = mapped_column(
        ForeignKey("characters.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    campaign: Mapped[Campaign] = relationship(
        back_populates="campaign_characters"
    )
    character: Mapped[Character] = relationship(
        back_populates="campaign_links"
    )
    user: Mapped[User] = relationship(back_populates="campaign_characters")


class CampaignEncounter(Base):
    """Association linking an encounter to a campaign."""

    __tablename__ = "campaign_encounters"

    campaign_id: Mapped[UUID] = mapped_column(
        ForeignKey("campaigns.campaign_id", ondelete="CASCADE"),
        primary_key=True,
    )
    encounter_id: Mapped[UUID] = mapped_column(
        ForeignKey("encounters.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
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

    campaign: Mapped[Campaign] = relationship(
        back_populates="campaign_encounters"
    )
    encounter: Mapped[Encounter] = relationship(
        back_populates="campaign_links"
    )


class CampaignSource(Base):
    """Association enabling or disabling a source Book within a campaign."""

    __tablename__ = "campaign_sources"

    campaign_id: Mapped[UUID] = mapped_column(
        ForeignKey("campaigns.campaign_id", ondelete="CASCADE"),
        primary_key=True,
    )
    book_id: Mapped[UUID] = mapped_column(
        ForeignKey("books.uuid", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    )
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    campaign: Mapped[Campaign] = relationship(back_populates="campaign_sources")
    book: Mapped[Book] = relationship(back_populates="campaign_sources")
