"""SQLAlchemy model for player characters referenced by campaigns and encounters."""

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
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base, JSONBVariant

if TYPE_CHECKING:
    from ..book_models.classes import BaseClass
    from ..book_models.races import Race
    from .auth import User
    from .campaigns import Campaign, CampaignCharacter


class Character(Base):
    """A player character that can join campaigns and participate in encounters."""

    __tablename__ = "characters"
    __table_args__ = (
        CheckConstraint("level >= 1", name="level_positive"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(255), index=True)
    level: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    race_id: Mapped[int | None] = mapped_column(
        ForeignKey("races.id", ondelete="SET NULL"), nullable=True, index=True
    )
    class_id: Mapped[int | None] = mapped_column(
        ForeignKey("base_classes.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    max_hp: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_mp: Mapped[int | None] = mapped_column(Integer, nullable=True)
    init_bonus: Mapped[str | None] = mapped_column(String(64), nullable=True)
    data: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBVariant, default=dict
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

    user: Mapped[User] = relationship(back_populates="characters")
    race: Mapped[Race | None] = relationship(back_populates="characters")
    base_class: Mapped[BaseClass | None] = relationship(
        back_populates="characters"
    )
    campaign_links: Mapped[list[CampaignCharacter]] = relationship(
        back_populates="character", cascade="all, delete-orphan"
    )
    campaigns: Mapped[list[Campaign]] = relationship(
        secondary="campaign_characters", viewonly=True
    )
