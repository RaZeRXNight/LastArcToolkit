"""SQLAlchemy models for parsed skill entries, skill actions, and monster links."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    Boolean,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base
from .books import Book

if TYPE_CHECKING:
    from .classes import BaseClass, ClassSkill
    from .monsters import Monster


class Skill(Base):
    """A reusable skill available to monsters and player characters."""

    __tablename__ = "skills"
    __table_args__ = (UniqueConstraint("source_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[UUID] = mapped_column(
        ForeignKey("books.uuid", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(255))
    attribute: Mapped[str | None] = mapped_column(String(64), default="")
    trained_only: Mapped[bool] = mapped_column(Boolean, default=False)
    armour_check_penalty: Mapped[bool] = mapped_column(Boolean, default=False)
    description: Mapped[str | None] = mapped_column(Text, default="")
    additional: Mapped[str | None] = mapped_column(Text, default="")
    time: Mapped[str | None] = mapped_column(Text, default="")
    retry: Mapped[str | None] = mapped_column(Text, default="")

    source: Mapped[Book] = relationship(back_populates="skills")
    actions: Mapped[list[SkillAction]] = relationship(
        back_populates="skill",
        cascade="all, delete-orphan",
        order_by="SkillAction.sort_order",
    )
    class_skills: Mapped[list[ClassSkill]] = relationship(
        back_populates="skill", cascade="all, delete-orphan"
    )
    base_classes: Mapped[list[BaseClass]] = relationship(
        secondary="class_skills", viewonly=True
    )
    monster_skills: Mapped[list[MonsterSkill]] = relationship(
        back_populates="skill", cascade="all, delete-orphan"
    )


class SkillAction(Base):
    """A named action or sub-use defined within a :class:`Skill` entry."""

    __tablename__ = "skill_actions"
    __table_args__ = (UniqueConstraint("skill_id", "sort_order"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    skill_id: Mapped[int] = mapped_column(
        ForeignKey("skills.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(255))
    trained_only: Mapped[bool] = mapped_column(Boolean, default=False)
    description: Mapped[str] = mapped_column(Text, default="")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    skill: Mapped[Skill] = relationship(back_populates="actions")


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
        ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    source_id: Mapped[UUID] = mapped_column(
        ForeignKey("books.uuid", ondelete="CASCADE"), index=True
    )
    modifier: Mapped[str] = mapped_column(Text)

    monster: Mapped[Monster] = relationship(back_populates="skill_links")
    skill: Mapped[Skill] = relationship(back_populates="monster_skills")
    source: Mapped[Book] = relationship(back_populates="monster_skills")


Index(
    "ix_skills_source_lower_name",
    Skill.source_id,
    func.lower(Skill.name),
)
Index("ix_skills_lower_name", func.lower(Skill.name))
