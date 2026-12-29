"""SQLAlchemy models for monster stat blocks extracted from the source PDF."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import (
    Column,
    ForeignKey,
    Index,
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
    from ..web_models.encounters import Encounter, EncounterMonster
    from .magick import Magick
    from .performances import Performance
    from .skills import MonsterSkill
    from .technicks import Technick


monster_abilities = Table(
    "monster_abilities",
    Base.metadata,
    Column(
        "monster_id", ForeignKey("monsters.id", ondelete="CASCADE"), primary_key=True
    ),
    Column(
        "ability_id",
        ForeignKey("abilities.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    ),
)

monster_behaviors = Table(
    "monster_behaviors",
    Base.metadata,
    Column(
        "monster_id", ForeignKey("monsters.id", ondelete="CASCADE"), primary_key=True
    ),
    Column(
        "behavior_id",
        ForeignKey("behaviors.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    ),
)


class Monster(Base):
    """A monster stat block returned by :meth:`monsterParser.monsterParser`.

    The parser intentionally preserves several source values as text because
    they can contain fractional values or rule annotations.  The JSON fields
    retain variable-shaped portions of the stat block while the relationships
    model its repeatable statistics.
    """

    __tablename__ = "monsters"
    __table_args__ = (
        UniqueConstraint("source_id", "name"),
        Index("ix_monsters_source_cr", "source_id", "cr"),
        Index("ix_monsters_source_type", "source_id", "type"),
        Index("ix_monsters_source_size", "source_id", "size"),
        Index("ix_monsters_source_level", "source_id", "level"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[UUID] = mapped_column(
        ForeignKey("books.uuid", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(255), index=True)

    # Header
    challenge_rating: Mapped[str | None] = mapped_column("cr", String(32))
    experience: Mapped[str | None] = mapped_column("xp", String(32))
    hit_points: Mapped[str | None] = mapped_column("hp", String(64))
    magic_points: Mapped[str | None] = mapped_column("mp", String(64))
    initiative: Mapped[str | None] = mapped_column("init", String(64))
    speed: Mapped[str | None] = mapped_column(String(255))
    senses: Mapped[str | None] = mapped_column(String(255))
    alignment: Mapped[str | None] = mapped_column(String(64))
    size: Mapped[str | None] = mapped_column(String(32))
    monster_type: Mapped[str | None] = mapped_column("type", String(128))
    level: Mapped[str | None] = mapped_column(String(32))
    description: Mapped[str | None] = mapped_column(Text)

    # Defence and offence. Lists and parser-defined keys are retained in JSON
    # so stat blocks with non-standard defences or attacks are not discarded.
    reflex: Mapped[str | None] = mapped_column("ref", String(64))
    fortitude: Mapped[str | None] = mapped_column("fort", String(64))
    will: Mapped[str | None] = mapped_column(String(64))
    damage_reduction: Mapped[str | None] = mapped_column("dr", String(255))
    immunities: Mapped[list[str] | None] = mapped_column(JSONBVariant)
    weaknesses: Mapped[list[str] | None] = mapped_column(JSONBVariant)
    defence_data: Mapped[dict[str, Any] | None] = mapped_column(JSONBVariant)
    attacks: Mapped[list[dict[str, str]] | None] = mapped_column(JSONBVariant)
    space: Mapped[str | None] = mapped_column(String(64))
    reach: Mapped[str | None] = mapped_column(String(64))
    offence_data: Mapped[dict[str, Any] | None] = mapped_column(JSONBVariant)

    # The parser emits attributes as arbitrary name/modifier pairs.
    attributes: Mapped[dict[str, str] | None] = mapped_column(JSONBVariant)

    source: Mapped[Book] = relationship(back_populates="monsters")
    behaviors: Mapped[list[Behavior]] = relationship(
        secondary=monster_behaviors, back_populates="monsters"
    )
    abilities: Mapped[list[Ability]] = relationship(
        secondary=monster_abilities, back_populates="monsters"
    )
    technicks: Mapped[list[Technick]] = relationship(
        secondary="monster_technicks", back_populates="monsters"
    )
    magicks: Mapped[list[Magick]] = relationship(
        secondary="monster_magicks", back_populates="monsters"
    )
    performances: Mapped[list[Performance]] = relationship(
        secondary="monster_performances", back_populates="monsters"
    )
    skill_links: Mapped[list[MonsterSkill]] = relationship(
        back_populates="monster", cascade="all, delete-orphan"
    )
    encounter_monsters: Mapped[list[EncounterMonster]] = relationship(
        back_populates="monster", cascade="all, delete-orphan"
    )
    encounters: Mapped[list[Encounter]] = relationship(
        secondary="encounter_monsters", viewonly=True
    )


class Ability(Base):
    """A reusable named ability that can be assigned to many monsters."""

    __tablename__ = "abilities"
    __table_args__ = (UniqueConstraint("source_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[UUID] = mapped_column(
        ForeignKey("books.uuid", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text)

    source: Mapped[Book] = relationship(back_populates="abilities")
    monsters: Mapped[list[Monster]] = relationship(
        secondary=monster_abilities, back_populates="abilities"
    )


class Behavior(Base):
    """A reusable named behavior that can be assigned to many monsters."""

    __tablename__ = "behaviors"
    __table_args__ = (UniqueConstraint("source_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[UUID] = mapped_column(
        ForeignKey("books.uuid", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text)

    source: Mapped[Book] = relationship(back_populates="behaviors")
    monsters: Mapped[list[Monster]] = relationship(
        secondary=monster_behaviors, back_populates="behaviors"
    )


Index(
    "ix_monsters_source_lower_name",
    Monster.source_id,
    func.lower(Monster.name),
)
Index("ix_monsters_lower_name", func.lower(Monster.name))
Index(
    "ix_abilities_source_lower_name",
    Ability.source_id,
    func.lower(Ability.name),
)
Index(
    "ix_behaviors_source_lower_name",
    Behavior.source_id,
    func.lower(Behavior.name),
)


# Import these models when this module is imported as well.  This keeps all
# relationship targets registered for callers that import ``Monster`` directly.
from .magick import Magick, monster_magicks  # noqa: E402, F401
from .performances import Performance, monster_performances  # noqa: E402, F401
from .skills import MonsterSkill, Skill  # noqa: E402, F401
from .technicks import Technick, monster_technicks  # noqa: E402, F401
