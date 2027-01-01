"""SQLAlchemy models for parsed equipage entries and magick links."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base, JSONBVariant
from .books import Book

if TYPE_CHECKING:
    from .magick import Magick
    from .monsters import MonsterLoot


class Equipage(Base):
    """An equipment, consumable, mount, or crafting resource item."""

    __tablename__ = "equipage"
    __table_args__ = (UniqueConstraint("source_id", "category", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[UUID] = mapped_column(
        ForeignKey("books.uuid", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(String(255))
    category: Mapped[str] = mapped_column(String(64), index=True)
    cost: Mapped[str] = mapped_column(Text, default="")
    availability: Mapped[str | None] = mapped_column(String(64), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    crafting: Mapped[str | None] = mapped_column(Text, nullable=True)
    cursed_item: Mapped[str | None] = mapped_column(Text, nullable=True)
    bulk: Mapped[str | None] = mapped_column(Text, nullable=True)
    properties: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBVariant, default=dict
    )

    source: Mapped[Book] = relationship(back_populates="equipage")
    magick_links: Mapped[list[MagickEquipage]] = relationship(
        back_populates="equipage", cascade="all, delete-orphan"
    )
    magicks: Mapped[list[Magick]] = relationship(
        secondary="magick_equipage", viewonly=True
    )
    monster_loot_links: Mapped[list[MonsterLoot]] = relationship(
        back_populates="equipage", passive_deletes=True
    )
    crafting_materials: Mapped[list[EquipageCraftingMaterial]] = relationship(
        foreign_keys="EquipageCraftingMaterial.equipage_id",
        back_populates="equipage",
        cascade="all, delete-orphan",
        order_by="EquipageCraftingMaterial.sort_order",
    )
    used_in_crafting: Mapped[list[EquipageCraftingMaterial]] = relationship(
        foreign_keys="EquipageCraftingMaterial.material_equipage_id",
        back_populates="material_equipage",
        passive_deletes=True,
    )


class MagickEquipage(Base):
    """Link between an :class:`Equipage` item and a :class:`Magick` spell."""

    __tablename__ = "magick_equipage"

    equipage_id: Mapped[int] = mapped_column(
        ForeignKey("equipage.id", ondelete="CASCADE"), primary_key=True
    )
    magick_id: Mapped[int] = mapped_column(
        ForeignKey("magicks.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    relationship_type: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    equipage: Mapped[Equipage] = relationship(back_populates="magick_links")
    magick: Mapped[Magick] = relationship(back_populates="equipage_links")


class EquipageCraftingMaterial(Base):
    """Normalized crafting reagent requirement linking an :class:`Equipage` to its material."""

    __tablename__ = "equipage_crafting_materials"
    __table_args__ = (
        Index("ix_eq_craft_mat_equipage_sort", "equipage_id", "sort_order"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    equipage_id: Mapped[int] = mapped_column(
        ForeignKey("equipage.id", ondelete="CASCADE")
    )
    material_equipage_id: Mapped[int | None] = mapped_column(
        ForeignKey("equipage.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    material_name: Mapped[str] = mapped_column(String(255))
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    craft_skill: Mapped[str | None] = mapped_column(String(64), nullable=True)
    craft_dc: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    equipage: Mapped[Equipage] = relationship(
        foreign_keys=[equipage_id],
        back_populates="crafting_materials",
    )
    material_equipage: Mapped[Equipage | None] = relationship(
        foreign_keys=[material_equipage_id],
        back_populates="used_in_crafting",
    )


Index(
    "ix_equipage_source_cat_lower_name",
    Equipage.source_id,
    Equipage.category,
    func.lower(Equipage.name),
)
Index("ix_equipage_lower_name", func.lower(Equipage.name))
Index(
    "ix_eq_craft_mat_lower_name",
    func.lower(EquipageCraftingMaterial.material_name),
)
