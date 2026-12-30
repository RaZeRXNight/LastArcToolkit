"""SQLAlchemy models for parsed base classes, progressions, talents, and links."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base, JSONBVariant
from .books import Book

if TYPE_CHECKING:
    from ..web_models.characters import Character
    from .skills import Skill
    from .technicks import Technick


class BaseClass(Base):
    """A character base class extracted from ``Chapter 3: Base Classes``."""

    __tablename__ = "base_classes"
    __table_args__ = (UniqueConstraint("source_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[UUID] = mapped_column(
        ForeignKey("books.uuid", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(255))
    class_tier: Mapped[str] = mapped_column(
        String(32), default="base", server_default="base"
    )
    description: Mapped[str | None] = mapped_column(Text, default="")
    hit_points: Mapped[str | None] = mapped_column(Text, default="")
    mana_points: Mapped[str | None] = mapped_column(Text, default="")
    defence_bonuses: Mapped[str | None] = mapped_column(Text, default="")
    initiative: Mapped[str | None] = mapped_column(Text, default="")
    starting_gold: Mapped[str | None] = mapped_column(Text, default="")
    requirements: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBVariant, default=None
    )
    class_features: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONBVariant, default=list
    )
    available_talent_trees: Mapped[list[str] | None] = mapped_column(
        JSONBVariant, default=list
    )
    extra_sections: Mapped[list[dict[str, str]] | None] = mapped_column(
        JSONBVariant, default=list
    )

    source: Mapped[Book] = relationship(back_populates="base_classes")
    level_perks: Mapped[list[ClassLevelPerk]] = relationship(
        back_populates="base_class",
        cascade="all, delete-orphan",
        order_by="ClassLevelPerk.level",
    )
    class_skills: Mapped[list[ClassSkill]] = relationship(
        back_populates="base_class", cascade="all, delete-orphan"
    )
    skills: Mapped[list[Skill]] = relationship(
        secondary="class_skills", viewonly=True
    )
    talent_trees: Mapped[list[ClassTalentTree]] = relationship(
        back_populates="base_class",
        cascade="all, delete-orphan",
        order_by="ClassTalentTree.sort_order",
    )
    class_technicks: Mapped[list[ClassTechnick]] = relationship(
        back_populates="base_class",
        cascade="all, delete-orphan",
        order_by="ClassTechnick.sort_order",
    )
    technicks: Mapped[list[Technick]] = relationship(
        secondary="class_technicks", viewonly=True
    )
    characters: Mapped[list[Character]] = relationship(
        back_populates="base_class"
    )


class ClassLevelPerk(Base):
    """The ordered class features gained at a specific class level."""

    __tablename__ = "class_level_perks"

    class_id: Mapped[int] = mapped_column(
        ForeignKey("base_classes.id", ondelete="CASCADE"), primary_key=True
    )
    level: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    features: Mapped[list[str]] = mapped_column(JSONBVariant, default=list)

    base_class: Mapped[BaseClass] = relationship(back_populates="level_perks")


class ClassSkill(Base):
    """Association between a base class and a class skill with its training rule."""

    __tablename__ = "class_skills"

    class_id: Mapped[int] = mapped_column(
        ForeignKey("base_classes.id", ondelete="CASCADE"), primary_key=True
    )
    skill_id: Mapped[int] = mapped_column(
        ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    trained: Mapped[str | None] = mapped_column(Text, default="")

    base_class: Mapped[BaseClass] = relationship(back_populates="class_skills")
    skill: Mapped[Skill] = relationship(back_populates="class_skills")


class ClassTalentTree(Base):
    """A named talent tree available to a :class:`BaseClass`."""

    __tablename__ = "class_talent_trees"
    __table_args__ = (UniqueConstraint("class_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    class_id: Mapped[int] = mapped_column(
        ForeignKey("base_classes.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text, default="")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    base_class: Mapped[BaseClass] = relationship(back_populates="talent_trees")
    talents: Mapped[list[ClassTalent]] = relationship(
        back_populates="tree",
        cascade="all, delete-orphan",
        order_by="ClassTalent.sort_order",
    )


class ClassTalent(Base):
    """An individual talent within a :class:`ClassTalentTree`."""

    __tablename__ = "class_talents"
    __table_args__ = (UniqueConstraint("tree_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    tree_id: Mapped[int] = mapped_column(
        ForeignKey("class_talent_trees.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text, default="")
    prerequisites: Mapped[list[str] | None] = mapped_column(
        JSONBVariant, default=list
    )
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    tree: Mapped[ClassTalentTree] = relationship(back_populates="talents")


class ClassTechnick(Base):
    """Association between a base class and a starting or bonus technick."""

    __tablename__ = "class_technicks"
    __table_args__ = (
        CheckConstraint(
            "grant_type IN ('starting', 'bonus')",
            name="ck_class_technicks_grant_type",
        ),
    )

    class_id: Mapped[int] = mapped_column(
        ForeignKey("base_classes.id", ondelete="CASCADE"), primary_key=True
    )
    technick_id: Mapped[int] = mapped_column(
        ForeignKey("technicks.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    grant_type: Mapped[str] = mapped_column(String(32), primary_key=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    base_class: Mapped[BaseClass] = relationship(back_populates="class_technicks")
    technick: Mapped[Technick] = relationship(back_populates="class_technicks")


class SupplementalTalentTree(Base):
    """A standalone supplemental talent tree (e.g. Atlas & Gazetteer) targeting a class."""

    __tablename__ = "supplemental_talent_trees"
    __table_args__ = (
        UniqueConstraint("source_id", "target_class_name", "name"),
        CheckConstraint(
            "target_class_tier IN ('base', 'advanced', 'general')",
            name="ck_supp_talent_trees_target_class_tier",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[UUID] = mapped_column(
        ForeignKey("books.uuid", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(255))
    target_class_name: Mapped[str] = mapped_column(String(255))
    target_class_tier: Mapped[str] = mapped_column(
        String(32), default="base", server_default="base"
    )
    description: Mapped[str | None] = mapped_column(Text, default="")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    source: Mapped[Book] = relationship(
        back_populates="supplemental_talent_trees"
    )
    talents: Mapped[list[SupplementalTalent]] = relationship(
        back_populates="tree",
        cascade="all, delete-orphan",
        order_by="SupplementalTalent.sort_order",
    )


class SupplementalTalent(Base):
    """An individual talent within a :class:`SupplementalTalentTree`."""

    __tablename__ = "supplemental_talents"
    __table_args__ = (UniqueConstraint("tree_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    tree_id: Mapped[int] = mapped_column(
        ForeignKey("supplemental_talent_trees.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text, default="")
    prerequisites: Mapped[list[str] | None] = mapped_column(
        JSONBVariant, default=list
    )
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    tree: Mapped[SupplementalTalentTree] = relationship(
        back_populates="talents"
    )


Index(
    "ix_base_classes_source_lower_name",
    BaseClass.source_id,
    func.lower(BaseClass.name),
)
Index("ix_base_classes_lower_name", func.lower(BaseClass.name))
Index(
    "ix_supp_talent_trees_source_lower_name",
    SupplementalTalentTree.source_id,
    func.lower(SupplementalTalentTree.name),
)
Index(
    "ix_supp_talent_trees_lower_name",
    func.lower(SupplementalTalentTree.name),
)
Index(
    "ix_supp_talent_trees_lower_target_class",
    func.lower(SupplementalTalentTree.target_class_name),
)
