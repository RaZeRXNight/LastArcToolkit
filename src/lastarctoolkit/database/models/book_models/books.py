"""SQLAlchemy model for a PDF source book."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)

if TYPE_CHECKING:
    from ..web_models.campaigns import Campaign, CampaignSource
    from .aeons import Aeon
    from .classes import BaseClass, SupplementalTalentTree
    from .equipage import Equipage
    from .magick import HighArcana, Magick, MagickSchool
    from .monsters import Ability, Behavior, Monster
    from .performances import Performance
    from .races import Race
    from .skills import MonsterSkill, Skill
    from .technicks import Technick


class Book(Base):
    """A specific PDF source from which game data was extracted."""

    __tablename__ = "books"

    uuid: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(255), unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        server_default=func.now(),
        nullable=False,
    )
    last_updated: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        server_default=func.now(),
        onupdate=_utc_now,
        nullable=False,
    )

    races: Mapped[list[Race]] = relationship(
        back_populates="source",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    base_classes: Mapped[list[BaseClass]] = relationship(
        back_populates="source",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    supplemental_talent_trees: Mapped[list[SupplementalTalentTree]] = relationship(
        back_populates="source",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    monsters: Mapped[list[Monster]] = relationship(
        back_populates="source",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    abilities: Mapped[list[Ability]] = relationship(
        back_populates="source",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    behaviors: Mapped[list[Behavior]] = relationship(
        back_populates="source",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    technicks: Mapped[list[Technick]] = relationship(
        back_populates="source",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    skills: Mapped[list[Skill]] = relationship(
        back_populates="source",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    monster_skills: Mapped[list[MonsterSkill]] = relationship(
        back_populates="source",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    magick_schools: Mapped[list[MagickSchool]] = relationship(
        back_populates="source",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    magicks: Mapped[list[Magick]] = relationship(
        back_populates="source",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    high_arcana: Mapped[list[HighArcana]] = relationship(
        back_populates="source",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    performances: Mapped[list[Performance]] = relationship(
        back_populates="source",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    equipage: Mapped[list[Equipage]] = relationship(
        back_populates="source",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    aeons: Mapped[list[Aeon]] = relationship(
        back_populates="source",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    campaign_sources: Mapped[list[CampaignSource]] = relationship(
        back_populates="book",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    campaigns: Mapped[list[Campaign]] = relationship(
        secondary="campaign_sources", viewonly=True
    )
