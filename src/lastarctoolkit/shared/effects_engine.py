"""Keyword-driven and rule-registered Technick & Talent effects framework.

Evaluates selected Technicks and Class Talents in two layers:
1. Explicit Rule Registry: deterministic handlers for core Last Arc technicks
   and talents with scaling, capacity, or conditional mechanics (e.g., HP Up,
   MP Up, Brawler I-III, Armour Training, Educated, Arcane Study, Skill Focus).
2. Keyword & Pattern Extractor: parses description/special text of any other
   selected Technick or Talent to extract passive stat modifiers (defences,
   HP, MP, Break Threshold, DR, speed, initiative die, skills, hero points,
   second wind, bulk limit, attack/damage rolls) and tag situational/conditional
   effects with stable `effect_id`s so players can toggle them live in combat.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any, Callable

# ---------------------------------------------------------------------------
# Keyword & Pattern Definitions
# ---------------------------------------------------------------------------

_CONDITIONAL_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bwhen\s+you\b", re.IGNORECASE), "conditional:when"),
    (re.compile(r"\bwhile\b", re.IGNORECASE), "conditional:while"),
    (re.compile(r"\bif\s+you\b", re.IGNORECASE), "conditional:if"),
    (
        re.compile(
            r"\bagainst\s+(?:a|an|any|the|poison|spells?|ranged|melee|attacks?|white|black|red|blue|green|dark|holy|fire|cold|electric)\b",
            re.IGNORECASE,
        ),
        "conditional:against",
    ),
    (re.compile(r"\bmade\s+to\s+cast\b", re.IGNORECASE), "conditional:spell_school"),
    (re.compile(r"\bon\s+your\s+turn\b", re.IGNORECASE), "conditional:turn"),
    (re.compile(r"\bonce\s+per\b", re.IGNORECASE), "conditional:once_per"),
    (re.compile(r"\byou\s+may\b", re.IGNORECASE), "conditional:optional"),
    (re.compile(r"\bchoose\s+to\b", re.IGNORECASE), "conditional:choice"),
    (
        re.compile(r"\bas\s+a\s+(?:standard|move|swift|full[- ]round)\s+action\b", re.IGNORECASE),
        "conditional:action",
    ),
    (re.compile(r"\bas\s+a\s+reaction\b", re.IGNORECASE), "conditional:reaction"),
    (re.compile(r"\bfor\s+\d+\s+round", re.IGNORECASE), "conditional:duration"),
    (re.compile(r"\buntil\s+the\s+end\s+of\b", re.IGNORECASE), "conditional:duration"),
    (re.compile(r"\bspend\s+\d+\s*(?:mp|hero\s+point)", re.IGNORECASE), "conditional:cost"),
]

_ALL_DEFENCES_RE = re.compile(
    r"([+-]?\d+)\s+(?:bonus\s+)?(?:to\s+)?(?:all|every)(?:\s+of)?(?:\s+your)?\s+defen[cs]es?",
    re.IGNORECASE,
)
_SPECIFIC_DEFENCE_RE = re.compile(
    r"([+-]?\d+)\s+(?:(?:deflection|dodge|armour|armor|insight|morale|untyped|permanent)\s+)?(?:bonus\s+)?(?:to\s+)?(?:your\s+)?(ref(?:lex)?|fort(?:itude)?|will)(?:\s+defen[cs]e)?",
    re.IGNORECASE,
)
_HP_SCALING_RE = re.compile(
    r"([+-]?\d+)\s*\+\s*(?:your\s+)?(?:character\s+)?level\s+(?:additional\s+|extra\s+|bonus\s+)?(?:max(?:imum)?\s+)?(?:hp|hit\s+points?)",
    re.IGNORECASE,
)
_HP_INCREASE_RE = re.compile(
    r"increases?\s+(?:your\s+)?max(?:imum)?\s+(?:hp|hit\s+points?)\s+by\s+([+-]?\d+)",
    re.IGNORECASE,
)
_HP_FLAT_RE = re.compile(
    r"(?:(?:gain|grants?|add[s]?)\s+(?:a\s+)?([+-]?\d+)\s+(?:additional\s+|extra\s+|bonus\s+)?(?:max(?:imum)?\s+)?(?:hp|hit\s+points?)|([+]\d+)\s+(?:additional\s+|extra\s+|bonus\s+|max(?:imum)?\s+)(?:hp|hit\s+points?))",
    re.IGNORECASE,
)
_MP_SCALING_RE = re.compile(
    r"([+-]?\d+)\s*\+\s*(?:your\s+)?(?:character\s+)?level\s+(?:additional\s+|extra\s+|bonus\s+)?(?:max(?:imum)?\s+)?(?:mp|mana\s+points?)",
    re.IGNORECASE,
)
_MP_INCREASE_RE = re.compile(
    r"increases?\s+(?:your\s+)?max(?:imum)?\s+(?:mp|mana\s+points?)\s+by\s+([+-]?\d+)",
    re.IGNORECASE,
)
_MP_FLAT_RE = re.compile(
    r"(?:(?:gain|grants?|add[s]?)\s+(?:a\s+)?([+-]?\d+)\s+(?:additional\s+|extra\s+|bonus\s+)?max(?:imum)?\s+(?:mp|mana\s+points?)|([+]\d+)\s+(?:additional\s+|extra\s+|bonus\s+)?max(?:imum)?\s+(?:mp|mana\s+points?))",
    re.IGNORECASE,
)
_MP_COST_OR_TEMP_RE = re.compile(
    r"\b(?:spend|costs?|lose[sd]?|reduces?|temporar(?:y|ily))\b",
    re.IGNORECASE,
)
_SUBCLAUSE_SPLIT_RE = re.compile(
    r"(?:\s*,\s*(?:and\s+)?|\s+(?:and|but)\s+)",
    re.IGNORECASE,
)
_BREAK_THRESHOLD_RE = re.compile(
    r"([+-]?\d+)\s+(?:bonus\s+)?(?:to\s+)?(?:your\s+)?break\s+threshold",
    re.IGNORECASE,
)
_DR_RE = re.compile(
    r"([+-]?\d+)\s+(?:bonus\s+)?(?:to\s+)?(?:your\s+)?(?:dr|damage\s+reduction)\b",
    re.IGNORECASE,
)
_IGNORE_DR_RE = re.compile(
    r"ignores?\s+\d+\s+(?:points?\s+of\s+)?(?:dr|damage\s+reduction)",
    re.IGNORECASE,
)
_SPEED_INCREASE_VAL_RE = re.compile(
    r"(?:increase[sd]?\s+(?:your\s+)?(?:base\s+|movement\s+)?speed\s+by\s+|(?:base\s+|movement\s+)?speed\s+(?:is\s+)?increase[sd]?\s+by\s+)([+-]?\d+)\s*squares?",
    re.IGNORECASE,
)
_IMMUNITY_RE = re.compile(
    r"(?:you\s+gain\s+immunity\s+to|become\s+immune\s+to)\s+(.+?)(?=(?:\s*,\s*|\s+)and\s+(?:you\s+)?(?:gain|gains|grant|grants|receive|receives|get|gets|have|has|are|become|becomes|can|may|increase|increases|add|adds|deal|deals|take|takes|suffer|suffers|recover|recovers|reduce|reduces|ignore|ignores|step|steps|improve|improves)\b|,\s*(?:you\s+)?(?:gain|gains|grant|grants|receive|receives|get|gets|have|has|are|become|becomes|can|may|increase|increases|add|adds)\b|[.;]|$)",
    re.IGNORECASE,
)
_RESISTANCE_RE = re.compile(
    r"you\s+gain\s+resistance\s+to\s+([^.;]+?)\s+damage",
    re.IGNORECASE,
)
_SENSE_RE = re.compile(
    r"you\s+gain\s+(Dark\s+Vision|Lifesense|Blindsense|Truespeech|hover)\b",
    re.IGNORECASE,
)
_SPEED_RE = re.compile(
    r"(?:increase[sd]?\s+(?:your\s+)?(?:base\s+|movement\s+)?speed\s+by\s+|([+-]?\d+)\s+squares?\s+(?:bonus\s+)?(?:to\s+)?(?:your\s+)?(?:base\s+|movement\s+)?speed|([+-]?\d+)\s+(?:to\s+)?(?:your\s+)?(?:base\s+|movement\s+)?speed)",
    re.IGNORECASE,
)
_INIT_STEP_RE = re.compile(
    r"(?:step\s+down|improve[sd]?|decrease[sd]?)\s+(?:your\s+)?initiative(?:\s+die)?(?:\s+by\s+(\d+))?",
    re.IGNORECASE,
)
_SECOND_WIND_RE = re.compile(
    r"(?:(\d+)\s+additional|([+-]?\d+)\s+extra|an\s+additional)\s+second\s+wind(?!\s+(?:heal(?:ing)?|recovery))",
    re.IGNORECASE,
)
_SECOND_WIND_HEAL_RE = re.compile(
    r"([+-]?\d+)\s+(?:additional\s+|extra\s+|bonus\s+)?(?:hp\s+)?(?:to\s+)?(?:your\s+)?second\s+wind\s+(?:heal(?:ing)?|recovery)",
    re.IGNORECASE,
)
_HERO_POINT_RE = re.compile(
    r"(?:(\d+)\s+additional|([+-]?\d+)\s+extra|an\s+additional)\s+hero\s+points?",
    re.IGNORECASE,
)
_BULK_LIMIT_RE = re.compile(
    r"([+-]?\d+)\s+(?:bonus\s+)?(?:to\s+)?(?:your\s+)?(?:bulk\s+limit|carrying\s+capacity)",
    re.IGNORECASE,
)
_MELEE_ATK_RE = re.compile(
    r"([+-]?\d+)\s+(?:bonus\s+)?(?:to|on)\s+(?:all\s+|any\s+)?melee\s+attack(?:\s+rolls?|s)?",
    re.IGNORECASE,
)
_RANGED_ATK_RE = re.compile(
    r"([+-]?\d+)\s+(?:bonus\s+)?(?:to|on)\s+(?:all\s+|any\s+)?ranged\s+attack(?:\s+rolls?|s)?",
    re.IGNORECASE,
)
_GENERAL_ATK_RE = re.compile(
    r"([+-]?\d+)\s+(?:bonus\s+)?(?:to|on)\s+(?:all\s+|any\s+)?(?<!melee\s)(?<!ranged\s)(?:weapon\s+)?attack\s+rolls?",
    re.IGNORECASE,
)
_MELEE_DMG_RE = re.compile(
    r"([+-]?\d+)\s+(?:bonus\s+)?(?:to|on)\s+(?:all\s+|any\s+)?melee\s+(?:weapon\s+)?damage(?:\s+rolls?)?",
    re.IGNORECASE,
)
_RANGED_DMG_RE = re.compile(
    r"([+-]?\d+)\s+(?:bonus\s+)?(?:to|on)\s+(?:all\s+|any\s+)?ranged\s+(?:weapon\s+)?damage(?:\s+rolls?)?",
    re.IGNORECASE,
)
_GENERAL_DMG_RE = re.compile(
    r"([+-]?\d+)\s+(?:bonus\s+)?(?:to|on)\s+(?:all\s+|any\s+)?(?<!melee\s)(?<!ranged\s)weapon\s+damage(?:\s+rolls?)?",
    re.IGNORECASE,
)
_SKILL_BONUS_RE = re.compile(
    r"([+-]?\d+)\s+(?:bonus\s+)?(?:to|on)\s+(?:all\s+)?([A-Za-z][A-Za-z0-9\s\-()/]{1,36}?)\s+(?:skill\s+)?checks?",
    re.IGNORECASE,
)
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\s*;\s*")
_WEAPON_CATEGORIES: frozenset[str] = frozenset(
    {
        "axes",
        "bludgeons",
        "knives",
        "polearms",
        "swords",
        "whips",
        "bows",
        "crossbows",
        "staves",
    }
)


def _normalize_name(name: str) -> str:
    return name.rstrip("*").strip().casefold()


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.strip().casefold()).strip("-")


def _short_hash(value: str) -> str:
    """Deterministic 32-bit FNV-1a hex hash (mirrored in frontend effects.ts)."""
    h = 0x811C9DC5
    for ch in value:
        h ^= ord(ch)
        h = (h * 0x01000193) & 0xFFFFFFFF
    return f"{h:08x}"


def _equipage_source_key(item: Mapping[str, Any]) -> str:
    """Return a stable catalog ID key or collision-safe legacy identity."""
    raw_id = item.get("id")
    if raw_id is not None and str(raw_id).strip() != "":
        return f"id-{raw_id}"
    name = str(item.get("name") or "").strip()
    category = str(item.get("category") or "").strip()
    return f"{_slug(name)}-{_short_hash(f'{category.casefold()}|{name.casefold()}')}"


def _equipage_item_key(item: Mapping[str, Any]) -> str:
    raw_id = item.get("id")
    if raw_id is not None and str(raw_id).strip() != "":
        return f"id:{raw_id}"
    name = str(item.get("name") or "").strip().casefold()
    category = str(item.get("category") or "").strip().casefold()
    return f"{category}:{name}"


def _signed(val: int) -> str:
    return f"+{val}" if val >= 0 else str(val)


def _grant_has_cost_or_temp(text: str, start: int, end: int) -> bool:
    """Return True if cost or temporary wording applies to the sub-clause containing [start, end)."""
    clause_start = 0
    for sep in _SUBCLAUSE_SPLIT_RE.finditer(text):
        if sep.start() >= start:
            subclause = text[clause_start : max(sep.start(), end)]
            return bool(_MP_COST_OR_TEMP_RE.search(subclause))
        clause_start = sep.end()
    return bool(_MP_COST_OR_TEMP_RE.search(text[clause_start:]))


def _split_immunity_list(raw: str) -> list[str]:
    """Split comma/and-separated immunity phrases while preserving 'except for' clauses."""
    cleaned = raw.strip().rstrip(".")
    if not cleaned:
        return []
    if re.search(r"\bexcept\s+for\b", cleaned, re.IGNORECASE):
        return [cleaned]
    parts = re.split(r"\s*,\s*(?:and\s+)?|\s+and\s+", cleaned, flags=re.IGNORECASE)
    return [p.strip() for p in parts if p.strip()]


def _make_effect(
    *,
    source_type: str,
    source_name: str,
    target: str,
    operation: str,
    value: int,
    origin: str,
    keywords: list[str],
    label: str,
    active: bool = True,
    toggleable: bool = False,
    skill_name: str | None = None,
    condition: str | None = None,
    source_key: str | None = None,
    source_item_key: str | None = None,
    weapon_scoped: bool = False,
) -> dict[str, Any]:
    id_source = source_key if source_key else _slug(source_name)
    skill_part = f":{_slug(skill_name)}" if skill_name else ""
    effect_id = f"{source_type}:{id_source}:{target}{skill_part}"
    return {
        "id": effect_id,
        "source_type": source_type,
        "source_name": source_name,
        "source_item_key": source_item_key,
        "weapon_scoped": weapon_scoped,
        "target": target,
        "operation": operation,
        "value": value,
        "skill_name": skill_name,
        "condition": condition,
        "active": active,
        "toggleable": toggleable,
        "origin": origin,
        "keywords": keywords,
        "label": label,
    }


# ---------------------------------------------------------------------------
# Layer 1: Explicit Rule Registry
# ---------------------------------------------------------------------------

RuleHandler = Callable[[dict[str, Any], str, int], list[dict[str, Any]]]


def _rule_hp_up(ctx: dict[str, Any], name: str, count: int) -> list[dict[str, Any]]:
    level = int(ctx["level"])
    bonus = count * (5 + level)
    return [
        _make_effect(
            source_type="technick",
            source_name=name,
            target="hp",
            operation="add",
            value=bonus,
            origin="rule_registry",
            keywords=["hp", "scaling_level"],
            label=f"+{bonus} Max HP",
        )
    ]


def _rule_mp_up(ctx: dict[str, Any], name: str, count: int) -> list[dict[str, Any]]:
    level = int(ctx["level"])
    bonus = count * (5 + level)
    return [
        _make_effect(
            source_type="technick",
            source_name=name,
            target="mp",
            operation="add",
            value=bonus,
            origin="rule_registry",
            keywords=["mp", "scaling_level"],
            label=f"+{bonus} Max MP",
        )
    ]


def _rule_defence_up(ctx: dict[str, Any], name: str, count: int) -> list[dict[str, Any]]:
    return [
        _make_effect(
            source_type="technick",
            source_name=name,
            target="all_defences",
            operation="add",
            value=count,
            origin="rule_registry",
            keywords=["defence:all", "defence:ref", "defence:fort", "defence:will"],
            label=f"+{count} All Defences",
        )
    ]


def _rule_threshold_up(ctx: dict[str, Any], name: str, count: int) -> list[dict[str, Any]]:
    bonus = count * 5
    return [
        _make_effect(
            source_type="technick",
            source_name=name,
            target="break_threshold",
            operation="add",
            value=bonus,
            origin="rule_registry",
            keywords=["break_threshold"],
            label=f"+{bonus} Break Threshold",
        )
    ]


def _rule_improved_initiative(ctx: dict[str, Any], name: str, count: int) -> list[dict[str, Any]]:
    return [
        _make_effect(
            source_type="technick",
            source_name=name,
            target="init_die_steps",
            operation="step_down",
            value=count,
            origin="rule_registry",
            keywords=["initiative"],
            label=f"Init Die -{count} step{'s' if count != 1 else ''}",
        )
    ]


def _rule_heroic(ctx: dict[str, Any], name: str, count: int) -> list[dict[str, Any]]:
    return [
        _make_effect(
            source_type="technick",
            source_name=name,
            target="hero_points",
            operation="add",
            value=1,
            origin="rule_registry",
            keywords=["hero_points"],
            label="+1 Daily Hero Point",
        )
    ]


def _rule_extra_second_wind(ctx: dict[str, Any], name: str, count: int) -> list[dict[str, Any]]:
    return [
        _make_effect(
            source_type="technick",
            source_name=name,
            target="second_wind_uses",
            operation="add",
            value=count,
            origin="rule_registry",
            keywords=["second_wind"],
            label=f"+{count} Second Wind use{'s' if count != 1 else ''}",
        )
    ]


def _rule_skill_training(ctx: dict[str, Any], name: str, count: int) -> list[dict[str, Any]]:
    return [
        _make_effect(
            source_type="technick",
            source_name=name,
            target="skill_slots",
            operation="add",
            value=count,
            origin="rule_registry",
            keywords=["skill_slots"],
            label=f"+{count} Trained Skill slot{'s' if count != 1 else ''}",
        )
    ]


def _rule_skill_focus(ctx: dict[str, Any], name: str, count: int) -> list[dict[str, Any]]:
    return [
        _make_effect(
            source_type="technick",
            source_name=name,
            target="skill_focus_slots",
            operation="add",
            value=count,
            origin="rule_registry",
            keywords=["skill_focus"],
            label=f"+{count} Skill Focus (+5)",
        )
    ]


def _rule_arcane_study(ctx: dict[str, Any], name: str, count: int) -> list[dict[str, Any]]:
    int_mod = int(ctx.get("int_mod", 0))
    slots = count * max(1, 1 + int_mod)
    return [
        _make_effect(
            source_type="technick",
            source_name=name,
            target="spell_slots",
            operation="add",
            value=slots,
            origin="rule_registry",
            keywords=["spellbook", "arcane_study"],
            label=f"+{slots} Known Spell{'s' if slots != 1 else ''}",
        )
    ]


def _rule_bardic_study(ctx: dict[str, Any], name: str, count: int) -> list[dict[str, Any]]:
    int_mod = int(ctx.get("int_mod", 0))
    slots = count * max(1, 1 + int_mod)
    return [
        _make_effect(
            source_type="technick",
            source_name=name,
            target="performance_slots",
            operation="add",
            value=slots,
            origin="rule_registry",
            keywords=["performances", "bardic_study"],
            label=f"+{slots} Performance{'s' if slots != 1 else ''}",
        )
    ]


def _rule_linguist(ctx: dict[str, Any], name: str, count: int) -> list[dict[str, Any]]:
    int_mod = int(ctx.get("int_mod", 0))
    slots = count * max(1, 1 + int_mod)
    return [
        _make_effect(
            source_type="technick",
            source_name=name,
            target="bonus_languages",
            operation="add",
            value=slots,
            origin="rule_registry",
            keywords=["languages", "linguist"],
            label=f"+{slots} Bonus Language{'s' if slots != 1 else ''}",
        )
    ]


def _rule_weapon_finesse(ctx: dict[str, Any], name: str, count: int) -> list[dict[str, Any]]:
    return [
        _make_effect(
            source_type="technick",
            source_name=name,
            target="weapon_finesse",
            operation="flag",
            value=1,
            origin="rule_registry",
            keywords=["weapon_finesse", "light_weapon", "agi_damage"],
            label="Use Agi for Light weapon damage",
        )
    ]


def _rule_agile_manoeuvres(ctx: dict[str, Any], name: str, count: int) -> list[dict[str, Any]]:
    return [
        _make_effect(
            source_type="technick",
            source_name=name,
            target="unarmed_agi",
            operation="flag",
            value=1,
            origin="rule_registry",
            keywords=["unarmed", "agi_substitution"],
            label="Use Agi for Unarmed checks",
        )
    ]


def _rule_brawler(tier: int) -> RuleHandler:
    def _handler(ctx: dict[str, Any], name: str, count: int) -> list[dict[str, Any]]:
        unarmed = bool(ctx.get("unarmed_without_shield"))
        highest_brawler = int(ctx.get("highest_brawler_tier", 0))
        is_active = unarmed and highest_brawler == tier
        return [
            _make_effect(
                source_type="technick",
                source_name=name,
                target="ref",
                operation="add",
                value=tier,
                active=is_active,
                toggleable=False,
                condition="when unarmed without a shield",
                origin="rule_registry",
                keywords=["defence:ref", "unarmed", "conditional"],
                label=f"+{tier} Ref (unarmed, no shield)",
            )
        ]

    return _handler


def _rule_armour_training(ctx: dict[str, Any], name: str, count: int) -> list[dict[str, Any]]:
    has_armour = bool(ctx.get("proficient_in_equipped_armour"))
    cat = str(ctx.get("equipped_armour_category") or "").casefold()
    has_slow_and_steady = bool(ctx.get("has_slow_and_steady"))
    applies = has_armour and (
        "light" in cat or ("heavy" in cat and has_slow_and_steady)
    )
    return [
        _make_effect(
            source_type="talent",
            source_name=name,
            target="armour_max_agi",
            operation="add",
            value=1,
            active=applies,
            toggleable=False,
            condition="when wearing proficient light armour",
            origin="rule_registry",
            keywords=["armour", "max_agi", "conditional"],
            label="+1 Armour Max Agi bonus",
        )
    ]


def _rule_advanced_armour_training(
    ctx: dict[str, Any], name: str, count: int
) -> list[dict[str, Any]]:
    has_armour = bool(ctx.get("proficient_in_equipped_armour"))
    cat = str(ctx.get("equipped_armour_category") or "").casefold()
    applies = has_armour and ("light" in cat or "heavy" in cat)
    return [
        _make_effect(
            source_type="talent",
            source_name=name,
            target="armour_ref",
            operation="add",
            value=1,
            active=applies,
            toggleable=False,
            condition="when wearing proficient light or heavy armour",
            origin="rule_registry",
            keywords=["armour", "defence:ref", "conditional"],
            label="+1 Ref (proficient armour)",
        ),
        _make_effect(
            source_type="talent",
            source_name=name,
            target="armour_dr",
            operation="add",
            value=2,
            active=applies,
            toggleable=False,
            condition="when wearing proficient light or heavy armour",
            origin="rule_registry",
            keywords=["armour", "dr", "conditional"],
            label="+2 DR (proficient armour)",
        ),
    ]


def _rule_educated(ctx: dict[str, Any], name: str, count: int) -> list[dict[str, Any]]:
    return [
        _make_effect(
            source_type="talent",
            source_name=name,
            target="untrained_lore",
            operation="flag",
            value=1,
            origin="rule_registry",
            keywords=["skill:Lore", "untrained_access"],
            label="Untrained Lore (+5 trained, +2 untrained)",
        )
    ]


def _rule_dead_shot(ctx: dict[str, Any], name: str, count: int) -> list[dict[str, Any]]:
    return [
        _make_effect(
            source_type="talent",
            source_name=name,
            target="dead_shot",
            operation="flag",
            value=1,
            origin="rule_registry",
            keywords=["ranged", "weapon_damage"],
            label="Use higher Agi/Str (min +1) for Ranged damage",
        )
    ]


TECHNICK_RULE_REGISTRY: dict[str, RuleHandler] = {
    "hp up": _rule_hp_up,
    "mp up": _rule_mp_up,
    "defence up": _rule_defence_up,
    "threshold up": _rule_threshold_up,
    "improved initiative": _rule_improved_initiative,
    "heroic": _rule_heroic,
    "extra second wind": _rule_extra_second_wind,
    "skill training": _rule_skill_training,
    "skill focus": _rule_skill_focus,
    "arcane study": _rule_arcane_study,
    "bardic study": _rule_bardic_study,
    "linguist": _rule_linguist,
    "weapon finesse": _rule_weapon_finesse,
    "agile manoeuvres": _rule_agile_manoeuvres,
    "brawler i": _rule_brawler(1),
    "brawler ii": _rule_brawler(2),
    "brawler iii": _rule_brawler(3),
}

TALENT_RULE_REGISTRY: dict[str, RuleHandler] = {
    "armour training": _rule_armour_training,
    "advanced armour training": _rule_advanced_armour_training,
    "educated": _rule_educated,
    "dead shot": _rule_dead_shot,
}


# ---------------------------------------------------------------------------
# Layer 2: Keyword & Pattern Extractor
# ---------------------------------------------------------------------------


def _detect_conditional_tags(text: str) -> list[str]:
    tags: list[str] = []
    for pattern, tag in _CONDITIONAL_PATTERNS:
        if pattern.search(text):
            tags.append(tag)
    return tags


def extract_effects_from_description(
    *,
    source_type: str,
    source_name: str,
    description: str,
    special: str = "",
    level: int = 1,
    count: int = 1,
    known_skill_names: Iterable[str] = (),
    source_key: str | None = None,
    source_item_key: str | None = None,
    is_weapon_source: bool = False,
) -> list[dict[str, Any]]:
    """Extract mechanical effects and keywords from free-text rule descriptions.

    Evaluates conditional status per sentence/clause so unconditional bonuses
    remain passive even when another sentence in the same entry is conditional.
    General weapon attack/damage clauses are evaluated independently of
    melee/ranged-specific clauses and combine additively in weapon summaries.
    """
    full_text = f"{description or ''} {special or ''}".strip()
    if not full_text:
        return []

    clauses = [c.strip() for c in _SENTENCE_SPLIT_RE.split(full_text) if c.strip()]
    effects: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_signatures: set[tuple[Any, ...]] = set()
    mult = max(1, count)
    skill_lookup = {s.casefold(): s for s in known_skill_names}

    def _add(eff: dict[str, Any]) -> None:
        base_id = eff["id"]
        kw_key = tuple(sorted(eff.get("keywords") or ()))
        sig = (
            base_id,
            eff.get("operation"),
            eff.get("value"),
            bool(eff.get("toggleable")),
            eff.get("condition") or "",
            bool(eff.get("weapon_scoped")),
            kw_key,
        )
        if sig in seen_signatures:
            return
        seen_signatures.add(sig)
        eff_id = base_id
        if eff_id in seen_ids:
            grant_repr = (
                f"{eff.get('operation')}|{eff.get('value')}|"
                f"{1 if eff.get('toggleable') else 0}|"
                f"{eff.get('condition') or ''}|"
                f"{1 if eff.get('weapon_scoped') else 0}|"
                f"{','.join(kw_key)}"
            )
            eff_id = f"{base_id}:{_short_hash(grant_repr)}"
            eff = {**eff, "id": eff_id}
        seen_ids.add(eff_id)
        effects.append(eff)

    for text in clauses:
        conditional_tags = _detect_conditional_tags(text)
        is_conditional = len(conditional_tags) > 0
        condition_note = "situational / conditional effect" if is_conditional else None
        active = not is_conditional
        toggleable = is_conditional

        def _kw(*base: str) -> list[str]:
            return [*base, *conditional_tags] if is_conditional else list(base)

        # 1. All defences / specific defences
        all_def_match = _ALL_DEFENCES_RE.search(text)
        if all_def_match:
            val = int(all_def_match.group(1)) * mult
            _add(
                _make_effect(
                    source_type=source_type,
                    source_name=source_name,
                    source_key=source_key,
                    source_item_key=source_item_key,
                    target="all_defences",
                    operation="add",
                    value=val,
                    active=active,
                    toggleable=toggleable,
                    condition=condition_note,
                    origin="keyword_extractor",
                    keywords=_kw(
                        "defence:all", "defence:ref", "defence:fort", "defence:will"
                    ),
                    label=f"{_signed(val)} All Defences",
                )
            )
        else:
            seen_defs: set[str] = set()
            for m in _SPECIFIC_DEFENCE_RE.finditer(text):
                val = int(m.group(1)) * mult
                raw_def = m.group(2).casefold()
                if raw_def.startswith("ref"):
                    target, short = "ref", "Ref"
                elif raw_def.startswith("fort"):
                    target, short = "fort", "Fort"
                else:
                    target, short = "will", "Will"
                if target in seen_defs:
                    continue
                seen_defs.add(target)
                _add(
                    _make_effect(
                        source_type=source_type,
                        source_name=source_name,
                        source_key=source_key,
                        source_item_key=source_item_key,
                        target=target,
                        operation="add",
                        value=val,
                        active=active,
                        toggleable=toggleable,
                        condition=condition_note,
                        origin="keyword_extractor",
                        keywords=_kw(f"defence:{target}"),
                        label=f"{_signed(val)} {short}",
                    )
                )

        # 2. HP (scaling, increase phrasing, or explicit flat grant)
        hp_scale = _HP_SCALING_RE.search(text)
        hp_inc = _HP_INCREASE_RE.search(text) if not hp_scale else None
        if hp_scale:
            val = (int(hp_scale.group(1)) + level) * mult
            _add(
                _make_effect(
                    source_type=source_type,
                    source_name=source_name,
                    source_key=source_key,
                    source_item_key=source_item_key,
                    target="hp",
                    operation="add",
                    value=val,
                    active=active,
                    toggleable=toggleable,
                    condition=condition_note,
                    origin="keyword_extractor",
                    keywords=_kw("hp", "scaling_level"),
                    label=f"{_signed(val)} Max HP",
                )
            )
        elif hp_inc:
            val = int(hp_inc.group(1)) * mult
            _add(
                _make_effect(
                    source_type=source_type,
                    source_name=source_name,
                    source_key=source_key,
                    source_item_key=source_item_key,
                    target="hp",
                    operation="add",
                    value=val,
                    active=active,
                    toggleable=toggleable,
                    condition=condition_note,
                    origin="keyword_extractor",
                    keywords=_kw("hp"),
                    label=f"{_signed(val)} Max HP",
                )
            )
        elif not _MP_COST_OR_TEMP_RE.search(text):
            hp_flat = _HP_FLAT_RE.search(text)
            if hp_flat:
                raw_val = hp_flat.group(1) or hp_flat.group(2)
                if raw_val is not None:
                    val = int(raw_val) * mult
                    _add(
                        _make_effect(
                            source_type=source_type,
                            source_name=source_name,
                            source_key=source_key,
                            source_item_key=source_item_key,
                            target="hp",
                            operation="add",
                            value=val,
                            active=active,
                            toggleable=toggleable,
                            condition=condition_note,
                            origin="keyword_extractor",
                            keywords=_kw("hp"),
                            label=f"{_signed(val)} Max HP",
                        )
                    )

        # 3. MP (scaling, increase phrasing, or explicit Max MP grant — never MP costs)
        mp_scale = _MP_SCALING_RE.search(text)
        mp_inc = _MP_INCREASE_RE.search(text) if not mp_scale else None
        if mp_scale:
            val = (int(mp_scale.group(1)) + level) * mult
            _add(
                _make_effect(
                    source_type=source_type,
                    source_name=source_name,
                    source_key=source_key,
                    source_item_key=source_item_key,
                    target="mp",
                    operation="add",
                    value=val,
                    active=active,
                    toggleable=toggleable,
                    condition=condition_note,
                    origin="keyword_extractor",
                    keywords=_kw("mp", "scaling_level"),
                    label=f"{_signed(val)} Max MP",
                )
            )
        elif mp_inc:
            val = int(mp_inc.group(1)) * mult
            _add(
                _make_effect(
                    source_type=source_type,
                    source_name=source_name,
                    source_key=source_key,
                    source_item_key=source_item_key,
                    target="mp",
                    operation="add",
                    value=val,
                    active=active,
                    toggleable=toggleable,
                    condition=condition_note,
                    origin="keyword_extractor",
                    keywords=_kw("mp"),
                    label=f"{_signed(val)} Max MP",
                )
            )
        else:
            mp_flat = _MP_FLAT_RE.search(text)
            if mp_flat and not _grant_has_cost_or_temp(
                text, mp_flat.start(), mp_flat.end()
            ):
                raw_val = mp_flat.group(1) or mp_flat.group(2)
                if raw_val is not None:
                    val = int(raw_val) * mult
                    _add(
                        _make_effect(
                            source_type=source_type,
                            source_name=source_name,
                            source_key=source_key,
                            source_item_key=source_item_key,
                            target="mp",
                            operation="add",
                            value=val,
                            active=active,
                            toggleable=toggleable,
                            condition=condition_note,
                            origin="keyword_extractor",
                            keywords=_kw("mp"),
                            label=f"{_signed(val)} Max MP",
                        )
                    )

        # 4. Break Threshold
        bt_match = _BREAK_THRESHOLD_RE.search(text)
        if bt_match:
            val = int(bt_match.group(1)) * mult
            _add(
                _make_effect(
                    source_type=source_type,
                    source_name=source_name,
                    source_key=source_key,
                    source_item_key=source_item_key,
                    target="break_threshold",
                    operation="add",
                    value=val,
                    active=active,
                    toggleable=toggleable,
                    condition=condition_note,
                    origin="keyword_extractor",
                    keywords=_kw("break_threshold"),
                    label=f"{_signed(val)} Break Threshold",
                )
            )

        # 5. Damage Reduction (DR)
        dr_match = _DR_RE.search(text)
        if dr_match and not _IGNORE_DR_RE.search(text):
            val = int(dr_match.group(1)) * mult
            _add(
                _make_effect(
                    source_type=source_type,
                    source_name=source_name,
                    source_key=source_key,
                    source_item_key=source_item_key,
                    target="dr",
                    operation="add",
                    value=val,
                    active=active,
                    toggleable=toggleable,
                    condition=condition_note,
                    origin="keyword_extractor",
                    keywords=_kw("dr"),
                    label=f"{_signed(val)} DR",
                )
            )

        # 6. Speed
        spd_inc = _SPEED_INCREASE_VAL_RE.search(text)
        spd_val: int | None = None
        if spd_inc:
            spd_val = int(spd_inc.group(1)) * mult
        else:
            spd_m = _SPEED_RE.search(text)
            if spd_m:
                raw_v = spd_m.group(1) or spd_m.group(2)
                if raw_v is not None:
                    spd_val = int(raw_v) * mult
        if spd_val is not None and spd_val != 0:
            _add(
                _make_effect(
                    source_type=source_type,
                    source_name=source_name,
                    source_key=source_key,
                    source_item_key=source_item_key,
                    target="speed",
                    operation="add",
                    value=spd_val,
                    active=active,
                    toggleable=toggleable,
                    condition=condition_note,
                    origin="keyword_extractor",
                    keywords=_kw("speed"),
                    label=f"{_signed(spd_val)} sq Speed",
                )
            )

        # 7. Initiative die step down
        init_m = _INIT_STEP_RE.search(text)
        if init_m:
            steps = int(init_m.group(1) or 1) * mult
            _add(
                _make_effect(
                    source_type=source_type,
                    source_name=source_name,
                    source_key=source_key,
                    source_item_key=source_item_key,
                    target="init_die_steps",
                    operation="step_down",
                    value=steps,
                    active=active,
                    toggleable=toggleable,
                    condition=condition_note,
                    origin="keyword_extractor",
                    keywords=_kw("initiative"),
                    label=f"Init Die -{steps} step{'s' if steps != 1 else ''}",
                )
            )

        # 8. Second Wind uses/heal, Hero Points, Bulk Limit
        sw_m = _SECOND_WIND_RE.search(text)
        if sw_m:
            sw_val = int(sw_m.group(1) or sw_m.group(2) or 1) * mult
            _add(
                _make_effect(
                    source_type=source_type,
                    source_name=source_name,
                    source_key=source_key,
                    source_item_key=source_item_key,
                    target="second_wind_uses",
                    operation="add",
                    value=sw_val,
                    active=active,
                    toggleable=toggleable,
                    condition=condition_note,
                    origin="keyword_extractor",
                    keywords=_kw("second_wind"),
                    label=f"{_signed(sw_val)} Second Wind",
                )
            )

        sw_heal_m = _SECOND_WIND_HEAL_RE.search(text)
        if sw_heal_m:
            swh_val = int(sw_heal_m.group(1)) * mult
            _add(
                _make_effect(
                    source_type=source_type,
                    source_name=source_name,
                    source_key=source_key,
                    source_item_key=source_item_key,
                    target="second_wind_heal",
                    operation="add",
                    value=swh_val,
                    active=active,
                    toggleable=toggleable,
                    condition=condition_note,
                    origin="keyword_extractor",
                    keywords=_kw("second_wind", "healing"),
                    label=f"{_signed(swh_val)} Second Wind Heal",
                )
            )

        hp_pt_m = _HERO_POINT_RE.search(text)
        if hp_pt_m:
            hpt_val = int(hp_pt_m.group(1) or hp_pt_m.group(2) or 1) * mult
            _add(
                _make_effect(
                    source_type=source_type,
                    source_name=source_name,
                    source_key=source_key,
                    source_item_key=source_item_key,
                    target="hero_points",
                    operation="add",
                    value=hpt_val,
                    active=active,
                    toggleable=toggleable,
                    condition=condition_note,
                    origin="keyword_extractor",
                    keywords=_kw("hero_points"),
                    label=f"{_signed(hpt_val)} Hero Point{'s' if abs(hpt_val) != 1 else ''}",
                )
            )

        bulk_m = _BULK_LIMIT_RE.search(text)
        if bulk_m:
            bulk_val = int(bulk_m.group(1)) * mult
            _add(
                _make_effect(
                    source_type=source_type,
                    source_name=source_name,
                    source_key=source_key,
                    source_item_key=source_item_key,
                    target="bulk_limit",
                    operation="add",
                    value=bulk_val,
                    active=active,
                    toggleable=toggleable,
                    condition=condition_note,
                    origin="keyword_extractor",
                    keywords=_kw("bulk_limit"),
                    label=f"{_signed(bulk_val)} Bulk Limit",
                )
            )

        # 9. Combat Attack & Damage Rolls (general and specific evaluated independently & combine)
        m_atk = _MELEE_ATK_RE.search(text)
        if m_atk:
            val = int(m_atk.group(1)) * mult
            _add(
                _make_effect(
                    source_type=source_type,
                    source_name=source_name,
                    source_key=source_key,
                    source_item_key=source_item_key,
                    weapon_scoped=is_weapon_source,
                    target="melee_attack",
                    operation="add",
                    value=val,
                    active=active,
                    toggleable=toggleable,
                    condition=condition_note,
                    origin="keyword_extractor",
                    keywords=_kw("attack", "melee"),
                    label=f"{_signed(val)} Melee Atk",
                )
            )
        r_atk = _RANGED_ATK_RE.search(text)
        if r_atk:
            val = int(r_atk.group(1)) * mult
            _add(
                _make_effect(
                    source_type=source_type,
                    source_name=source_name,
                    source_key=source_key,
                    source_item_key=source_item_key,
                    weapon_scoped=is_weapon_source,
                    target="ranged_attack",
                    operation="add",
                    value=val,
                    active=active,
                    toggleable=toggleable,
                    condition=condition_note,
                    origin="keyword_extractor",
                    keywords=_kw("attack", "ranged"),
                    label=f"{_signed(val)} Ranged Atk",
                )
            )
        g_atk = _GENERAL_ATK_RE.search(text)
        if g_atk:
            val = int(g_atk.group(1)) * mult
            _add(
                _make_effect(
                    source_type=source_type,
                    source_name=source_name,
                    source_key=source_key,
                    source_item_key=source_item_key,
                    weapon_scoped=is_weapon_source,
                    target="attack",
                    operation="add",
                    value=val,
                    active=active,
                    toggleable=toggleable,
                    condition=condition_note,
                    origin="keyword_extractor",
                    keywords=_kw("attack"),
                    label=f"{_signed(val)} Attack",
                )
            )

        m_dmg = _MELEE_DMG_RE.search(text)
        if m_dmg:
            val = int(m_dmg.group(1)) * mult
            _add(
                _make_effect(
                    source_type=source_type,
                    source_name=source_name,
                    source_key=source_key,
                    source_item_key=source_item_key,
                    weapon_scoped=is_weapon_source,
                    target="melee_damage",
                    operation="add",
                    value=val,
                    active=active,
                    toggleable=toggleable,
                    condition=condition_note,
                    origin="keyword_extractor",
                    keywords=_kw("damage", "melee"),
                    label=f"{_signed(val)} Melee Dmg",
                )
            )
        r_dmg = _RANGED_DMG_RE.search(text)
        if r_dmg:
            val = int(r_dmg.group(1)) * mult
            _add(
                _make_effect(
                    source_type=source_type,
                    source_name=source_name,
                    source_key=source_key,
                    source_item_key=source_item_key,
                    weapon_scoped=is_weapon_source,
                    target="ranged_damage",
                    operation="add",
                    value=val,
                    active=active,
                    toggleable=toggleable,
                    condition=condition_note,
                    origin="keyword_extractor",
                    keywords=_kw("damage", "ranged"),
                    label=f"{_signed(val)} Ranged Dmg",
                )
            )
        g_dmg = _GENERAL_DMG_RE.search(text)
        if g_dmg:
            val = int(g_dmg.group(1)) * mult
            _add(
                _make_effect(
                    source_type=source_type,
                    source_name=source_name,
                    source_key=source_key,
                    source_item_key=source_item_key,
                    weapon_scoped=is_weapon_source,
                    target="damage",
                    operation="add",
                    value=val,
                    active=active,
                    toggleable=toggleable,
                    condition=condition_note,
                    origin="keyword_extractor",
                    keywords=_kw("damage"),
                    label=f"{_signed(val)} Weapon Dmg",
                )
            )

        # 10. Skill check bonuses (matched against canonical skill names)
        for sm in _SKILL_BONUS_RE.finditer(text):
            val = int(sm.group(1)) * mult
            raw_skill = sm.group(2).strip()
            raw_low = raw_skill.casefold()
            matched_skill: str | None = None
            if raw_low in skill_lookup:
                matched_skill = skill_lookup[raw_low]
            else:
                parts = raw_low.split(None, 1)
                if len(parts) == 2 and parts[0] in {"lore", "perform"}:
                    paren_candidate = f"{parts[0]} ({parts[1]})"
                    if paren_candidate in skill_lookup:
                        matched_skill = skill_lookup[paren_candidate]
                if not matched_skill:
                    for k_low, canonical in skill_lookup.items():
                        if raw_low == k_low or (
                            raw_low in {"lore", "perform"} and k_low.startswith(raw_low)
                        ):
                            matched_skill = (
                                raw_skill.title()
                                if raw_low in {"lore", "perform"}
                                else canonical
                            )
                            break
            if matched_skill:
                _add(
                    _make_effect(
                        source_type=source_type,
                        source_name=source_name,
                        source_key=source_key,
                        source_item_key=source_item_key,
                        target="skill",
                        operation="add",
                        value=val,
                        skill_name=matched_skill,
                        active=active,
                        toggleable=toggleable,
                        condition=condition_note,
                        origin="keyword_extractor",
                        keywords=_kw(f"skill:{matched_skill}"),
                        label=f"{_signed(val)} {matched_skill}",
                    )
                )

        # 11. Immunities (full comma/and list), Resistances & Special Senses
        for imm in _IMMUNITY_RE.finditer(text):
            for imm_val in _split_immunity_list(imm.group(1)):
                _add(
                    _make_effect(
                        source_type=source_type,
                        source_name=source_name,
                        source_key=source_key,
                        source_item_key=source_item_key,
                        target="immunity",
                        operation="flag",
                        value=1,
                        skill_name=imm_val,
                        active=active,
                        toggleable=toggleable,
                        condition=condition_note,
                        origin="keyword_extractor",
                        keywords=_kw("immunity", f"immunity:{_slug(imm_val)}"),
                        label=f"Immune: {imm_val.title()}",
                    )
                )

        for res in _RESISTANCE_RE.finditer(text):
            res_val = res.group(1).strip().rstrip(".")
            if res_val:
                _add(
                    _make_effect(
                        source_type=source_type,
                        source_name=source_name,
                        source_key=source_key,
                        source_item_key=source_item_key,
                        target="resistance",
                        operation="flag",
                        value=1,
                        skill_name=res_val,
                        active=active,
                        toggleable=toggleable,
                        condition=condition_note,
                        origin="keyword_extractor",
                        keywords=_kw("resistance", f"resistance:{_slug(res_val)}"),
                        label=f"Resist: {res_val.title()}",
                    )
                )

        for sn in _SENSE_RE.finditer(text):
            sense_val = sn.group(1).strip()
            sense_label = sense_val.title() if sense_val.islower() else sense_val
            _add(
                _make_effect(
                    source_type=source_type,
                    source_name=source_name,
                    source_key=source_key,
                    source_item_key=source_item_key,
                    target="sense",
                    operation="flag",
                    value=1,
                    skill_name=sense_label,
                    active=active,
                    toggleable=toggleable,
                    condition=condition_note,
                    origin="keyword_extractor",
                    keywords=_kw("sense", f"sense:{_slug(sense_label)}"),
                    label=sense_label,
                )
            )

    return effects


def preview_entry_effects(
    *,
    source_type: str,
    name: str,
    description: str = "",
    special: str = "",
    level: int = 1,
    int_mod: int = 0,
    known_skill_names: Iterable[str] = (),
) -> list[dict[str, Any]]:
    """Preview the effects a Technick or Talent would grant before selection."""
    key = _normalize_name(name)
    display = name.rstrip("*").strip()
    ctx: dict[str, Any] = {
        "level": level,
        "int_mod": int_mod,
        "unarmed_without_shield": True,
        "highest_brawler_tier": 3 if key == "brawler iii" else 2 if key == "brawler ii" else 1,
        "proficient_in_equipped_armour": True,
        "equipped_armour_category": "light armour",
        "has_slow_and_steady": False,
    }
    if source_type == "technick" and key in TECHNICK_RULE_REGISTRY:
        return TECHNICK_RULE_REGISTRY[key](ctx, display, 1)
    if source_type == "talent" and key in TALENT_RULE_REGISTRY:
        return TALENT_RULE_REGISTRY[key](ctx, display, 1)
    return extract_effects_from_description(
        source_type=source_type,
        source_name=display,
        description=description,
        special=special,
        level=level,
        count=1,
        known_skill_names=known_skill_names,
    )


# ---------------------------------------------------------------------------
# Aggregator
# ---------------------------------------------------------------------------


def evaluate_technick_and_talent_effects(
    *,
    level: int,
    all_technicks: Iterable[str],
    selected_talents: Iterable[str],
    technicks_catalog: Iterable[Mapping[str, Any]] | None = None,
    talent_trees: Iterable[Mapping[str, Any]] | None = None,
    equipped_items: Iterable[Mapping[str, Any]] | None = None,
    known_skill_names: Iterable[str] = (),
    int_mod: int = 0,
    active_effect_ids: Iterable[str] = (),
    unarmed_without_shield: bool = False,
    proficient_in_equipped_armour: bool = False,
    equipped_armour_category: str = "",
    has_slow_and_steady: bool = False,
) -> dict[str, Any]:
    """Evaluate all selected technicks & talents and aggregate active totals."""
    active_id_set = {str(eid).strip() for eid in active_effect_ids if str(eid).strip()}

    tech_counts: dict[str, int] = {}
    tech_display_names: dict[str, str] = {}
    for raw in all_technicks:
        clean = str(raw).rstrip("*").strip()
        if not clean:
            continue
        key = clean.casefold()
        tech_counts[key] = tech_counts.get(key, 0) + 1
        tech_display_names.setdefault(key, clean)

    highest_brawler = 0
    if "brawler iii" in tech_counts:
        highest_brawler = 3
    elif "brawler ii" in tech_counts:
        highest_brawler = 2
    elif "brawler i" in tech_counts:
        highest_brawler = 1

    ctx: dict[str, Any] = {
        "level": level,
        "int_mod": int_mod,
        "unarmed_without_shield": unarmed_without_shield,
        "highest_brawler_tier": highest_brawler,
        "proficient_in_equipped_armour": proficient_in_equipped_armour,
        "equipped_armour_category": equipped_armour_category,
        "has_slow_and_steady": has_slow_and_steady,
    }

    tech_catalog_map: dict[str, Mapping[str, Any]] = {}
    for entry in technicks_catalog or []:
        if isinstance(entry, Mapping) and entry.get("name"):
            tech_catalog_map[_normalize_name(str(entry["name"]))] = entry

    talent_catalog_map: dict[str, Mapping[str, Any]] = {}
    for tree in talent_trees or []:
        if not isinstance(tree, Mapping):
            continue
        for t_entry in tree.get("talents") or []:
            if isinstance(t_entry, Mapping) and t_entry.get("name"):
                talent_catalog_map[_normalize_name(str(t_entry["name"]))] = t_entry

    effects: list[dict[str, Any]] = []

    # Evaluate Technicks (Layer 1 -> Layer 2 fallback)
    for key, count in tech_counts.items():
        display = tech_display_names[key]
        if key in TECHNICK_RULE_REGISTRY:
            effects.extend(TECHNICK_RULE_REGISTRY[key](ctx, display, count))
        else:
            cat_entry = tech_catalog_map.get(key)
            if cat_entry:
                effects.extend(
                    extract_effects_from_description(
                        source_type="technick",
                        source_name=display,
                        description=str(cat_entry.get("description") or ""),
                        special=str(cat_entry.get("special") or ""),
                        level=level,
                        count=count,
                        known_skill_names=known_skill_names,
                    )
                )

    # Evaluate Talents (Layer 1 -> Layer 2 fallback)
    seen_talents: set[str] = set()
    for raw_t in selected_talents:
        clean = str(raw_t).strip()
        if not clean:
            continue
        key = clean.casefold()
        if key in seen_talents:
            continue
        seen_talents.add(key)
        if key in TALENT_RULE_REGISTRY:
            effects.extend(TALENT_RULE_REGISTRY[key](ctx, clean, 1))
        else:
            t_entry = talent_catalog_map.get(key)
            if t_entry:
                effects.extend(
                    extract_effects_from_description(
                        source_type="talent",
                        source_name=clean,
                        description=str(t_entry.get("description") or ""),
                        level=level,
                        count=1,
                        known_skill_names=known_skill_names,
                    )
                )

    # Evaluate Equipped Equipage (Layer 2 keyword extraction on description + effect)
    seen_equipage: set[str] = set()
    for eq_item in equipped_items or []:
        if not isinstance(eq_item, Mapping) or not eq_item.get("equipped"):
            continue
        eq_name = str(eq_item.get("name") or "").strip()
        if not eq_name:
            continue
        eq_source_key = _equipage_source_key(eq_item)
        if eq_source_key in seen_equipage:
            continue
        seen_equipage.add(eq_source_key)
        eq_cat = str(eq_item.get("category") or "").strip().casefold()
        effects.extend(
            extract_effects_from_description(
                source_type="equipage",
                source_name=eq_name,
                description=str(eq_item.get("description") or ""),
                special=str(eq_item.get("effect") or ""),
                level=level,
                count=1,
                known_skill_names=known_skill_names,
                source_key=eq_source_key,
                source_item_key=_equipage_item_key(eq_item),
                is_weapon_source=eq_cat in _WEAPON_CATEGORIES,
            )
        )

    # Apply live player toggles for situational / conditional effects
    for eff in effects:
        if eff.get("toggleable") and eff["id"] in active_id_set:
            eff["active"] = True

    totals: dict[str, Any] = {
        "hp": 0,
        "mp": 0,
        "ref": 0,
        "fort": 0,
        "will": 0,
        "break_threshold": 0,
        "dr": 0,
        "speed": 0,
        "init_die_steps": 0,
        "hero_points": 0,
        "second_wind_uses": 0,
        "second_wind_heal": 0,
        "bulk_limit": 0,
        "skill_slots": 0,
        "skill_focus_slots": 0,
        "spell_slots": 0,
        "performance_slots": 0,
        "bonus_languages": 0,
        "armour_max_agi": 0,
        "armour_ref": 0,
        "armour_dr": 0,
        "attack": 0,
        "melee_attack": 0,
        "ranged_attack": 0,
        "damage": 0,
        "melee_damage": 0,
        "ranged_damage": 0,
        "skill_bonuses": {},
        "technick_skill_bonuses": {},
        "talent_skill_bonuses": {},
        "senses": [],
    }
    flags: dict[str, bool] = {
        "weapon_finesse": False,
        "unarmed_agi": False,
        "untrained_lore": False,
        "dead_shot": False,
        "heroic": False,
    }

    for eff in effects:
        if not eff.get("active"):
            continue
        target = eff["target"]
        val = int(eff.get("value") or 0)
        if target == "all_defences":
            totals["ref"] += val
            totals["fort"] += val
            totals["will"] += val
        elif target == "sense" and eff.get("skill_name"):
            s_label = str(eff["skill_name"])
            if s_label not in totals["senses"]:
                totals["senses"].append(s_label)
        elif target == "skill" and eff.get("skill_name"):
            s_key = str(eff["skill_name"]).casefold()
            totals["skill_bonuses"][s_key] = totals["skill_bonuses"].get(s_key, 0) + val
            if eff["source_type"] == "talent":
                totals["talent_skill_bonuses"][s_key] = (
                    totals["talent_skill_bonuses"].get(s_key, 0) + val
                )
            else:
                totals["technick_skill_bonuses"][s_key] = (
                    totals["technick_skill_bonuses"].get(s_key, 0) + val
                )
        elif target in totals and isinstance(totals[target], int):
            totals[target] += val
            if target == "hero_points" and val > 0:
                flags["heroic"] = True
        elif target in flags:
            flags[target] = True

    return {
        "effects": effects,
        "totals": totals,
        "flags": flags,
    }


__all__ = [
    "TALENT_RULE_REGISTRY",
    "TECHNICK_RULE_REGISTRY",
    "evaluate_technick_and_talent_effects",
    "extract_effects_from_description",
    "preview_entry_effects",
]
