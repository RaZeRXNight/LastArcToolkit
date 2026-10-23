"""SQLAlchemy model for a PDF source book."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

if TYPE_CHECKING:
    from .monsters import Ability, Behavior, Monster
    from .skills import MonsterSkill, Skill
    from .technicks import Technick


class Book(Base):
    """A specific PDF source from which game data was extracted."""

    __tablename__ = "books"

    uuid: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(255), index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    last_updated: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    monsters: Mapped[list[Monster]] = relationship(back_populates="source")
    abilities: Mapped[list[Ability]] = relationship(back_populates="source")
    behaviors: Mapped[list[Behavior]] = relationship(back_populates="source")
    technicks: Mapped[list[Technick]] = relationship(back_populates="source")
    skills: Mapped[list[Skill]] = relationship(back_populates="source")
    monster_skills: Mapped[list[MonsterSkill]
                           ] = relationship(back_populates="source")
