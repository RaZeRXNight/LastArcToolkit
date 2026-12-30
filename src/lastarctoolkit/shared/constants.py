"""Shared constants for database query pagination, sorting, and filtering."""

from __future__ import annotations

from enum import Enum

DEFAULT_QUERY_LIMIT: int = 10
MAX_QUERY_LIMIT: int = 15
MIN_QUERY_LIMIT: int = 1
DEFAULT_QUERY_OFFSET: int = 0

DEFAULT_SORT_BY: str = "id"
DEFAULT_SORT_ORDER: str = "asc"
ALLOWED_SORT_ORDERS: tuple[str, ...] = ("asc", "desc")

RESERVED_QUERY_PARAMS: frozenset[str] = frozenset(
    {"type", "element_type", "sort_by", "sort_order", "limit", "offset"}
)
INT_FILTER_KEYS: frozenset[str] = frozenset({"mp_cost"})
BOOL_FILTER_KEYS: frozenset[str] = frozenset(
    {"trained_only", "armour_check_penalty"})
UUID_FILTER_KEYS: frozenset[str] = frozenset({"source_id"})


class ElementType(str, Enum):
    """Supported compendium element types for database and PDF queries."""

    monsters = "monsters"
    races = "races"
    classes = "classes"
    talents = "talents"
    equipage = "equipage"
    skills = "skills"
    technicks = "technicks"
    magick = "magick"
    magick_schools = "magick_schools"
    high_arcana = "high_arcana"
    performances = "performances"
    aeons = "aeons"


ELEMENT_TYPE_ALIASES: dict[str, ElementType] = {
    "monster": ElementType.monsters,
    "monsters": ElementType.monsters,
    "race": ElementType.races,
    "races": ElementType.races,
    "class": ElementType.classes,
    "classes": ElementType.classes,
    "base_classes": ElementType.classes,
    "advanced_classes": ElementType.classes,
    "advanced-classes": ElementType.classes,
    "talent": ElementType.talents,
    "talents": ElementType.talents,
    "talent_trees": ElementType.talents,
    "talent-trees": ElementType.talents,
    "supplemental_talents": ElementType.talents,
    "supplemental-talents": ElementType.talents,
    "equipage": ElementType.equipage,
    "skill": ElementType.skills,
    "skills": ElementType.skills,
    "technick": ElementType.technicks,
    "technicks": ElementType.technicks,
    "magick": ElementType.magick,
    "magicks": ElementType.magick,
    "spells": ElementType.magick,
    "magick_schools": ElementType.magick_schools,
    "magick-schools": ElementType.magick_schools,
    "schools": ElementType.magick_schools,
    "high_arcana": ElementType.high_arcana,
    "high-arcana": ElementType.high_arcana,
    "performance": ElementType.performances,
    "performances": ElementType.performances,
    "aeon": ElementType.aeons,
    "aeons": ElementType.aeons,
    "primal": ElementType.aeons,
    "primals": ElementType.aeons,
    "summon": ElementType.aeons,
    "summons": ElementType.aeons,
}

ELEMENT_ALLOWED_FILTERS: dict[ElementType, tuple[str, ...]] = {
    ElementType.monsters: (
        "source_id",
        "query",
        "name",
        "cr",
        "monster_type",
        "size",
        "alignment",
        "level",
    ),
    ElementType.races: ("source_id", "query", "name"),
    ElementType.classes: (
        "source_id",
        "query",
        "name",
        "class_tier",
        "hit_points",
        "mana_points",
    ),
    ElementType.talents: (
        "source_id",
        "query",
        "name",
        "target_class",
        "target_class_tier",
    ),
    ElementType.equipage: (
        "source_id",
        "query",
        "name",
        "category",
        "availability",
        "cost",
        "bulk",
    ),
    ElementType.skills: (
        "source_id",
        "query",
        "name",
        "attribute",
        "trained_only",
        "armour_check_penalty",
    ),
    ElementType.technicks: ("source_id", "query", "name"),
    ElementType.magick: (
        "source_id",
        "query",
        "name",
        "school",
        "mp_cost",
        "time",
        "target",
    ),
    ElementType.magick_schools: ("source_id", "query", "name"),
    ElementType.high_arcana: ("source_id", "query", "name"),
    ElementType.performances: ("source_id", "query", "name", "check"),
    ElementType.aeons: (
        "source_id",
        "query",
        "name",
        "category",
        "affinity",
        "idol_availability",
    ),
}

ELEMENT_SORT_FIELDS: dict[ElementType, tuple[str, ...]] = {
    ElementType.monsters: (
        "id",
        "name",
        "cr",
        "xp",
        "hp",
        "mp",
        "level",
        "size",
        "type",
        "alignment",
    ),
    ElementType.races: ("id", "name"),
    ElementType.classes: (
        "id",
        "name",
        "class_tier",
        "hit_points",
        "mana_points",
        "initiative",
    ),
    ElementType.talents: (
        "id",
        "name",
        "target_class",
        "target_class_tier",
    ),
    ElementType.equipage: (
        "id",
        "name",
        "category",
        "cost",
        "availability",
        "bulk",
    ),
    ElementType.skills: ("id", "name", "attribute", "trained_only"),
    ElementType.technicks: ("id", "name"),
    ElementType.magick: ("id", "name", "mp_cost", "school", "time", "target"),
    ElementType.magick_schools: ("id", "name"),
    ElementType.high_arcana: ("id", "name"),
    ElementType.performances: ("id", "name", "check"),
    ElementType.aeons: (
        "id",
        "name",
        "category",
        "affinity",
        "idol_availability",
    ),
}

__all__ = [
    "ALLOWED_SORT_ORDERS",
    "BOOL_FILTER_KEYS",
    "DEFAULT_QUERY_LIMIT",
    "DEFAULT_QUERY_OFFSET",
    "DEFAULT_SORT_BY",
    "DEFAULT_SORT_ORDER",
    "ELEMENT_ALLOWED_FILTERS",
    "ELEMENT_SORT_FIELDS",
    "ELEMENT_TYPE_ALIASES",
    "ElementType",
    "INT_FILTER_KEYS",
    "MAX_QUERY_LIMIT",
    "MIN_QUERY_LIMIT",
    "RESERVED_QUERY_PARAMS",
    "UUID_FILTER_KEYS",
]
