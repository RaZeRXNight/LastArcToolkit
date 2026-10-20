"""SQLAlchemy models for reusable technicks and skills."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Column, ForeignKey, String, Table, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base
from .books import Book

if TYPE_CHECKING:
    from .monsters import Monster


monster_technicks = Table(
    "monster_technicks",
    Base.metadata,
    Column(
        "monster_id", ForeignKey("monsters.id", ondelete="CASCADE"), primary_key=True
    ),
    Column(
        "technick_id", ForeignKey("technicks.id", ondelete="CASCADE"), primary_key=True
    ),
)


class Technick(Base):
    """A reusable technick available to monsters and player characters."""

    __tablename__ = "technicks"
    __table_args__ = (UniqueConstraint("source_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[UUID] = mapped_column(
        ForeignKey("books.uuid", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(255))

    source: Mapped[Book] = relationship(back_populates="technicks")
    monsters: Mapped[list[Monster]] = relationship(
        secondary=monster_technicks, back_populates="technicks"
    )


class Skill(Base):
    """A reusable skill available to monsters and player characters."""

    __tablename__ = "skills"
    __table_args__ = (UniqueConstraint("source_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[UUID] = mapped_column(
        ForeignKey("books.uuid", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(255))

    source: Mapped[Book] = relationship(back_populates="skills")
    monster_skills: Mapped[list[MonsterSkill]] = relationship(
        back_populates="skill", cascade="all, delete-orphan"
    )


class MonsterSkill(Base):
    """A monster's skill modifier.

    Modifiers belong to this link rather than :class:`Skill`: a skill such as
    ``perception`` may have a different value for every monster or player.
    """

    __tablename__ = "monster_skills"

    monster_id: Mapped[int] = mapped_column(
        ForeignKey("monsters.id", ondelete="CASCADE"), primary_key=True
    )
    skill_id: Mapped[int] = mapped_column(
        ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True
    )
    source_id: Mapped[UUID] = mapped_column(
        ForeignKey("books.uuid", ondelete="CASCADE"), index=True
    )
    modifier: Mapped[str] = mapped_column(String(64))

    monster: Mapped[Monster] = relationship(back_populates="skill_links")
    skill: Mapped[Skill] = relationship(back_populates="monster_skills")
    source: Mapped[Book] = relationship(back_populates="monster_skills")
