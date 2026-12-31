"""Shared Last Arc character creation, progression, and sheet calculation rules."""

from __future__ import annotations

import random
import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from lastarctoolkit.shared.effects_engine import evaluate_technick_and_talent_effects

ATTRIBUTES: tuple[str, ...] = ("str", "vit", "agi", "int", "mnd", "chr")

ATTRIBUTE_NAMES: dict[str, str] = {
    "str": "Strength",
    "vit": "Vitality",
    "agi": "Agility",
    "int": "Intelligence",
    "mnd": "Mind",
    "chr": "Charisma",
}

ATTRIBUTE_ALIASES: dict[str, str] = {
    "str": "str",
    "strength": "str",
    "vit": "vit",
    "vitality": "vit",
    "agi": "agi",
    "agility": "agi",
    "int": "int",
    "intelligence": "int",
    "mnd": "mnd",
    "mind": "mnd",
    "chr": "chr",
    "cha": "chr",
    "charisma": "chr",
}

STANDARD_ARRAY: tuple[int, ...] = (16, 14, 12, 10, 10, 8)
POINT_BUY_BUDGET: int = 35
POINT_BUY_MIN_SCORE: int = 7
POINT_BUY_MAX_SCORE: int = 18
POINT_BUY_COSTS: dict[int, int] = {
    7: 0,
    8: 1,
    9: 2,
    10: 3,
    11: 4,
    12: 5,
    13: 6,
    14: 8,
    15: 10,
    16: 12,
    17: 15,
    18: 18,
}

ATTRIBUTE_INCREASE_LEVELS: tuple[int, ...] = (4, 8, 12, 16, 20)
DEFAULT_ATTRIBUTE_CAP: int = 20
MIN_CHARACTER_LEVEL: int = 1
MAX_BUILDER_LEVEL: int = 20

# Last Arc Character Advancement table (total cumulative XP required for each level)
LEVEL_XP_THRESHOLDS: dict[int, int] = {
    level: 1000 * level * (level - 1) // 2
    for level in range(MIN_CHARACTER_LEVEL, MAX_BUILDER_LEVEL + 1)
}


def xp_threshold_for_level(level: int) -> int:
    """Return the cumulative XP required to reach *level* (Last Arc advancement table)."""

    lv = max(MIN_CHARACTER_LEVEL, int(level))
    if lv in LEVEL_XP_THRESHOLDS:
        return LEVEL_XP_THRESHOLDS[lv]
    return 1000 * lv * (lv - 1) // 2


def calculate_starting_gold(class_starting_gold: int, level: int) -> int:
    """Return Starting Gold under Last Arc rules.

    At 1st level, characters receive their class's starting gold. Above 1st level,
    characters receive half their total XP for their current level plus their class's
    starting gold.
    """

    base_gold = max(0, int(class_starting_gold or 0))
    lv = max(MIN_CHARACTER_LEVEL, int(level or 1))
    xp_bonus_gold = xp_threshold_for_level(lv) // 2 if lv > 1 else 0
    return base_gold + xp_bonus_gold


def calculate_xp_progress(
    level: int,
    xp_current: Any = None,
) -> dict[str, Any]:
    """Compute XP progression, next level threshold, and level-up eligibility."""

    lv = max(MIN_CHARACTER_LEVEL, min(MAX_BUILDER_LEVEL, int(level or 1)))
    current_level_xp = xp_threshold_for_level(lv)
    is_max_level = lv >= MAX_BUILDER_LEVEL
    next_level = None if is_max_level else lv + 1
    next_level_xp = (
        None if next_level is None else xp_threshold_for_level(next_level)
    )

    if xp_current is None or isinstance(xp_current, bool) or xp_current == "":
        resolved_xp = current_level_xp
    else:
        try:
            resolved_xp = max(0, int(xp_current))
        except (TypeError, ValueError):
            resolved_xp = current_level_xp

    eligible_level = lv
    if not is_max_level:
        for candidate in range(lv + 1, MAX_BUILDER_LEVEL + 1):
            if resolved_xp >= xp_threshold_for_level(candidate):
                eligible_level = candidate
            else:
                break

    can_level_up = (
        next_level_xp is not None and resolved_xp >= next_level_xp
    )
    levels_available = max(0, eligible_level - lv)
    xp_to_next_level = (
        0 if next_level_xp is None else max(0, next_level_xp - resolved_xp)
    )

    if next_level_xp is None:
        progress_percent = 100
    else:
        level_span = max(1, next_level_xp - current_level_xp)
        earned_in_level = max(0, resolved_xp - current_level_xp)
        progress_percent = min(
            100, round((earned_in_level / level_span) * 100)
        )

    return {
        "xp_current": resolved_xp,
        "current_level_xp": current_level_xp,
        "next_level": next_level,
        "next_level_xp": next_level_xp,
        "xp_to_next_level": xp_to_next_level,
        "progress_percent": progress_percent,
        "can_level_up": can_level_up,
        "eligible_level": eligible_level,
        "levels_available": levels_available,
        "is_max_level": is_max_level,
    }

INIT_DIE_STEPS: tuple[int, ...] = (3, 4, 6, 8, 10, 12)

SIZE_RANKS: dict[str, int] = {
    "fine": 0,
    "diminutive": 1,
    "tiny": 2,
    "small": 3,
    "medium": 4,
    "large": 5,
    "huge": 6,
    "gargantuan": 7,
    "colossal": 8,
}

OVERSIZED_STR_ONE_HANDED_THRESHOLD = 15
SHIELD_STR_ONE_HANDED_THRESHOLD = OVERSIZED_STR_ONE_HANDED_THRESHOLD
SHIELD_NON_PROFICIENT_CHECK_PENALTY = -5
SHIELD_PROFICIENT_CUMULATIVE_PENALTY = -5
SHIELD_NON_PROFICIENT_CUMULATIVE_PENALTY = -10
DUAL_WIELD_BASE_PENALTY = -10
DUAL_WIELD_TIER_PENALTIES: dict[int, int] = {
    0: -10,
    1: -5,
    2: -2,
    3: 0,
}

MELEE_WEAPON_CATEGORIES: frozenset[str] = frozenset(
    {"axes", "bludgeons", "knives", "polearms", "swords", "whips"}
)
RANGED_WEAPON_CATEGORIES: frozenset[str] = frozenset({"bows", "crossbows"})
WEAPON_CATEGORIES: frozenset[str] = (
    MELEE_WEAPON_CATEGORIES | RANGED_WEAPON_CATEGORIES | frozenset({"staves"})
)

LORE_SUBSKILLS: tuple[str, ...] = (
    "Lore (Arcane)",
    "Lore (Mystic)",
    "Lore (Occult)",
    "Lore (Social)",
    "Lore (Terrestrial)",
)

PERFORM_SUBSKILLS: tuple[str, ...] = (
    "Perform (Dance)",
    "Perform (Instrument)",
    "Perform (Oratory)",
)

CANONICAL_SKILLS: tuple[dict[str, Any], ...] = (
    {
        "name": "1-Handed",
        "attribute": "Str",
        "trained_only": False,
        "armour_check_penalty": True,
        "description": "Attack with one-handed melee weapons.",
    },
    {
        "name": "2-Handed",
        "attribute": "Str",
        "trained_only": False,
        "armour_check_penalty": True,
        "description": "Attack with two-handed melee weapons.",
    },
    {
        "name": "Acrobatics",
        "attribute": "Agi",
        "trained_only": False,
        "armour_check_penalty": True,
        "description": "Keep balance, tumble, juke past enemies, and reduce falling damage.",
    },
    {
        "name": "Alchemy",
        "attribute": "Int",
        "trained_only": True,
        "armour_check_penalty": True,
        "description": "Brew potions, poisons, scrolls, mystic armour, and alchemical items.",
    },
    {
        "name": "Athletics",
        "attribute": "Str",
        "trained_only": False,
        "armour_check_penalty": True,
        "description": "Climb, jump, swim, and perform feats of physical exertion.",
    },
    {
        "name": "Deception",
        "attribute": "Chr",
        "trained_only": False,
        "armour_check_penalty": False,
        "description": "Bluff, disguise, feint in combat, and mislead others.",
    },
    {
        "name": "Disable",
        "attribute": "Agi",
        "trained_only": True,
        "armour_check_penalty": True,
        "description": "Pick locks, disarm traps, and sabotage mechanical devices.",
    },
    {
        "name": "Light Weapon",
        "attribute": "Agi",
        "trained_only": False,
        "armour_check_penalty": True,
        "description": "Attack with knives and light finesse weapons.",
    },
    {
        "name": "Lore (Arcane)",
        "attribute": "Int",
        "trained_only": True,
        "armour_check_penalty": False,
        "description": "Knowledge of aeons, elementals, magick traditions, dragons, and constructs.",
    },
    {
        "name": "Lore (Mystic)",
        "attribute": "Int",
        "trained_only": True,
        "armour_check_penalty": False,
        "description": "Knowledge of esoteric traditions, religious practices, celestials, and fae.",
    },
    {
        "name": "Lore (Occult)",
        "attribute": "Int",
        "trained_only": True,
        "armour_check_penalty": False,
        "description": "Knowledge of eldritch secrets, paranormal events, infernals, and undead.",
    },
    {
        "name": "Lore (Social)",
        "attribute": "Int",
        "trained_only": True,
        "armour_check_penalty": False,
        "description": "Knowledge of history, wars, nobility, laws, cultures, and traditions.",
    },
    {
        "name": "Lore (Terrestrial)",
        "attribute": "Int",
        "trained_only": True,
        "armour_check_penalty": False,
        "description": "Knowledge of geography, botany, beasts, beastkin, and giants.",
    },
    {
        "name": "Medicine",
        "attribute": "Mnd",
        "trained_only": True,
        "armour_check_penalty": False,
        "description": "Treat wounds, remove injuries, stabilize dying allies, and cure ailments.",
    },
    {
        "name": "Perception",
        "attribute": "Mnd",
        "trained_only": False,
        "armour_check_penalty": False,
        "description": "Notice fine details, spot hidden creatures, and detect ambushes.",
    },
    {
        "name": "Perform (Dance)",
        "attribute": "Chr",
        "trained_only": True,
        "armour_check_penalty": True,
        "description": "Execute bardic dances (secondary action, 6-square radius, line of sight).",
    },
    {
        "name": "Perform (Instrument)",
        "attribute": "Chr",
        "trained_only": True,
        "armour_check_penalty": True,
        "description": "Play musical instruments for bardic performances (primary action, 6-square radius).",
    },
    {
        "name": "Perform (Oratory)",
        "attribute": "Chr",
        "trained_only": True,
        "armour_check_penalty": True,
        "description": "Deliver inspiring speeches or verse (minor action, 4-square radius).",
    },
    {
        "name": "Persuasion",
        "attribute": "Chr",
        "trained_only": False,
        "armour_check_penalty": False,
        "description": "Negotiate, improve attitudes, gather information, and intimidate.",
    },
    {
        "name": "Pilot",
        "attribute": "Agi",
        "trained_only": False,
        "armour_check_penalty": True,
        "description": "Operate airships, naval vessels, and complex vehicles.",
    },
    {
        "name": "Ranged",
        "attribute": "Agi",
        "trained_only": False,
        "armour_check_penalty": True,
        "description": "Attack with bows, crossbows, and thrown ranged weapons.",
    },
    {
        "name": "Ride",
        "attribute": "Agi",
        "trained_only": False,
        "armour_check_penalty": True,
        "description": "Control mounts in travel and mounted combat.",
    },
    {
        "name": "Smithing",
        "attribute": "Int",
        "trained_only": True,
        "armour_check_penalty": True,
        "description": "Forge and repair weapons, armour, shields, and mechanical gear.",
    },
    {
        "name": "Spellcraft",
        "attribute": "Mnd",
        "trained_only": True,
        "armour_check_penalty": True,
        "description": "Cast magick spells, attack with staves, and identify magick.",
    },
    {
        "name": "Stealth",
        "attribute": "Agi",
        "trained_only": False,
        "armour_check_penalty": True,
        "description": "Hide, move silently, pick pockets, and perform sleight of hand.",
    },
    {
        "name": "Survival",
        "attribute": "Mnd",
        "trained_only": False,
        "armour_check_penalty": False,
        "description": "Track creatures, navigate the wilderness, and forage.",
    },
    {
        "name": "Unarmed",
        "attribute": "Str",
        "trained_only": False,
        "armour_check_penalty": True,
        "description": "Make unarmed strikes, grapples, and natural attacks.",
    },
)

_ADJ_PAIR_RE = re.compile(
    r"([+-]\s*\d+)\s*(Str|Strength|Vit|Vitality|Agi|Agility|Int|Intelligence|Mnd|Mind|Chr|Cha|Charisma)",
    re.IGNORECASE,
)
_CAP_PAIR_RE = re.compile(
    r"(Str|Strength|Vit|Vitality|Agi|Agility|Int|Intelligence|Mnd|Mind|Chr|Cha|Charisma)\s*(\d+)",
    re.IGNORECASE,
)
_SPEED_RE = re.compile(r"(\d+)\s*square", re.IGNORECASE)
_DIE_RE = re.compile(r"d\s*(\d+)", re.IGNORECASE)
_GOLD_RE = re.compile(r"([\d,]+)\s*gold", re.IGNORECASE)
_INT_RE = re.compile(r"[-+]?\d+")


def normalize_attribute_key(raw: str | None) -> str | None:
    """Return canonical 3-letter lowercase attribute key (`str`, `vit`, `agi`, `int`, `mnd`, `chr`)."""

    if not raw:
        return None
    cleaned = str(raw).strip().casefold()
    return ATTRIBUTE_ALIASES.get(cleaned)


def calculate_attribute_modifier(score: float | None) -> int:
    """Calculate a Last Arc attribute modifier from an attribute score (always rounding down).

    Matches the rulebook table:
    - 1 -> -5
    - 2..3 -> -4
    - 8..9 -> -1
    - 10..11 -> 0
    - 12..13 -> +1
    - 16..17 -> +3
    - 20..21 -> +5
    """

    if score is None:
        return 0
    val = max(1, int(score))
    return (val - 10) // 2


def roll_attribute_pairs(
    *,
    base_rolls: Sequence[int] | None = None,
    rng: Any = None,
) -> dict[str, Any]:
    """Generate 6 attribute scores using the Last Arc 2d6 balanced pair method.

    Roll 2d6 three times to generate 3 base numbers. For each base number `b`:
    - First score = `b + 6`
    - Second score = `19 - b`
    """

    roller = getattr(rng, "randint", random.randint)
    resolved_rolls: list[int] = []

    if base_rolls:
        for r in list(base_rolls)[:3]:
            resolved_rolls.append(min(12, max(2, int(r))))
    while len(resolved_rolls) < 3:
        d1 = int(roller(1, 6))
        d2 = int(roller(1, 6))
        resolved_rolls.append(d1 + d2)

    pairs: list[dict[str, int]] = []
    scores: list[int] = []
    for b in resolved_rolls:
        first = b + 6
        second = 19 - b
        pairs.append({"base": b, "first": first, "second": second})
        scores.extend((first, second))

    return {
        "base_rolls": resolved_rolls,
        "pairs": pairs,
        "scores": scores,
    }


def calculate_point_buy_cost(
    base_attributes: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """Calculate total points spent and remaining under the 35-point buy rule (scores 7..18)."""

    attrs = base_attributes or {}
    per_attr_cost: dict[str, int] = {}
    total_spent = 0
    valid_range = True

    for key in ATTRIBUTES:
        raw_val = attrs.get(key, 10)
        try:
            score = int(raw_val)
        except TypeError, ValueError:
            score = 10

        if score < POINT_BUY_MIN_SCORE or score > POINT_BUY_MAX_SCORE:
            valid_range = False
            clamped = min(POINT_BUY_MAX_SCORE, max(POINT_BUY_MIN_SCORE, score))
            cost = POINT_BUY_COSTS[clamped]
        else:
            cost = POINT_BUY_COSTS[score]

        per_attr_cost[key] = cost
        total_spent += cost

    remaining = POINT_BUY_BUDGET - total_spent
    return {
        "budget": POINT_BUY_BUDGET,
        "spent": total_spent,
        "remaining": remaining,
        "costs": per_attr_cost,
        "is_valid": valid_range and total_spent <= POINT_BUY_BUDGET,
    }


def validate_standard_array(
    base_attributes: Mapping[str, Any] | None,
) -> bool:
    """Return True if *base_attributes* is a permutation of `(16, 14, 12, 10, 10, 8)`."""

    if not base_attributes:
        return False
    values: list[int] = []
    for key in ATTRIBUTES:
        try:
            values.append(int(base_attributes.get(key, 0)))
        except TypeError, ValueError:
            return False
    return sorted(values, reverse=True) == list(STANDARD_ARRAY)


def parse_race_rules(race_dict: Mapping[str, Any] | None) -> dict[str, Any]:
    """Extract structured mechanical modifiers and traits from a serialized Race dict."""

    default_caps = {k: DEFAULT_ATTRIBUTE_CAP for k in ATTRIBUTES}
    if not race_dict:
        return {
            "name": None,
            "fixed_adjustments": {k: 0 for k in ATTRIBUTES},
            "flexible_adjustment": 0,
            "attribute_caps": default_caps,
            "size": "Medium",
            "base_speed": 6,
            "defence_bonuses": {"ref": 0, "fort": 0, "will": 0},
            "has_elven_heritage": False,
            "bonus_trained_skills": 0,
            "bonus_character_technicks": 0,
            "racial_class_skills": [],
            "skill_bonuses": {},
            "known_languages": ["Common"],
            "special_senses": "None",
            "traits": [],
        }

    metadata = race_dict.get("metadata")
    meta_dict = metadata if isinstance(metadata, Mapping) else {}
    raw_traits = race_dict.get("traits")
    traits_list = (
        [t for t in raw_traits if isinstance(t, Mapping)]
        if isinstance(raw_traits, Iterable)
        else []
    )

    # 1. Attribute adjustments
    fixed_adj = {k: 0 for k in ATTRIBUTES}
    flexible_adj = 0
    adj_text = str(meta_dict.get("attribute_adjustments") or "").strip()
    for match in _ADJ_PAIR_RE.finditer(adj_text):
        delta = int(match.group(1).replace(" ", ""))
        attr_key = normalize_attribute_key(match.group(2))
        if attr_key:
            fixed_adj[attr_key] = delta

    if not any(fixed_adj.values()) and (
        "any" in adj_text.casefold() or "one attribute" in adj_text.casefold()
    ):
        num_match = _INT_RE.search(adj_text)
        flexible_adj = int(num_match.group(0)) if num_match else 2

    # 2. Attribute caps
    caps = dict(default_caps)
    caps_text = str(meta_dict.get("attribute_caps") or "").strip()
    for match in _CAP_PAIR_RE.finditer(caps_text):
        attr_key = normalize_attribute_key(match.group(1))
        cap_val = int(match.group(2))
        if attr_key:
            caps[attr_key] = cap_val

    # 3. Size & Speed
    size = "Medium"
    if str(meta_dict.get("size") or "").strip().casefold() == "small":
        size = "Small"
    for trait in traits_list:
        t_name = str(trait.get("name") or "").strip().casefold()
        if "small size" in t_name:
            size = "Small"
        elif "medium size" in t_name:
            size = "Medium"

    speed_text = str(meta_dict.get("speed")
                     or meta_dict.get("movement") or "").strip()
    speed_match = _SPEED_RE.search(speed_text)
    if speed_match:
        base_speed = int(speed_match.group(1))
    else:
        base_speed = 4 if size == "Small" else 6

    # 4. Trait-based bonuses
    defence_bonuses = {"ref": 0, "fort": 0, "will": 0}
    has_elven_heritage = False
    bonus_trained_skills = 0
    bonus_character_technicks = 0
    racial_class_skills: list[str] = []
    skill_bonuses: dict[str, int] = {}
    known_languages: list[str] = []
    special_senses = str(meta_dict.get("vision") or "None").strip()

    for trait in traits_list:
        t_name = str(trait.get("name") or "").strip()
        t_key = t_name.casefold()
        t_desc = str(trait.get("description") or "").strip()
        t_desc_lower = t_desc.casefold()

        if t_key == "small size":
            defence_bonuses["ref"] += 1
            skill_bonuses["Stealth"] = skill_bonuses.get("Stealth", 0) + 5
        elif t_key == "hardy":
            defence_bonuses["ref"] += 1
            defence_bonuses["fort"] += 1
            defence_bonuses["will"] += 1
        elif t_key == "great fortitude":
            defence_bonuses["fort"] += 2
        elif t_key == "iron will":
            defence_bonuses["will"] += 2
        elif t_key == "lightning reflexes":
            defence_bonuses["ref"] += 2
        elif t_key == "thick hide":
            defence_bonuses["fort"] += 1
            defence_bonuses["ref"] += 1
        elif t_key == "elven heritage":
            has_elven_heritage = True
        elif t_key == "skilled":
            bonus_trained_skills += 1
        elif t_key == "versatile":
            if "technick" in t_desc_lower:
                bonus_character_technicks += 1
            elif "skill" in t_desc_lower:
                bonus_trained_skills += 1
            else:
                bonus_character_technicks += 1
        elif t_key == "special senses":
            if t_desc:
                special_senses = t_desc
        elif t_key in {"known languages", "known language", "languages"}:
            cleaned_lang = t_desc.rstrip(".")
            parts = re.split(r",|\band\b", cleaned_lang)
            for p in parts:
                lang = p.strip()
                if lang and lang not in known_languages:
                    known_languages.append(lang)

        # Check for "always treat <Skill> as a class skill"
        if (
            "deception as a class skill" in t_desc_lower
            and "Deception" not in racial_class_skills
        ):
            racial_class_skills.append("Deception")
        if (
            "survival as a class skill" in t_desc_lower
            and "Survival" not in racial_class_skills
        ):
            racial_class_skills.append("Survival")
        if (
            "pilot as a class skill" in t_desc_lower
            and "Pilot" not in racial_class_skills
        ):
            racial_class_skills.append("Pilot")
        if (
            "stealth as a class skill" in t_desc_lower
            and "Stealth" not in racial_class_skills
        ):
            racial_class_skills.append("Stealth")
        if (
            "acrobatics as a class skill" in t_desc_lower
            and "Acrobatics" not in racial_class_skills
        ):
            racial_class_skills.append("Acrobatics")

    if not known_languages:
        meta_langs = str(meta_dict.get("languages") or "").strip().rstrip(".")
        if meta_langs:
            for p in re.split(r",|\band\b", meta_langs):
                lang = p.strip()
                if lang and lang not in known_languages:
                    known_languages.append(lang)
    if not known_languages:
        known_languages = ["Common"]

    return {
        "name": race_dict.get("name"),
        "fixed_adjustments": fixed_adj,
        "flexible_adjustment": flexible_adj,
        "attribute_caps": caps,
        "size": size,
        "base_speed": base_speed,
        "defence_bonuses": defence_bonuses,
        "has_elven_heritage": has_elven_heritage,
        "bonus_trained_skills": bonus_trained_skills,
        "bonus_character_technicks": bonus_character_technicks,
        "racial_class_skills": racial_class_skills,
        "skill_bonuses": skill_bonuses,
        "known_languages": known_languages,
        "special_senses": special_senses,
        "traits": [
            {
                "name": str(t.get("name") or ""),
                "description": str(t.get("description") or ""),
            }
            for t in traits_list
        ],
    }


def _parse_base_and_per_level_stat(
    text: str,
    *,
    default_base: int,
    default_per_level: int,
    is_advanced: bool = False,
) -> tuple[int, int]:
    """Parse `(base_at_lv1, gain_per_level)` from class hit_points or mana_points prose."""

    if not text:
        return default_base, default_per_level

    plus_matches = re.findall(r"(\d+)\s*\+", text)
    if len(plus_matches) >= 2:
        return int(plus_matches[0]), int(plus_matches[1])
    if len(plus_matches) == 1:
        val = int(plus_matches[0])
        if is_advanced or "each level" in text.casefold():
            return val, val
        # Infer standard Last Arc per-level scaling when fixture only states 1st-level formula
        if val >= 30:
            return val, 6
        if val >= 24:
            return val, 5
        if val >= 18:
            return val, 4
        if val >= 12:
            return val, 3
        if val >= 6:
            return val, 2
        return val, default_per_level

    nums = [int(n) for n in re.findall(r"\b(\d+)\b", text) if int(n) > 1]
    if len(nums) >= 2:
        return nums[0], nums[1]
    if len(nums) == 1:
        if is_advanced or "each level" in text.casefold():
            return nums[0], nums[0]
        return nums[0], default_per_level
    return default_base, default_per_level


def _parse_class_defence_bonuses(text: str, class_name: str = "") -> dict[str, int]:
    """Parse `{'ref': int, 'fort': int, 'will': int}` from class defence_bonuses prose."""

    bonuses = {"ref": 0, "fort": 0, "will": 0}
    if text:
        for match in re.finditer(
            r"\+(\d+)\s*(?:(?:bonus\s+)?to\s+(?:their\s+)?)?(Ref|Reflex|Fort|Fortitude|Will)",
            text,
            re.IGNORECASE,
        ):
            val = int(match.group(1))
            kind = match.group(2).casefold()
            if kind.startswith("ref"):
                bonuses["ref"] = val
            elif kind.startswith("fort"):
                bonuses["fort"] = val
            elif kind.startswith("will"):
                bonuses["will"] = val

    if any(bonuses.values()):
        return bonuses

    # Fallback by canonical Last Arc base class name if fixture omitted defence_bonuses text
    c_key = class_name.strip().casefold()
    if c_key == "bard":
        return {"ref": 2, "fort": 0, "will": 1}
    if c_key == "ranger":
        return {"ref": 1, "fort": 2, "will": 0}
    if c_key == "rogue":
        return {"ref": 2, "fort": 1, "will": 0}
    if c_key == "warrior":
        return {"ref": 0, "fort": 2, "will": 1}
    if c_key == "initiate":
        return {"ref": 0, "fort": 1, "will": 2}
    if c_key == "mage":
        return {"ref": 1, "fort": 0, "will": 2}
    return bonuses


def expand_class_skill_names(raw_skills: Iterable[str]) -> list[str]:
    """Expand `'Lore (taken individually)'` and `'Perform (taken individually)'` into canonical skill names."""

    expanded: list[str] = []
    for raw in raw_skills:
        s_name = str(raw).strip()
        if not s_name:
            continue
        low = s_name.casefold()
        if low.startswith("lore"):
            for sub in LORE_SUBSKILLS:
                if sub not in expanded:
                    expanded.append(sub)
            if "Lore" not in expanded:
                expanded.append("Lore")
        elif low.startswith("perform"):
            for sub in PERFORM_SUBSKILLS:
                if sub not in expanded:
                    expanded.append(sub)
            if "Perform" not in expanded:
                expanded.append("Perform")
        else:
            if s_name not in expanded:
                expanded.append(s_name)
    return expanded


def parse_class_rules(class_dict: Mapping[str, Any] | None) -> dict[str, Any]:
    """Extract structured numeric and list rules from a serialized BaseClass dict."""

    if not class_dict:
        return {
            "name": None,
            "class_tier": "base",
            "max_level": MAX_BUILDER_LEVEL,
            "base_hp": 24,
            "hp_per_level": 5,
            "base_mp": 6,
            "mp_per_level": 2,
            "defence_bonuses": {"ref": 0, "fort": 0, "will": 0},
            "init_die": 8,
            "starting_gold": 750,
            "base_trained_skills": 4,
            "class_skills": [],
            "starting_technicks": [],
            "bonus_technicks": [],
            "talent_trees": [],
            "progression": [],
            "requirements": None,
            "class_features": [],
            "available_talent_trees": [],
        }

    class_name = str(class_dict.get("name") or "")
    raw_tier = str(class_dict.get("class_tier") or "base").strip().lower()
    class_tier = "advanced" if raw_tier == "advanced" else "base"
    is_advanced = class_tier == "advanced"
    hp_text = str(class_dict.get("hit_points") or "")
    mp_text = str(class_dict.get("mana_points") or "")
    def_text = str(class_dict.get("defence_bonuses") or "")
    init_text = str(class_dict.get("initiative") or "")
    gold_text = str(class_dict.get("starting_gold") or "")

    base_hp, hp_per_level = _parse_base_and_per_level_stat(
        hp_text, default_base=24, default_per_level=5, is_advanced=is_advanced
    )
    base_mp, mp_per_level = _parse_base_and_per_level_stat(
        mp_text, default_base=6, default_per_level=2, is_advanced=is_advanced
    )
    defence_bonuses = _parse_class_defence_bonuses(
        def_text, class_name=class_name)

    die_match = _DIE_RE.search(init_text)
    init_die = int(die_match.group(1)) if die_match else 8

    gold_match = _GOLD_RE.search(gold_text)
    if gold_match:
        starting_gold = int(gold_match.group(1).replace(",", ""))
    else:
        c_low = class_name.strip().casefold()
        if c_low == "warrior":
            starting_gold = 1000
        elif c_low in {"initiate", "mage"}:
            starting_gold = 500
        else:
            starting_gold = 750

    raw_class_skills = class_dict.get("class_skills")
    cs_dict = raw_class_skills if isinstance(raw_class_skills, Mapping) else {}
    trained_text = str(cs_dict.get("trained") or "")
    trained_match = re.search(r"(\d+)", trained_text)
    if trained_match:
        base_trained_skills = int(trained_match.group(1))
    else:
        c_low = class_name.strip().casefold()
        if c_low == "rogue":
            base_trained_skills = 8
        elif c_low in {"initiate", "mage"}:
            base_trained_skills = 4
        else:
            base_trained_skills = 6

    raw_skill_list = cs_dict.get("skills")
    skill_names = (
        [str(s) for s in raw_skill_list if str(s).strip()]
        if isinstance(raw_skill_list, Iterable)
        else []
    )
    expanded_skills = expand_class_skill_names(skill_names)

    raw_starting_techs = class_dict.get("starting_technicks") or []
    starting_technicks = [
        str(t).rstrip("*").strip() for t in raw_starting_techs if str(t).strip()
    ]

    raw_bonus_techs = class_dict.get("bonus_technicks") or []
    bonus_technicks = [
        str(t).rstrip("*").strip() for t in raw_bonus_techs if str(t).strip()
    ]

    progression = list(class_dict.get("progression") or [])
    max_level = 10 if is_advanced else MAX_BUILDER_LEVEL
    if is_advanced and progression:
        prog_levels = [
            int(p.get("level") or 0)
            for p in progression
            if isinstance(p, Mapping)
        ]
        if prog_levels:
            max_level = max(1, min(MAX_BUILDER_LEVEL, max(prog_levels)))

    raw_reqs = class_dict.get("requirements")
    requirements = dict(raw_reqs) if isinstance(raw_reqs, Mapping) else None
    raw_features = class_dict.get("class_features") or []
    class_features = [
        dict(f) for f in raw_features if isinstance(f, Mapping) and f.get("name")
    ]
    raw_avail_trees = class_dict.get("available_talent_trees") or []
    available_talent_trees = [
        str(t).strip() for t in raw_avail_trees if str(t).strip()
    ]

    return {
        "name": class_name,
        "class_tier": class_tier,
        "max_level": max_level,
        "base_hp": base_hp,
        "hp_per_level": hp_per_level,
        "base_mp": base_mp,
        "mp_per_level": mp_per_level,
        "defence_bonuses": defence_bonuses,
        "init_die": init_die,
        "starting_gold": starting_gold,
        "base_trained_skills": base_trained_skills,
        "class_skills": expanded_skills,
        "starting_technicks": starting_technicks,
        "bonus_technicks": bonus_technicks,
        "talent_trees": list(class_dict.get("talent_trees") or []),
        "progression": progression,
        "requirements": requirements,
        "class_features": class_features,
        "available_talent_trees": available_talent_trees,
    }


_WORD_TO_COUNT: dict[str, int] = {
    "a": 1,
    "an": 1,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "1": 1,
    "2": 2,
    "3": 3,
    "4": 4,
    "5": 5,
}

_ROMAN_TIER_ORDER: dict[str, int] = {
    "i": 1,
    "ii": 2,
    "iii": 3,
    "iv": 4,
    "v": 5,
}


def _normalize_prereq_text(value: str | None) -> str:
    """Normalize punctuation/whitespace and lowercase for prerequisite comparison."""

    text = str(value or "").replace("\u2019", "'").replace("\u2018", "'")
    return re.sub(r"\s+", " ", text).strip().casefold()


def _compact_prereq_key(value: str | None) -> str:
    """Return an alphanumeric-only lowercase key (e.g. 'Lore Master' == 'Loremaster')."""

    return re.sub(r"[^a-z0-9]+", "", _normalize_prereq_text(value))


def _extract_talent_tree_names(tree_part: str) -> list[str]:
    """Extract normalized talent tree names from prose like 'the Defender talent tree or Fighter talent tree'
    or 'the Fighter or Defender talent tree' or 'either the Charlatan, Footpad, or the Thief talent trees'."""

    cleaned_part = str(tree_part or "").strip().rstrip(".")
    if not cleaned_part:
        return []

    raw_chunks = re.split(r"[,;]|\b(?:or|and)\b", cleaned_part, flags=re.IGNORECASE)
    trees: list[str] = []
    for raw in raw_chunks:
        chunk = raw.strip()
        while chunk:
            next_chunk = re.sub(
                r"^(?:from|either|any|the|a|an|of)\s+",
                "",
                chunk,
                flags=re.IGNORECASE,
            ).strip()
            if next_chunk == chunk:
                break
            chunk = next_chunk
        chunk = re.sub(r"\s+talent\s+trees?$", "", chunk, flags=re.IGNORECASE).strip()
        chunk = _normalize_prereq_text(chunk)
        if chunk and chunk not in trees:
            trees.append(chunk)
    return trees


def _clean_requirement_display_label(raw_text: str) -> str:
    """Remove awkward leading conjunctions from parsed requirement entries for UI display."""

    cleaned = re.sub(r"^and\s+(?=either\b)", "", str(raw_text or "").strip(), flags=re.IGNORECASE)
    cleaned = cleaned.rstrip(".").strip()
    if cleaned.casefold().startswith("either "):
        cleaned = cleaned[0].upper() + cleaned[1:]
    return cleaned


def _skill_entry_matches(req_skill: str, trained_lows: set[str], trained_compacts: set[str]) -> bool:
    """Match a trained-skill requirement (supporting OR alternatives and '(any)' subskills)."""

    cleaned = re.sub(r"^(?:and\s+)?either\s+", "", str(req_skill or "").strip(), flags=re.IGNORECASE)
    cleaned = cleaned.rstrip(".").strip()
    if not cleaned:
        return True
    alternatives = [
        part.strip()
        for part in re.split(r"\bor\b", cleaned, flags=re.IGNORECASE)
        if part.strip()
    ]
    for alt in alternatives:
        alt_norm = _normalize_prereq_text(alt)
        alt_compact = _compact_prereq_key(alt)
        if alt_norm in trained_lows or (alt_compact and alt_compact in trained_compacts):
            return True
        any_sub = re.match(r"^(lore|perform)\s*\(\s*any\s*\)$", alt_norm)
        if any_sub:
            prefix = any_sub.group(1)
            if any(sk.startswith(prefix) for sk in trained_lows):
                return True
    return False


def _technick_entry_matches(
    req_token: str,
    active_tech_lows: set[str],
    active_tech_compacts: set[str],
    focused_skill_compacts: set[str] | None = None,
) -> bool:
    cleaned = re.sub(r"^(?:and\s+)?either\s+", "", req_token.strip(), flags=re.IGNORECASE)
    cleaned = cleaned.rstrip(".").strip()
    if not cleaned:
        return True
    # Split OR alternatives like "Dual Wield I or Pole Fighter"
    alternatives = [
        part.strip()
        for part in re.split(r"\bor\b", cleaned, flags=re.IGNORECASE)
        if part.strip()
    ]
    for alt in alternatives:
        alt_norm = _normalize_prereq_text(alt)
        alt_compact = _compact_prereq_key(alt)
        if alt_norm in active_tech_lows or (alt_compact and alt_compact in active_tech_compacts):
            return True

        # Specific Skill Focus requirement, e.g. "Skill Focus (persuasion)" or "Skill Focus (perform instrument)"
        sf_match = re.match(r"^skill\s+focus\s*\(([^)]+)\)$", alt_norm)
        if sf_match:
            has_skill_focus = "skill focus" in active_tech_lows or any(
                t.startswith("skill focus (") for t in active_tech_lows
            )
            target_skill_compact = _compact_prereq_key(sf_match.group(1))
            if focused_skill_compacts is not None:
                if has_skill_focus and target_skill_compact in focused_skill_compacts:
                    return True
            elif "skill focus" in active_tech_lows:
                return True
            continue

        # Parenthetical specialization (e.g. "Weapon Proficiency (polearms)"):
        # allow generic unspecialized technick ("Weapon Proficiency"), NEVER a different specialization
        # (so "Armour Proficiency (light)" never falsely satisfies "Armour Proficiency (heavy)").
        spec_match = re.match(r"^(.+?)\s*\(([^)]+)\)$", alt_norm)
        if spec_match:
            base_alt = spec_match.group(1).strip()
            if base_alt and base_alt in active_tech_lows:
                return True
            continue

        # Tiered Roman-numeral technick (e.g. "Dual Wield I" satisfied by "Dual Wield II" / "Dual Wield III")
        roman_match = re.match(r"^(.+?)\s+(i{1,3}|iv|v)$", alt_norm)
        if roman_match:
            base_name = roman_match.group(1).strip()
            req_tier = _ROMAN_TIER_ORDER.get(roman_match.group(2), 1)
            for active_t in active_tech_lows:
                active_roman = re.match(r"^(.+?)\s+(i{1,3}|iv|v)$", active_t)
                if (
                    active_roman
                    and active_roman.group(1).strip() == base_name
                    and _ROMAN_TIER_ORDER.get(active_roman.group(2), 0) >= req_tier
                ):
                    return True
    return False


def _evaluate_talent_requirement_prose(
    talents_text: str,
    selected_talents: Iterable[str],
    talent_trees_by_name: Mapping[str, set[str]],
) -> bool:
    text = str(talents_text or "").strip().rstrip(".")
    if not text:
        return True

    selected_compacts = {
        _compact_prereq_key(t)
        for t in selected_talents
        if _compact_prereq_key(t)
    }

    normalized_trees: dict[str, set[str]] = {}
    for raw_tree_name, raw_talents in (talent_trees_by_name or {}).items():
        t_key = _normalize_prereq_text(raw_tree_name)
        if not t_key:
            continue
        bucket = normalized_trees.setdefault(t_key, set())
        for tal_name in raw_talents:
            c_key = _compact_prereq_key(tal_name)
            if c_key:
                bucket.add(c_key)

    def _pool_for_trees(tree_names: Sequence[str]) -> set[str]:
        pool: set[str] = set()
        for tn in tree_names:
            pool.update(normalized_trees.get(tn, set()))
        return pool

    # Pattern A: "Any <M> talent(s) from <Trees A>, and at least <N> other talent(s) from <Trees B>"
    # (e.g. Troubadour: "Any one talent from the Minstrel talent tree, and at least one other talent from the Academic talent tree or Minstrel talent tree")
    m_any_plus_other = re.match(
        r"^(?:any|at\s+least)?\s*(a|an|one|two|three|four|five|\d+)\s+talents?\s+from\s+(.+?)(?:,\s*|\s+)and\s+(?:at\s+least\s+)?(a|an|one|two|three|four|five|\d+)\s+other\s+talents?\s+from\s+(.+)$",
        text,
        flags=re.IGNORECASE,
    )
    if m_any_plus_other:
        need_a = _WORD_TO_COUNT.get(m_any_plus_other.group(1).casefold(), 1)
        trees_a = _extract_talent_tree_names(m_any_plus_other.group(2))
        need_b = _WORD_TO_COUNT.get(m_any_plus_other.group(3).casefold(), 1)
        trees_b = _extract_talent_tree_names(m_any_plus_other.group(4))
        if (trees_a or trees_b) and normalized_trees:
            pool_a = _pool_for_trees(trees_a)
            pool_b = _pool_for_trees(trees_b)
            return (
                len(selected_compacts & pool_a) >= need_a
                and len(selected_compacts & pool_b) >= need_b
                and len(selected_compacts & (pool_a | pool_b)) >= (need_a + need_b)
            )
        return len(selected_compacts) >= (need_a + need_b)

    # Split compound clauses like "Any one talent from X or Y, and any one talent from A or B"
    # Note: do NOT split on "and at least ... other" so Pattern 1 ("<Named>, and at least N other...") stays intact.
    compound_parts = re.split(
        r",?\s+and\s+(?=any\s+)",
        text,
        flags=re.IGNORECASE,
    )
    any_clause_pools: list[tuple[int, set[str]]] = []

    for part in compound_parts:
        clause = part.strip().rstrip(".")
        if not clause:
            continue

        # Pattern 1: "<Named Talent>, and at least <N> other talent(s) from <Trees>"
        m_named_plus = re.match(
            r"^(.+?)(?:,\s*|\s+)and\s+at\s+least\s+(a|an|one|two|three|four|five|\d+)\s+other\s+talents?\s+from\s+(.+)$",
            clause,
            flags=re.IGNORECASE,
        )
        if m_named_plus:
            named_part = m_named_plus.group(1).strip()
            extra_needed = _WORD_TO_COUNT.get(m_named_plus.group(2).casefold(), 1)
            tree_part = m_named_plus.group(3)
            required_keys = [
                _compact_prereq_key(n)
                for n in re.split(r",|\band\b", named_part, flags=re.IGNORECASE)
                if _compact_prereq_key(n)
            ]
            if not all(rk in selected_compacts for rk in required_keys):
                return False
            tree_names = _extract_talent_tree_names(tree_part)
            if tree_names and normalized_trees:
                pool = _pool_for_trees(tree_names)
                other_count = len((selected_compacts & pool) - set(required_keys))
                if other_count < extra_needed:
                    return False
            elif len(selected_compacts - set(required_keys)) < extra_needed:
                return False
            continue

        # Pattern 2: "[Any | At least] <count> talent(s) from <Trees>"
        m_any = re.match(
            r"^(?:(?:any|at\s+least)\s+)?(a|an|one|two|three|four|five|\d+)\s+(?:other\s+)?talents?\s+from\s+(.+)$",
            clause,
            flags=re.IGNORECASE,
        )
        if m_any:
            needed = _WORD_TO_COUNT.get(m_any.group(1).casefold(), 1)
            tree_part = m_any.group(2)
            tree_names = _extract_talent_tree_names(tree_part)
            if tree_names and normalized_trees:
                pool = _pool_for_trees(tree_names)
                if len(selected_compacts & pool) < needed:
                    return False
                any_clause_pools.append((needed, pool))
            elif len(selected_compacts) < needed:
                return False
            continue

        # Pattern 3: Explicit comma/and-separated talent names (e.g. "Backstab, Debilitating Injury", "Educated, Loremaster")
        if "talent tree" not in clause.casefold():
            required_keys = [
                _compact_prereq_key(n)
                for n in re.split(r",|\band\b", clause, flags=re.IGNORECASE)
                if _compact_prereq_key(n)
            ]
            if required_keys and not all(rk in selected_compacts for rk in required_keys):
                return False

    # When multiple "Any N from ..." clauses appear together, ensure distinct talents cover total count
    if len(any_clause_pools) >= 2:
        total_needed = sum(n for n, _ in any_clause_pools)
        union_pool: set[str] = set()
        for _, pool in any_clause_pools:
            union_pool.update(pool)
        if len(selected_compacts & union_pool) < total_needed:
            return False

    return True


def evaluate_advanced_class_requirements(
    class_dict: Mapping[str, Any] | None,
    *,
    level: int,
    trained_skills: Iterable[str],
    active_technicks: Iterable[str],
    selected_talents: Iterable[str],
    talent_trees_by_name: Mapping[str, set[str]] | None = None,
    focused_skills: Iterable[str] | None = None,
) -> dict[str, Any]:
    """Evaluate structured Advanced Class prerequisites without hard-blocking GM waivers."""

    if not class_dict:
        return {
            "met": True,
            "mechanical_met": True,
            "mechanical_met_count": 0,
            "mechanical_total_count": 0,
            "completion_ratio": 1.0,
            "items": [],
        }

    reqs = class_dict.get("requirements")
    if not isinstance(reqs, Mapping):
        return {
            "met": True,
            "mechanical_met": True,
            "mechanical_met_count": 0,
            "mechanical_total_count": 0,
            "completion_ratio": 1.0,
            "items": [],
        }

    items: list[dict[str, Any]] = []
    trained_lows = {_normalize_prereq_text(s) for s in trained_skills if str(s).strip()}
    trained_compacts = {_compact_prereq_key(s) for s in trained_skills if _compact_prereq_key(s)}
    active_tech_lows = {
        _normalize_prereq_text(str(t).rstrip("*"))
        for t in active_technicks
        if str(t).strip()
    }
    active_tech_compacts = {
        _compact_prereq_key(str(t).rstrip("*"))
        for t in active_technicks
        if _compact_prereq_key(str(t).rstrip("*"))
    }
    focused_skill_compacts = (
        {_compact_prereq_key(s) for s in focused_skills if _compact_prereq_key(s)}
        if focused_skills is not None
        else None
    )
    tree_map = talent_trees_by_name or {}

    min_level = reqs.get("min_level")
    if isinstance(min_level, int) and min_level > 0:
        met_lvl = int(level) >= min_level
        items.append(
            {
                "kind": "level",
                "label": f"Character Level {min_level}+",
                "text": f"Minimum Character Level: {min_level}",
                "met": met_lvl,
            }
        )

    for skill_name in reqs.get("trained_skills") or []:
        cleaned_skill = _clean_requirement_display_label(str(skill_name))
        if not cleaned_skill:
            continue
        met_skill = _skill_entry_matches(cleaned_skill, trained_lows, trained_compacts)
        items.append(
            {
                "kind": "skill",
                "label": f"Trained: {cleaned_skill}",
                "text": f"Trained Skill: {cleaned_skill}",
                "met": met_skill,
            }
        )

    for tech_req in reqs.get("technicks") or []:
        cleaned_tech = _clean_requirement_display_label(str(tech_req))
        if not cleaned_tech:
            continue
        met_tech = _technick_entry_matches(
            cleaned_tech,
            active_tech_lows,
            active_tech_compacts,
            focused_skill_compacts=focused_skill_compacts,
        )
        items.append(
            {
                "kind": "technick",
                "label": cleaned_tech,
                "text": f"Technick: {cleaned_tech}",
                "met": met_tech,
            }
        )

    talents_req = str(reqs.get("talents") or "").strip()
    if talents_req:
        met_talents = _evaluate_talent_requirement_prose(
            talents_req,
            selected_talents,
            tree_map,
        )
        items.append(
            {
                "kind": "talent",
                "label": "Talents",
                "text": talents_req,
                "met": met_talents,
            }
        )

    for special_entry in reqs.get("special") or []:
        if isinstance(special_entry, Mapping):
            s_name = str(special_entry.get("name") or "Special").strip()
            s_desc = str(special_entry.get("description") or "").strip()
            items.append(
                {
                    "kind": "special",
                    "label": s_name,
                    "text": f"{s_name}: {s_desc}" if s_desc else s_name,
                    "met": True,
                }
            )

    mechanical_items = [it for it in items if it["kind"] != "special"]
    mechanical_total = len(mechanical_items)
    mechanical_met_count = sum(1 for it in mechanical_items if it["met"])
    mechanical_met = mechanical_met_count == mechanical_total
    completion_ratio = (
        1.0 if mechanical_total == 0 else mechanical_met_count / mechanical_total
    )
    return {
        "met": mechanical_met,
        "mechanical_met": mechanical_met,
        "mechanical_met_count": mechanical_met_count,
        "mechanical_total_count": mechanical_total,
        "completion_ratio": completion_ratio,
        "items": items,
    }


def calculate_hero_points(level: int, *, has_heroic: bool = False) -> int:
    """Calculate daily Hero Points for *level* (1 at Lv 1, +1 at Lv 6/11/16, max 4 + Heroic)."""

    clamped_level = max(1, int(level or 1))
    base = min(4, 1 + (clamped_level - 1) // 5)
    return base + (1 if has_heroic else 0)


def step_down_init_die(base_die: int, steps: int) -> int:
    """Decrease an initiative die by *steps* along `(12 -> 10 -> 8 -> 6 -> 4 -> 3)`."""

    ordered = [12, 10, 8, 6, 4, 3]
    closest = min(ordered, key=lambda d: abs(d - int(base_die or 8)))
    idx = ordered.index(closest)
    next_idx = min(len(ordered) - 1, idx + max(0, int(steps)))
    return ordered[next_idx]


def evaluate_prerequisites(
    prerequisites: Sequence[str] | None,
    *,
    level: int,
    final_attributes: Mapping[str, int],
    trained_skills: Iterable[str],
    active_technicks: Iterable[str],
    selected_talents: Iterable[str],
) -> dict[str, Any]:
    """Evaluate a list of Technick or Talent prerequisite strings against character state."""

    if not prerequisites:
        return {"met": True, "items": []}

    trained_lower = {str(s).strip().casefold() for s in trained_skills}
    has_any_perform = any(s.startswith("perform") for s in trained_lower)
    has_any_lore = any(s.startswith("lore") for s in trained_lower)
    tech_lower = {str(t).rstrip("*").strip().casefold()
                  for t in active_technicks}
    # Normalize base technick prefixes like "Armour Proficiency (light)"
    talent_lower = {str(t).strip().casefold() for t in selected_talents}
    # Lay on Hands grants "treated as trained in Medicine for the sake of prerequisites"
    if "lay on hands" in talent_lower:
        trained_lower.add("medicine")
    # Legerdemain grants "treated as trained in Deception for the sake of prerequisites"
    if "legerdemain" in talent_lower:
        trained_lower.add("deception")

    items: list[dict[str, Any]] = []
    all_met = True

    for raw_req in prerequisites:
        req = str(raw_req).strip()
        if not req:
            continue
        req_low = req.casefold()
        met = False

        # 1. Character Level N
        lvl_match = re.match(r"character\s+level\s+(\d+)", req_low)
        if lvl_match:
            met = int(level) >= int(lvl_match.group(1))
        else:
            # 2. Attribute N (e.g. "Strength 13", "Int 15", "Vit 13")
            attr_match = re.match(
                r"(str|strength|vit|vitality|agi|agility|int|intelligence|mnd|mind|chr|cha|charisma)\s+(\d+)",
                req_low,
            )
            if attr_match:
                attr_key = normalize_attribute_key(attr_match.group(1))
                needed = int(attr_match.group(2))
                met = (
                    int(final_attributes.get(attr_key, 10)) >= needed
                    if attr_key
                    else False
                )
            elif req_low.startswith("trained in "):
                skill_target = req_low.removeprefix("trained in ").strip()
                if "performance" in skill_target or "perform" in skill_target:
                    met = has_any_perform
                elif "lore" in skill_target:
                    met = has_any_lore
                else:
                    met = skill_target in trained_lower
            elif req_low == "toughness":
                # Rulebook alias for HP Up / Threshold Up in Barbarian Grit
                met = (
                    "toughness" in tech_lower
                    or "hp up" in tech_lower
                    or "threshold up" in tech_lower
                )
            else:
                met = req_low in tech_lower or req_low in talent_lower

        if not met:
            all_met = False
        items.append({"text": req, "met": met})

    return {"met": all_met, "items": items}


def parse_bulk_value(raw_bulk: str | float | None) -> float:
    """Parse an Equipage bulk string (e.g. `'Takes up 1 bulk'`, `'Light bulk (1/10)'`, `'2'`) into float bulk."""

    if raw_bulk is None:
        return 0.0
    if isinstance(raw_bulk, (int, float)):
        return max(0.0, float(raw_bulk))
    text = str(raw_bulk).strip().casefold()
    if not text or text == "-":
        return 0.0
    if "1/10" in text or "light" in text:
        return 0.1
    frac_match = re.search(r"(\d+)\s*/\s*(\d+)", text)
    if frac_match:
        num = float(frac_match.group(1))
        den = float(frac_match.group(2))
        return num / den if den > 0 else 0.0
    num_match = re.search(r"(\d+(?:\.\d+)?)", text)
    return float(num_match.group(1)) if num_match else 0.0


def parse_cost_value(raw_cost: str | float | None) -> int:
    """Parse an Equipage cost string (e.g. `'3,700'`, `'50 gp'`) into integer gold pieces."""

    if raw_cost is None:
        return 0
    if isinstance(raw_cost, (int, float)):
        return max(0, int(raw_cost))
    cleaned = str(raw_cost).replace(",", "").strip()
    match = _INT_RE.search(cleaned)
    return max(0, int(match.group(0))) if match else 0


def get_size_rank(size: str | None) -> int | None:
    """Return numeric rank for a Last Arc size category, or None if unrecognized."""

    if not size:
        return None
    return SIZE_RANKS.get(str(size).strip().casefold())


def parse_signed_bonus(raw_bonus: Any) -> int:
    """Parse an optional signed bonus string such as ``'+2'``, ``'-'``, or ``None``."""

    if raw_bonus is None:
        return 0
    if isinstance(raw_bonus, (int, float)) and not isinstance(raw_bonus, bool):
        return int(raw_bonus)
    text = str(raw_bonus).strip()
    if not text or text == "-":
        return 0
    match = _INT_RE.search(text)
    return int(match.group(0)) if match else 0


def can_wield_oversized_one_handed(wielder_str: int = 10) -> bool:
    """Return whether a creature with *wielder_str* meets the 15+ Str threshold to wield larger gear 1-handed."""

    try:
        str_score = int(wielder_str)
    except TypeError, ValueError:
        str_score = 10
    return str_score >= OVERSIZED_STR_ONE_HANDED_THRESHOLD


def has_shield_proficiency(all_technicks: Iterable[str]) -> bool:
    """Return whether the character has the ``Shield Proficiency`` technick."""

    for tech in all_technicks:
        norm = str(tech).rstrip("*†").strip().casefold()
        if norm == "shield proficiency":
            return True
    return False


def classify_shield_for_wielder(
    shield: Mapping[str, Any],
    wielder_size: str | None = "Medium",
    wielder_str: int = 10,
) -> dict[str, Any]:
    """Classify a shield relative to the wielder's size and Strength.

    - Light Shield (1+ size smaller than wielder): Light Weapon or 1-Handed
      (2+ sizes smaller must use Light Weapon). 1/10 Bulk, 1H.
    - Standard Shield (same size as wielder): 1-Handed weapon skill. 1 Bulk, 1H.
    - Heavy Shield (1+ size larger than wielder): 2-Handed weapon skill
      (creatures with 15+ Str may instead use 1-Handed). 2 Bulk.
    """

    wielder_rank = get_size_rank(wielder_size)
    if wielder_rank is None:
        wielder_rank = SIZE_RANKS["medium"]

    raw_shield_size = shield.get("size")
    shield_rank = get_size_rank(str(raw_shield_size)) if raw_shield_size else None
    size_diff = (wielder_rank - shield_rank) if shield_rank is not None else 0
    str_score = int(wielder_str or 10)

    if shield_rank is not None and size_diff >= 1:
        must_use_light = size_diff >= 2
        allowed_skills = (
            ["Light Weapon"] if must_use_light else ["Light Weapon", "1-Handed"]
        )
        return {
            "size_class": "light",
            "size_label": "Light Shield",
            "size_diff": size_diff,
            "is_light": True,
            "is_standard": False,
            "is_heavy": False,
            "must_use_light_skill": must_use_light,
            "can_use_one_handed_with_str": False,
            "requires_str_15_for_1h": False,
            "allowed_skills": allowed_skills,
            "bulk": 0.1,
            "bulk_label": "1/10 Bulk",
            "hands_required": 1,
        }

    if shield_rank is not None and size_diff <= -1:
        can_use_1h = can_wield_oversized_one_handed(str_score)
        allowed_skills = ["1-Handed", "2-Handed"] if can_use_1h else ["2-Handed"]
        return {
            "size_class": "heavy",
            "size_label": "Heavy Shield",
            "size_diff": size_diff,
            "is_light": False,
            "is_standard": False,
            "is_heavy": True,
            "must_use_light_skill": False,
            "can_use_one_handed_with_str": can_use_1h,
            "requires_str_15_for_1h": True,
            "allowed_skills": allowed_skills,
            "bulk": 2.0,
            "bulk_label": "2 Bulk",
            "hands_required": 1 if can_use_1h else 2,
        }

    return {
        "size_class": "standard",
        "size_label": "Standard Shield",
        "size_diff": size_diff,
        "is_light": False,
        "is_standard": True,
        "is_heavy": False,
        "must_use_light_skill": False,
        "can_use_one_handed_with_str": False,
        "requires_str_15_for_1h": False,
        "allowed_skills": ["1-Handed"],
        "bulk": 1.0,
        "bulk_label": "1 Bulk",
        "hands_required": 1,
    }


def get_shield_hands_required(
    shield: Mapping[str, Any],
    wielder_size: str | None = "Medium",
    wielder_str: int = 10,
) -> int:
    """Return 1 or 2 hands required to wield *shield* for a creature of *wielder_size* and *wielder_str*."""

    return int(
        classify_shield_for_wielder(shield, wielder_size, wielder_str)["hands_required"]
    )


def get_shield_block_summary(
    shield: Mapping[str, Any],
    sheet: Mapping[str, Any],
    *,
    preferred_skill: str | None = None,
) -> dict[str, Any]:
    """Compute active Shield Block check modifiers, proficiency penalties, and consecutive block steps."""

    stats = sheet.get("stats") if isinstance(sheet.get("stats"), Mapping) else {}
    wielder_size = str(stats.get("size") or "Medium")
    attrs = (
        sheet.get("attributes") if isinstance(sheet.get("attributes"), Mapping) else {}
    )
    wielder_str = int(attrs.get("str", 10))

    classification = classify_shield_for_wielder(shield, wielder_size, wielder_str)

    technicks = (
        sheet.get("technicks") if isinstance(sheet.get("technicks"), Mapping) else {}
    )
    all_technicks = technicks.get("all") or []
    has_weapon_finesse = any(
        str(t).rstrip("*").strip().casefold() == "weapon finesse" for t in all_technicks
    )
    proficient = has_shield_proficiency(all_technicks)
    proficiency_penalty = 0 if proficient else SHIELD_NON_PROFICIENT_CHECK_PENALTY
    cumulative_penalty = (
        SHIELD_PROFICIENT_CUMULATIVE_PENALTY
        if proficient
        else SHIELD_NON_PROFICIENT_CUMULATIVE_PENALTY
    )
    shield_attack_bonus = parse_signed_bonus(shield.get("attack_bonus"))

    cat = str(shield.get("category") or "shields").strip().casefold()
    shield_id = shield.get("id")
    shield_item_key = (
        f"id:{shield_id}"
        if shield_id is not None and str(shield_id).strip() != ""
        else f"{cat}:{str(shield.get('name') or '').strip().casefold()}"
    )

    effect_attack_bonus = 0
    applied_shield_effects: list[str] = []
    for eff in sheet.get("effects") or []:
        if not isinstance(eff, Mapping) or not eff.get("active"):
            continue
        if eff.get("weapon_scoped"):
            eff_item_key = str(eff.get("source_item_key") or "")
            if not eff_item_key or eff_item_key != shield_item_key:
                continue
        val = int(eff.get("value") or 0)
        if not val:
            continue
        target = str(eff.get("target") or "")
        if target in {"attack", "melee_attack"}:
            effect_attack_bonus += val
            applied_shield_effects.append(
                f"{eff.get('source_name', '')}: {eff.get('label', '')}".strip(": ")
            )

    skills_section = (
        sheet.get("skills") if isinstance(sheet.get("skills"), Mapping) else {}
    )
    skills_list = skills_section.get("list") or []
    skill_by_name = {
        str(s.get("name")): s
        for s in skills_list
        if isinstance(s, Mapping) and s.get("name")
    }

    allowed_skills: list[str] = list(classification["allowed_skills"])
    skill_options = [
        {
            "skill_name": s_name,
            "block_mod": int(skill_by_name.get(s_name, {}).get("modifier", 0))
            + shield_attack_bonus
            + proficiency_penalty
            + effect_attack_bonus,
            "trained": bool(skill_by_name.get(s_name, {}).get("trained", False)),
        }
        for s_name in allowed_skills
    ]

    if preferred_skill and preferred_skill in allowed_skills:
        chosen_opt = next(
            (opt for opt in skill_options if opt["skill_name"] == preferred_skill),
            skill_options[0],
        )
    elif len(skill_options) > 1:

        def _rank_shield_option(opt: dict[str, Any]) -> tuple[int, int, int]:
            is_light_opt = 1 if opt["skill_name"] == "Light Weapon" else 0
            return (
                int(opt["block_mod"]),
                1 if opt["trained"] else 0,
                is_light_opt if has_weapon_finesse else (1 - is_light_opt),
            )

        chosen_opt = max(skill_options, key=_rank_shield_option)
    else:
        chosen_opt = skill_options[0]

    base_block_mod = int(chosen_opt["block_mod"])
    return {
        "size_class": classification["size_class"],
        "size_label": classification["size_label"],
        "bulk": classification["bulk"],
        "bulk_label": classification["bulk_label"],
        "hands_required": classification["hands_required"],
        "proficient": proficient,
        "proficiency_penalty": proficiency_penalty,
        "cumulative_block_penalty": cumulative_penalty,
        "shield_attack_bonus": shield_attack_bonus,
        "effect_attack_bonus": effect_attack_bonus,
        "applied_shield_effects": applied_shield_effects,
        "skill_name": chosen_opt["skill_name"],
        "block_mod": base_block_mod,
        "allowed_skills": allowed_skills,
        "skill_options": skill_options,
        "must_use_light_skill": classification["must_use_light_skill"],
        "can_use_one_handed_with_str": classification["can_use_one_handed_with_str"],
        "requires_str_15_for_1h": classification["requires_str_15_for_1h"],
        "consecutive_block_mods": [
            base_block_mod,
            base_block_mod + cumulative_penalty,
            base_block_mod + (2 * cumulative_penalty),
        ],
    }


def classify_weapon_for_wielder(
    weapon: Mapping[str, Any],
    wielder_size: str | None = "Medium",
    wielder_str: int = 10,
) -> dict[str, Any]:
    """Classify a weapon relative to the wielder's size and Strength.

    - Light (1+ size smaller melee weapon): can be thrown; Light Weapon or 1-Handed
      (2+ sizes smaller must use Light Weapon). 1/10 Bulk, 1H.
    - Larger / Heavy (1+ size larger than wielder): requires 2 hands (2-Handed skill for melee),
      except creatures with 15+ Str may wield it 1-handed (shared with Heavy Shields).
    - Bows are the only outlier and always require 2 hands regardless of size or Strength;
      Crossbows follow normal size-based handedness and the 15+ Str rule.
    """

    cat = str(weapon.get("category") or "").strip().casefold()
    is_melee = cat in MELEE_WEAPON_CATEGORIES
    is_bow = cat == "bows"
    is_ranged = cat in RANGED_WEAPON_CATEGORIES
    is_staff = cat == "staves"

    wielder_rank = get_size_rank(wielder_size)
    if wielder_rank is None:
        wielder_rank = SIZE_RANKS["medium"]

    raw_weapon_size = weapon.get("size")
    weapon_rank = get_size_rank(str(raw_weapon_size)) if raw_weapon_size else None
    if weapon_rank is None:
        if cat == "knives":
            weapon_rank = SIZE_RANKS["tiny"]
        elif cat == "polearms":
            weapon_rank = SIZE_RANKS["large"]

    size_diff = (wielder_rank - weapon_rank) if weapon_rank is not None else 0
    is_light = is_melee and weapon_rank is not None and size_diff >= 1
    is_heavy = weapon_rank is not None and size_diff <= -1
    must_use_light_skill = is_light and size_diff >= 2
    can_be_thrown = is_light
    requires_str_15_for_1h = is_heavy and not is_bow
    can_use_one_handed_with_str = requires_str_15_for_1h and can_wield_oversized_one_handed(
        wielder_str
    )

    if is_ranged:
        allowed_skills = ["Ranged"]
    elif is_staff:
        allowed_skills = ["Spellcraft"]
    elif is_light:
        allowed_skills = (
            ["Light Weapon"] if must_use_light_skill else ["Light Weapon", "1-Handed"]
        )
    elif is_melee and is_heavy:
        allowed_skills = (
            ["1-Handed", "2-Handed"] if can_use_one_handed_with_str else ["2-Handed"]
        )
    else:
        allowed_skills = ["1-Handed"]

    if is_bow:
        hands_required = 2
    elif is_heavy:
        hands_required = 1 if can_use_one_handed_with_str else 2
    else:
        hands_required = 1

    return {
        "is_light": is_light,
        "is_heavy": is_heavy,
        "must_use_light_skill": must_use_light_skill,
        "can_be_thrown": can_be_thrown,
        "can_use_one_handed_with_str": can_use_one_handed_with_str,
        "requires_str_15_for_1h": requires_str_15_for_1h,
        "hands_required": hands_required,
        "size_diff": size_diff,
        "allowed_skills": allowed_skills,
        "light_bulk": 0.1 if is_light else None,
    }


def get_weapon_hands_required(
    weapon: Mapping[str, Any],
    wielder_size: str | None = "Medium",
    wielder_str: int = 10,
) -> int:
    """Return 1 or 2 hands required to wield *weapon* for a creature of *wielder_size* and *wielder_str*."""

    return int(
        classify_weapon_for_wielder(weapon, wielder_size, wielder_str)["hands_required"]
    )


def get_dual_wield_summary(
    technicks: Sequence[str] | None,
) -> dict[str, Any]:
    """Resolve the character's Dual Wield technick tier and attack penalty (-10, -5, -2, or 0)."""

    normalized = {
        str(t).rstrip("*").strip().casefold() for t in (technicks or []) if t
    }
    if "dual wield iii" in normalized:
        return {
            "tier": 3,
            "technick_label": "Dual Wield III",
            "penalty": DUAL_WIELD_TIER_PENALTIES[3],
        }
    if "dual wield ii" in normalized:
        return {
            "tier": 2,
            "technick_label": "Dual Wield II",
            "penalty": DUAL_WIELD_TIER_PENALTIES[2],
        }
    if "dual wield i" in normalized:
        return {
            "tier": 1,
            "technick_label": "Dual Wield I",
            "penalty": DUAL_WIELD_TIER_PENALTIES[1],
        }
    return {
        "tier": 0,
        "technick_label": None,
        "penalty": DUAL_WIELD_BASE_PENALTY,
    }


def can_dual_wield_equipped_weapons(sheet: Mapping[str, Any]) -> bool:
    """Return True when the character has 1-handed melee weapons ready in both hands."""

    equipment = (
        sheet.get("equipment") if isinstance(sheet.get("equipment"), Mapping) else {}
    )
    equipped_weapons = equipment.get("equipped_weapons") or []
    stats = sheet.get("stats") if isinstance(sheet.get("stats"), Mapping) else {}
    wielder_size = str(stats.get("size") or "Medium")
    attrs = (
        sheet.get("attributes") if isinstance(sheet.get("attributes"), Mapping) else {}
    )
    wielder_str = int(attrs.get("str", 10))

    melee_one_handed = [
        w
        for w in equipped_weapons
        if isinstance(w, Mapping)
        and str(w.get("category") or "").strip().casefold() in MELEE_WEAPON_CATEGORIES
        and get_weapon_hands_required(w, wielder_size, wielder_str) == 1
    ]
    if len(melee_one_handed) >= 2:
        return True
    if (
        len(melee_one_handed) == 1
        and len(equipped_weapons) == 1
        and equipment.get("equipped_shield") is None
        and int(melee_one_handed[0].get("quantity") or 1) >= 2
    ):
        return True
    return False


def get_weapon_attack_summary(
    weapon: Mapping[str, Any],
    sheet: Mapping[str, Any],
    *,
    preferred_skill: str | None = None,
    dual_wielding: bool = False,
) -> dict[str, Any]:
    """Compute attack skill, attack modifier, damage modifier, and Light/Heavy/Finesse traits."""

    stats = sheet.get("stats") if isinstance(sheet.get("stats"), Mapping) else {}
    wielder_size = str(stats.get("size") or "Medium")
    attrs = (
        sheet.get("attributes") if isinstance(sheet.get("attributes"), Mapping) else {}
    )
    wielder_str = int(attrs.get("str", 10))
    classification = classify_weapon_for_wielder(weapon, wielder_size, wielder_str)

    attr_mods = (
        sheet.get("attribute_modifiers")
        if isinstance(sheet.get("attribute_modifiers"), Mapping)
        else {}
    )
    str_mod = int(attr_mods.get("str", 0))
    agi_mod = int(attr_mods.get("agi", 0))
    mnd_mod = int(attr_mods.get("mnd", 0))

    technicks = (
        sheet.get("technicks") if isinstance(
            sheet.get("technicks"), Mapping) else {}
    )
    all_technicks = technicks.get("all") or []
    has_weapon_finesse = any(
        str(t).rstrip("*").strip().casefold() == "weapon finesse" for t in all_technicks
    )

    talents = sheet.get("talents") if isinstance(
        sheet.get("talents"), Mapping) else {}
    selected_talents = talents.get("selected") or []
    has_dead_shot = any(
        str(t).strip().casefold() == "dead shot" for t in selected_talents
    )

    skills_section = (
        sheet.get("skills") if isinstance(sheet.get("skills"), Mapping) else {}
    )
    skills_list = skills_section.get("list") or []
    skill_by_name = {
        str(s.get("name")): s
        for s in skills_list
        if isinstance(s, Mapping) and s.get("name")
    }

    allowed_skills: list[str] = list(classification["allowed_skills"])
    skill_options = [
        {
            "skill_name": s_name,
            "attack_mod": int(skill_by_name.get(s_name, {}).get("modifier", 0)),
            "trained": bool(skill_by_name.get(s_name, {}).get("trained", False)),
        }
        for s_name in allowed_skills
    ]

    if preferred_skill and preferred_skill in allowed_skills:
        chosen_skill = preferred_skill
    elif len(skill_options) > 1:

        def _rank_option(opt: dict[str, Any]) -> tuple[int, int, int]:
            is_light_opt = 1 if opt["skill_name"] == "Light Weapon" else 0
            return (
                opt["attack_mod"],
                1 if opt["trained"] else 0,
                is_light_opt if has_weapon_finesse else (1 - is_light_opt),
            )

        chosen_skill = max(skill_options, key=_rank_option)["skill_name"]
    else:
        chosen_skill = allowed_skills[0]

    cat = str(weapon.get("category") or "").strip().casefold()
    finesse_applied = False
    if classification["is_light"]:
        if has_weapon_finesse and agi_mod > str_mod:
            damage_mod = agi_mod
            finesse_applied = True
        elif has_weapon_finesse:
            damage_mod = max(agi_mod, str_mod)
            finesse_applied = True
        else:
            damage_mod = str_mod
    elif cat in RANGED_WEAPON_CATEGORIES:
        if has_dead_shot:
            damage_mod = max(1, agi_mod, str_mod)
        elif cat == "crossbows":
            damage_mod = 0
        else:
            damage_mod = str_mod
    elif cat == "staves":
        damage_mod = mnd_mod
    elif chosen_skill == "2-Handed":
        damage_mod = str_mod * 2
    else:
        damage_mod = str_mod

    chosen_entry = skill_by_name.get(chosen_skill, {})
    is_ranged_weapon = cat in RANGED_WEAPON_CATEGORIES
    is_melee_weapon = cat in MELEE_WEAPON_CATEGORIES
    weapon_id = weapon.get("id")
    weapon_item_key = (
        f"id:{weapon_id}"
        if weapon_id is not None and str(weapon_id).strip() != ""
        else f"{cat}:{str(weapon.get('name') or '').strip().casefold()}"
    )

    effect_attack_bonus = 0
    effect_damage_bonus = 0
    applied_weapon_effects: list[str] = []
    for eff in sheet.get("effects") or []:
        if not isinstance(eff, Mapping) or not eff.get("active"):
            continue
        if eff.get("weapon_scoped"):
            eff_item_key = str(eff.get("source_item_key") or "")
            if not eff_item_key or eff_item_key != weapon_item_key:
                continue
        val = int(eff.get("value") or 0)
        if not val:
            continue
        target = str(eff.get("target") or "")
        if (
            target == "attack"
            or (target == "melee_attack" and is_melee_weapon)
            or (target == "ranged_attack" and is_ranged_weapon)
        ):
            effect_attack_bonus += val
            applied_weapon_effects.append(
                f"{eff.get('source_name', '')}: {eff.get('label', '')}".strip(": ")
            )
        elif (
            target == "damage"
            or (target == "melee_damage" and is_melee_weapon)
            or (target == "ranged_damage" and is_ranged_weapon)
        ):
            effect_damage_bonus += val
            applied_weapon_effects.append(
                f"{eff.get('source_name', '')}: {eff.get('label', '')}".strip(": ")
            )

    dual_wield = get_dual_wield_summary(all_technicks)
    dual_wield_applied = bool(
        dual_wielding and is_melee_weapon and classification["hands_required"] == 1
    )
    dual_wield_penalty = int(dual_wield["penalty"]) if dual_wield_applied else 0
    total_attack_bonus = effect_attack_bonus + dual_wield_penalty

    if total_attack_bonus:
        skill_options = [
            {**opt, "attack_mod": int(opt["attack_mod"]) + total_attack_bonus}
            for opt in skill_options
        ]

    return {
        "skill_name": chosen_skill,
        "attack_mod": int(chosen_entry.get("modifier", 0)) + total_attack_bonus,
        "damage_mod": damage_mod + effect_damage_bonus,
        "is_light": classification["is_light"],
        "is_heavy": classification["is_heavy"],
        "must_use_light_skill": classification["must_use_light_skill"],
        "can_be_thrown": classification["can_be_thrown"],
        "can_use_one_handed_with_str": classification["can_use_one_handed_with_str"],
        "requires_str_15_for_1h": classification["requires_str_15_for_1h"],
        "hands_required": classification["hands_required"],
        "finesse_applied": finesse_applied,
        "allowed_skills": allowed_skills,
        "skill_options": skill_options,
        "effect_attack_bonus": effect_attack_bonus,
        "effect_damage_bonus": effect_damage_bonus,
        "applied_weapon_effects": applied_weapon_effects,
        "dual_wield_applied": dual_wield_applied,
        "dual_wield_penalty": dual_wield_penalty,
        "dual_wield_tier": dual_wield["tier"],
        "dual_wield_technick": dual_wield["technick_label"],
    }


def build_canonical_skills_catalog(
    db_skills: Sequence[Mapping[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Build the clean player-facing skill catalog (27 skills including 5 Lore & 3 Perform sub-skills)."""

    db_by_name: dict[str, Mapping[str, Any]] = {}
    if db_skills:
        for sk in db_skills:
            s_name = str(sk.get("name") or "").strip()
            if s_name and sk.get("attribute"):
                db_by_name[s_name.casefold()] = sk

    catalog: list[dict[str, Any]] = []
    for entry in CANONICAL_SKILLS:
        name = entry["name"]
        low = name.casefold()
        base_lookup_key = (
            "lore"
            if low.startswith("lore (")
            else ("perform" if low.startswith("perform (") else low)
        )
        matched_db = db_by_name.get(low) or db_by_name.get(base_lookup_key)
        catalog.append(
            {
                "name": name,
                "attribute": str(
                    (matched_db.get("attribute") if matched_db else None)
                    or entry["attribute"]
                ),
                "trained_only": bool(
                    matched_db.get("trained_only")
                    if matched_db and "trained_only" in matched_db
                    else entry["trained_only"]
                ),
                "armour_check_penalty": bool(
                    matched_db.get("armour_check_penalty")
                    if matched_db and "armour_check_penalty" in matched_db
                    else entry["armour_check_penalty"]
                ),
                "classes": list(
                    (matched_db.get("classes") if matched_db else None) or []
                ),
                "description": str(
                    entry["description"]
                    if low.startswith(("lore (", "perform ("))
                    else (
                        (matched_db.get("description") if matched_db else None)
                        or entry["description"]
                    )
                ),
                "actions": list(
                    (matched_db.get("actions") if matched_db else None) or []
                ),
                "additional": str(
                    (matched_db.get("additional") if matched_db else None) or ""
                ),
                "time": str((matched_db.get("time") if matched_db else None) or ""),
                "retry": str((matched_db.get("retry") if matched_db else None) or ""),
            }
        )
    return catalog


def _build_class_lookup(
    class_dict: Mapping[str, Any] | None = None,
    class_dicts: Mapping[Any, Mapping[str, Any]] | Sequence[Mapping[str, Any]] | None = None,
) -> tuple[dict[int, Mapping[str, Any]], dict[str, Mapping[str, Any]]]:
    by_id: dict[int, Mapping[str, Any]] = {}
    by_name: dict[str, Mapping[str, Any]] = {}

    def _register(cd: Mapping[str, Any] | None) -> None:
        if not isinstance(cd, Mapping):
            return
        cid = cd.get("id")
        if cid is not None and not isinstance(cid, bool):
            try:
                by_id[int(cid)] = cd
            except TypeError, ValueError:
                pass
        cname = str(cd.get("name") or "").strip()
        if cname:
            by_name[cname.casefold()] = cd

    _register(class_dict)
    if isinstance(class_dicts, Mapping):
        for k, v in class_dicts.items():
            _register(v)
            if isinstance(k, int) and isinstance(v, Mapping):
                by_id.setdefault(k, v)
            elif isinstance(k, str) and k.strip() and isinstance(v, Mapping):
                by_name.setdefault(k.strip().casefold(), v)
    elif isinstance(class_dicts, Sequence) and not isinstance(class_dicts, (str, bytes)):
        for v in class_dicts:
            _register(v)

    return by_id, by_name


def calculate_character_sheet(
    build_data: Mapping[str, Any] | None,
    *,
    race_dict: Mapping[str, Any] | None = None,
    class_dict: Mapping[str, Any] | None = None,
    class_dicts: Mapping[Any, Mapping[str, Any]] | Sequence[Mapping[str, Any]] | None = None,
    skills_catalog: Sequence[Mapping[str, Any]] | None = None,
    technicks_catalog: Sequence[Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compute all Last Arc character statistics, modifiers, slots, and rule validations."""

    raw = dict(build_data or {})
    nested_data = raw.get("data")
    data_obj = dict(nested_data) if isinstance(nested_data, Mapping) else {}

    def _pick(key: str, default: Any = None) -> Any:
        if key in raw and raw[key] is not None:
            return raw[key]
        if key in data_obj and data_obj[key] is not None:
            return data_obj[key]
        return default

    raw_level = _pick("level", 1)
    try:
        fallback_level = min(
            MAX_BUILDER_LEVEL, max(MIN_CHARACTER_LEVEL, int(raw_level))
        )
    except TypeError, ValueError:
        fallback_level = 1

    race_rules = parse_race_rules(race_dict)
    class_by_id, class_by_name = _build_class_lookup(class_dict, class_dicts)

    raw_classes = _pick("classes")
    resolved_classes: list[dict[str, Any]] = []
    if (
        isinstance(raw_classes, Sequence)
        and not isinstance(raw_classes, (str, bytes))
        and len(raw_classes) > 0
    ):
        seen_keys: dict[str, int] = {}
        for idx, item in enumerate(raw_classes):
            if not isinstance(item, Mapping):
                continue
            raw_cid = item.get("class_id")
            cid: int | None = None
            if raw_cid is not None and not isinstance(raw_cid, bool):
                try:
                    cid = int(raw_cid)
                except TypeError, ValueError:
                    cid = None
            cname = str(item.get("class_name") or "").strip() or None
            try:
                clv = max(1, int(item.get("level", 1) or 1))
            except TypeError, ValueError:
                clv = 1

            matched_dict = (
                class_by_id.get(cid)
                if cid is not None and cid in class_by_id
                else (
                    class_by_name.get(cname.casefold())
                    if cname and cname.casefold() in class_by_name
                    else (class_dict if idx == 0 else None)
                )
            )
            parsed = parse_class_rules(matched_dict)
            resolved_name = parsed["name"] or cname or (f"Class {idx + 1}")
            resolved_id = (
                cid
                if cid is not None
                else (
                    int(matched_dict["id"])
                    if isinstance(matched_dict, Mapping)
                    and matched_dict.get("id") is not None
                    else None
                )
            )
            dedupe_key = (
                f"id:{resolved_id}"
                if resolved_id is not None
                else f"name:{resolved_name.casefold()}"
            )
            raw_choice = item.get("starting_technick_choice")
            choice_str = (
                str(raw_choice).rstrip("*").strip()
                if raw_choice is not None and str(raw_choice).strip()
                else None
            )
            raw_tree_choice = item.get("talent_tree")
            tree_choice_str = (
                str(raw_tree_choice).strip()
                if raw_tree_choice is not None and str(raw_tree_choice).strip()
                else None
            )
            if dedupe_key in seen_keys:
                existing = resolved_classes[seen_keys[dedupe_key]]
                existing["level"] += clv
                if not existing["starting_technick_choice"] and choice_str:
                    existing["starting_technick_choice"] = choice_str
                if not existing.get("talent_tree") and tree_choice_str:
                    existing["talent_tree"] = tree_choice_str
            else:
                seen_keys[dedupe_key] = len(resolved_classes)
                resolved_classes.append(
                    {
                        "class_id": resolved_id,
                        "class_name": resolved_name,
                        "level": clv,
                        "is_starting": len(resolved_classes) == 0,
                        "rules": parsed,
                        "starting_technick_choice": choice_str,
                        "talent_tree": tree_choice_str,
                    }
                )

    if not resolved_classes:
        primary_rules = parse_class_rules(class_dict)
        raw_cid = _pick("class_id")
        resolved_cid: int | None = None
        if raw_cid is not None and not isinstance(raw_cid, bool):
            try:
                resolved_cid = int(raw_cid)
            except TypeError, ValueError:
                resolved_cid = None
        elif isinstance(class_dict, Mapping) and class_dict.get("id") is not None:
            try:
                resolved_cid = int(class_dict["id"])
            except TypeError, ValueError:
                resolved_cid = None
        resolved_classes = [
            {
                "class_id": resolved_cid,
                "class_name": primary_rules["name"] or _pick("class_name"),
                "level": fallback_level,
                "is_starting": True,
                "rules": primary_rules,
                "starting_technick_choice": None,
                "talent_tree": None,
            }
        ]

    # Reject builds with more distinct classes than MAX_BUILDER_LEVEL
    if len(resolved_classes) > MAX_BUILDER_LEVEL:
        raise ValueError(
            f"Character build has {len(resolved_classes)} distinct classes, "
            f"exceeding the maximum level cap of {MAX_BUILDER_LEVEL}."
        )

    # Clamp total character level to MAX_BUILDER_LEVEL while preserving class entries
    total_class_levels = sum(int(c["level"]) for c in resolved_classes)
    if total_class_levels > MAX_BUILDER_LEVEL:
        overflow = total_class_levels - MAX_BUILDER_LEVEL
        for entry in reversed(resolved_classes):
            if overflow <= 0:
                break
            reducible = max(0, int(entry["level"]) - 1)
            take = min(reducible, overflow)
            entry["level"] -= take
            overflow -= take
        total_class_levels = sum(int(c["level"]) for c in resolved_classes)

    level = min(MAX_BUILDER_LEVEL, max(MIN_CHARACTER_LEVEL, total_class_levels))
    starting_class = resolved_classes[0]
    class_rules = starting_class["rules"]
    is_multiclass = len(resolved_classes) > 1
    canonical_skills = build_canonical_skills_catalog(skills_catalog)

    # 1. Attribute generation & base scores
    generation_method = (
        str(_pick("attribute_method", "standard_array")).strip().casefold()
    )
    if generation_method not in {"standard_array", "point_buy", "rolling", "manual"}:
        generation_method = "standard_array"

    raw_base_attrs = _pick("base_attributes") or _pick("attributes") or {}
    base_attrs_map = raw_base_attrs if isinstance(
        raw_base_attrs, Mapping) else {}

    default_standard = {
        "str": 16,
        "vit": 14,
        "agi": 12,
        "int": 10,
        "mnd": 10,
        "chr": 8,
    }
    base_scores: dict[str, int] = {}
    for attr_key in ATTRIBUTES:
        val = base_attrs_map.get(attr_key)
        if val is None:
            val = base_attrs_map.get(attr_key.upper())
        try:
            base_scores[attr_key] = (
                max(1, int(val)
                    ) if val is not None else default_standard[attr_key]
            )
        except TypeError, ValueError:
            base_scores[attr_key] = default_standard[attr_key]

    # Racial adjustments (fixed + flexible "+2 to any one attribute")
    flexible_attr_choice = (
        normalize_attribute_key(
            _pick("racial_attribute_choice", "str")) or "str"
    )
    racial_adjustments: dict[str, int] = {}
    for attr_key in ATTRIBUTES:
        adj = int(race_rules["fixed_adjustments"].get(attr_key, 0))
        if race_rules["flexible_adjustment"] and attr_key == flexible_attr_choice:
            adj += int(race_rules["flexible_adjustment"])
        racial_adjustments[attr_key] = adj

    # Level-up attribute increases at levels 4, 8, 12, 16, 20 (+1 to two distinct attributes per milestone)
    reached_milestones = [m for m in ATTRIBUTE_INCREASE_LEVELS if level >= m]
    raw_level_increases = _pick("level_attribute_increases", {})
    level_inc_totals = {k: 0 for k in ATTRIBUTES}
    milestone_selections: dict[str, list[str]] = {}
    warnings: list[str] = []

    if isinstance(raw_level_increases, Mapping):
        for m in reached_milestones:
            m_key = str(m)
            picks = raw_level_increases.get(
                m_key) or raw_level_increases.get(m) or []
            clean_picks: list[str] = []
            if isinstance(picks, Iterable) and not isinstance(picks, (str, bytes)):
                for p in picks:
                    norm = normalize_attribute_key(str(p))
                    if norm and norm not in clean_picks and len(clean_picks) < 2:
                        clean_picks.append(norm)
            milestone_selections[m_key] = clean_picks
            for chosen_attr in clean_picks:
                level_inc_totals[chosen_attr] += 1

    # Final attributes & modifiers
    final_attributes: dict[str, int] = {}
    attribute_modifiers: dict[str, int] = {}
    attributes_detail: dict[str, dict[str, int | bool]] = {}

    for attr_key in ATTRIBUTES:
        cap = int(race_rules["attribute_caps"].get(
            attr_key, DEFAULT_ATTRIBUTE_CAP))
        unclamped = (
            base_scores[attr_key]
            + racial_adjustments[attr_key]
            + level_inc_totals[attr_key]
        )
        exceeds_cap = unclamped > cap
        if exceeds_cap:
            warnings.append(
                f"{ATTRIBUTE_NAMES[attr_key]} score ({unclamped}) exceeds racial cap ({
                    cap
                })."
            )
        final_score = min(cap, max(1, unclamped))
        mod = calculate_attribute_modifier(final_score)
        final_attributes[attr_key] = final_score
        attribute_modifiers[attr_key] = mod
        attributes_detail[attr_key] = {
            "base": base_scores[attr_key],
            "racial": racial_adjustments[attr_key],
            "level_increase": level_inc_totals[attr_key],
            "unclamped": unclamped,
            "final": final_score,
            "modifier": mod,
            "cap": cap,
            "exceeds_cap": exceeds_cap,
        }

    point_buy_info = calculate_point_buy_cost(base_scores)
    standard_array_ok = validate_standard_array(base_scores)
    if generation_method == "point_buy" and not point_buy_info["is_valid"]:
        warnings.append(
            f"Point Buy allocation spent {point_buy_info['spent']} / {
                POINT_BUY_BUDGET
            } points."
        )
    elif generation_method == "standard_array" and not standard_array_ok:
        warnings.append(
            "Base attributes do not match the Standard Array (16, 14, 12, 10, 10, 8)."
        )

    expected_inc_count = len(reached_milestones) * 2
    used_inc_count = sum(level_inc_totals.values())
    if used_inc_count < expected_inc_count:
        warnings.append(
            f"You have {
                expected_inc_count - used_inc_count
            } unallocated level-up attribute increase(s)."
        )

    # 2. Technicks & Talents selections
    raw_char_techs = _pick("character_technicks") or _pick(
        "selected_technicks") or []
    character_technicks = [
        str(t).rstrip("*").strip()
        for t in (
            raw_char_techs
            if isinstance(raw_char_techs, Iterable)
            and not isinstance(raw_char_techs, (str, bytes))
            else []
        )
        if str(t).strip()
    ]
    raw_bonus_techs = _pick("class_bonus_technicks") or []
    class_bonus_technicks = [
        str(t).rstrip("*").strip()
        for t in (
            raw_bonus_techs
            if isinstance(raw_bonus_techs, Iterable)
            and not isinstance(raw_bonus_techs, (str, bytes))
            else []
        )
        if str(t).strip()
    ]
    starting_technicks: list[str] = list(class_rules["starting_technicks"])
    starting_techs_lower = {t.casefold() for t in starting_technicks}
    combined_bonus_technicks_pool: list[str] = []
    combined_bonus_pool_lower: set[str] = set()

    def _add_to_bonus_pool(
        name: str, target_list: list[str], *, include_in_combined: bool
    ) -> None:
        clean = str(name).rstrip("*").strip()
        if not clean:
            return
        if clean.casefold() not in {x.casefold() for x in target_list}:
            target_list.append(clean)
        if include_in_combined and clean.casefold() not in combined_bonus_pool_lower:
            combined_bonus_pool_lower.add(clean.casefold())
            combined_bonus_technicks_pool.append(clean)

    for idx_cls, cls_entry in enumerate(resolved_classes):
        c_rules = cls_entry["rules"]
        c_starting = list(c_rules["starting_technicks"])
        c_has_bonus_slots = int(cls_entry["level"]) >= 2
        c_bonus_pool: list[str] = []
        for bt in c_rules["bonus_technicks"]:
            _add_to_bonus_pool(
                bt, c_bonus_pool, include_in_combined=c_has_bonus_slots
            )

        if idx_cls > 0:
            chosen_start: str | None = None
            req_choice = cls_entry.get("starting_technick_choice")
            if req_choice:
                if not c_starting:
                    chosen_start = str(req_choice)
                else:
                    for st in c_starting:
                        if st.casefold() == str(req_choice).casefold():
                            chosen_start = st
                            break
            if chosen_start is None and c_starting:
                for st in c_starting:
                    if st.casefold() not in starting_techs_lower:
                        chosen_start = st
                        break
                if chosen_start is None:
                    chosen_start = c_starting[0]

            cls_entry["starting_technick_choice"] = chosen_start
            if chosen_start:
                starting_technicks.append(chosen_start)
                starting_techs_lower.add(chosen_start.casefold())
            # Unchosen multiclass starting technicks become bonus technicks for that class
            for st in c_starting:
                if chosen_start is None or st.casefold() != chosen_start.casefold():
                    _add_to_bonus_pool(
                        st, c_bonus_pool, include_in_combined=c_has_bonus_slots
                    )

        cls_entry["available_starting_technicks"] = c_starting
        cls_entry["bonus_technicks_pool"] = c_bonus_pool

    all_technicks = [*starting_technicks, *character_technicks, *class_bonus_technicks]
    all_tech_counts: dict[str, int] = {}
    for t_name in all_technicks:
        t_key = t_name.casefold()
        all_tech_counts[t_key] = all_tech_counts.get(t_key, 0) + 1

    character_technick_slots = ((level + 1) // 2) + int(
        race_rules["bonus_character_technicks"]
    )
    class_bonus_technick_slots = sum(
        0 if c["rules"].get("class_tier") == "advanced" else int(c["level"]) // 2
        for c in resolved_classes
    )

    raw_talents = _pick("talents") or _pick("selected_talents") or []
    selected_talents = [
        str(t).strip()
        for t in (
            raw_talents
            if isinstance(raw_talents, Iterable)
            and not isinstance(raw_talents, (str, bytes))
            else []
        )
        if str(t).strip()
    ]
    selected_talents_lower = {t.casefold() for t in selected_talents}
    talent_slots = sum((int(c["level"]) + 1) // 2 for c in resolved_classes)

    combined_talent_trees: list[dict[str, Any]] = []
    class_tree_maps: list[list[tuple[str, set[str]]]] = []
    explicit_trees: list[str | None] = []
    for cls_entry in resolved_classes:
        c_trees = list(cls_entry["rules"]["talent_trees"])
        combined_talent_trees.extend(c_trees)
        tree_pairs: list[tuple[str, set[str]]] = []
        for tree in c_trees:
            tree_name = str(tree.get("name") or "").strip()
            if not tree_name:
                continue
            tree_talent_lows = {
                str(t.get("name") or "").strip().casefold()
                for t in (tree.get("talents") or [])
                if str(t.get("name") or "").strip()
            }
            tree_pairs.append((tree_name, tree_talent_lows))
        class_tree_maps.append(tree_pairs)

        raw_explicit_tree = cls_entry.get("talent_tree")
        resolved_explicit_tree: str | None = None
        if raw_explicit_tree:
            exp_low = str(raw_explicit_tree).strip().casefold()
            for t_name, _ in tree_pairs:
                if t_name.casefold() == exp_low:
                    resolved_explicit_tree = t_name
                    break
        explicit_trees.append(resolved_explicit_tree)

    # Attribute each selected talent to one owning class so shared trees (e.g. Fighter on
    # Warrior + Gladiator/Berserker) do not double-count base class talents into advanced classes.
    assigned_talents: list[list[str]] = [[] for _ in resolved_classes]
    claimed_indices: set[int] = set()
    primary_claimed_tree: list[str | None] = list(explicit_trees)

    for idx_cls, cls_entry in enumerate(resolved_classes):
        c_talent_slots = (int(cls_entry["level"]) + 1) // 2
        tree_pairs = class_tree_maps[idx_cls]
        exp_tree = explicit_trees[idx_cls]
        target_tree_lows: set[str] | None = None
        if exp_tree:
            for t_name, t_lows in tree_pairs:
                if t_name == exp_tree:
                    target_tree_lows = t_lows
                    break
        else:
            for t_name, t_lows in tree_pairs:
                if any(
                    i not in claimed_indices and selected_talents[i].casefold() in t_lows
                    for i in range(len(selected_talents))
                ):
                    primary_claimed_tree[idx_cls] = t_name
                    target_tree_lows = t_lows
                    break

        if target_tree_lows is not None:
            for i, tal_name in enumerate(selected_talents):
                if len(assigned_talents[idx_cls]) >= c_talent_slots:
                    break
                if i not in claimed_indices and tal_name.casefold() in target_tree_lows:
                    assigned_talents[idx_cls].append(tal_name)
                    claimed_indices.add(i)

    # Pass 2: assign any leftover talents (over-budget or multi-tree conflicts)
    for i, tal_name in enumerate(selected_talents):
        if i in claimed_indices:
            continue
        tal_low = tal_name.casefold()
        target_idx: int | None = None
        for idx_cls in range(len(resolved_classes)):
            pref_tree = primary_claimed_tree[idx_cls]
            if pref_tree and any(
                t_name == pref_tree and tal_low in t_lows
                for t_name, t_lows in class_tree_maps[idx_cls]
            ):
                target_idx = idx_cls
                break
        if target_idx is None:
            for idx_cls in range(len(resolved_classes)):
                if any(tal_low in t_lows for _, t_lows in class_tree_maps[idx_cls]):
                    target_idx = idx_cls
                    break
        if target_idx is not None:
            assigned_talents[target_idx].append(tal_name)
            claimed_indices.add(i)

    talents_by_class: list[dict[str, Any]] = []
    for idx_cls, cls_entry in enumerate(resolved_classes):
        assigned_lows = {t.casefold() for t in assigned_talents[idx_cls]}
        c_selected_count = len(assigned_talents[idx_cls])
        used_trees: list[str] = []
        for tree_name, tree_talent_lows in class_tree_maps[idx_cls]:
            if any(t_low in tree_talent_lows for t_low in assigned_lows):
                if tree_name not in used_trees:
                    used_trees.append(tree_name)

        selected_tree = explicit_trees[idx_cls] or (
            used_trees[0] if used_trees else None
        )
        c_talent_slots = (int(cls_entry["level"]) + 1) // 2
        c_is_advanced = cls_entry["rules"].get("class_tier") == "advanced"
        cls_entry["talent_slots"] = c_talent_slots
        cls_entry["talents_selected"] = c_selected_count
        cls_entry["selected_talent_tree"] = selected_tree
        cls_entry["used_talent_trees"] = used_trees
        cls_entry["bonus_technick_slots"] = (
            0 if c_is_advanced else int(cls_entry["level"]) // 2
        )
        talents_by_class.append(
            {
                "class_id": cls_entry["class_id"],
                "class_name": cls_entry["class_name"],
                "level": int(cls_entry["level"]),
                "slots_total": c_talent_slots,
                "selected_count": c_selected_count,
                "selected_talent_tree": selected_tree,
                "used_talent_trees": used_trees,
                "assigned_talents": list(assigned_talents[idx_cls]),
            }
        )

    # 3. Equipment & Armour calculations
    raw_inventory = _pick("equipment") or _pick("inventory") or []
    inventory_items: list[dict[str, Any]] = []
    if isinstance(raw_inventory, Iterable) and not isinstance(
        raw_inventory, (str, bytes)
    ):
        for item in raw_inventory:
            if isinstance(item, Mapping) and str(item.get("name") or "").strip():
                qty = max(1, int(item.get("quantity", 1) or 1))
                cost_each = parse_cost_value(item.get("cost"))
                raw_bulk = item.get("bulk")
                has_explicit_bulk = raw_bulk is not None and str(raw_bulk).strip() not in {
                    "",
                    "-",
                }
                bulk_each = parse_bulk_value(
                    raw_bulk if raw_bulk is not None else item.get("bulk_value")
                )
                cat_low = str(item.get("category") or "General Equipment").strip().casefold()
                if "shield" in cat_low:
                    if not has_explicit_bulk and (item.get("size") or bulk_each == 0.0):
                        bulk_each = classify_shield_for_wielder(
                            item, race_rules["size"], final_attributes["str"]
                        )["bulk"]
                else:
                    weapon_class = classify_weapon_for_wielder(
                        item, race_rules["size"]
                    )
                    if bulk_each == 0.0 and weapon_class["is_light"]:
                        bulk_each = 0.1
                inventory_items.append(
                    {
                        **dict(item),
                        "name": str(item["name"]).strip(),
                        "category": str(
                            item.get("category") or "General Equipment"
                        ).strip(),
                        "quantity": qty,
                        "cost_value": cost_each,
                        "bulk_value": round(bulk_each, 2),
                        "equipped": bool(item.get("equipped", False)),
                    }
                )

    def _is_armour_category(cat_low: str) -> bool:
        return "armour" in cat_low or "armor" in cat_low

    def _is_shield_category(cat_low: str) -> bool:
        return "shield" in cat_low

    equipped_armour: dict[str, Any] | None = None
    equipped_shield: dict[str, Any] | None = None
    equipped_weapons: list[dict[str, Any]] = []

    for item in inventory_items:
        if not item.get("equipped"):
            continue
        cat_low = item["category"].casefold()
        if _is_armour_category(cat_low) and equipped_armour is None:
            equipped_armour = item
        elif _is_shield_category(cat_low) and equipped_shield is None:
            equipped_shield = item
        elif cat_low in WEAPON_CATEGORIES:
            equipped_weapons.append(item)

    # Check Armour Proficiency & Armour Check Penalty
    armour_ref_bonus = 0
    armour_dr = 0
    armour_max_agi: int | None = None
    effective_acp = 0
    is_proficient_in_equipped_armour = True

    if equipped_armour is not None:
        cat_low = equipped_armour["category"].casefold()
        armour_ref_bonus = parse_cost_value(
            equipped_armour.get("reflex_bonus"))
        armour_dr = parse_cost_value(equipped_armour.get("damage_reduction"))

        raw_max_agi = equipped_armour.get("max_agility_bonus")
        if raw_max_agi is not None and str(raw_max_agi).strip() not in {"", "-"}:
            m_agi = _INT_RE.search(str(raw_max_agi))
            if m_agi:
                armour_max_agi = int(m_agi.group(0))

        raw_acp = equipped_armour.get("armour_check_penalty")
        parsed_acp = 0
        if raw_acp is not None:
            m_acp = _INT_RE.search(str(raw_acp))
            if m_acp:
                parsed_acp = abs(int(m_acp.group(0)))

        if "light" in cat_low:
            is_proficient_in_equipped_armour = (
                "armour proficiency (light)" in all_tech_counts
            )
        elif "heavy" in cat_low:
            is_proficient_in_equipped_armour = (
                "armour proficiency (heavy)" in all_tech_counts
            )
        elif "mystic" in cat_low:
            is_proficient_in_equipped_armour = (
                "armour proficiency (mystic)" in all_tech_counts
            )

        # Armour Proficiency waives armour check penalty
        if not is_proficient_in_equipped_armour:
            effective_acp = parsed_acp

    has_slow_and_steady = any(
        str(t.get("name") or "").strip().casefold() == "slow and steady"
        for t in race_rules["traits"]
    )
    raw_play_early = _pick("play_state") or {}
    play_early_map = raw_play_early if isinstance(raw_play_early, Mapping) else {}
    raw_active_ids = play_early_map.get("active_effect_ids") or []
    active_effect_ids = [
        str(eid).strip()
        for eid in (
            raw_active_ids
            if isinstance(raw_active_ids, Iterable)
            and not isinstance(raw_active_ids, (str, bytes))
            else []
        )
        if str(eid).strip()
    ]
    eligible_equipped_items: list[dict[str, Any]] = []
    if equipped_armour is not None:
        eligible_equipped_items.append(equipped_armour)
    if equipped_shield is not None:
        eligible_equipped_items.append(equipped_shield)
    for item in inventory_items:
        if not item.get("equipped"):
            continue
        c_low = str(item.get("category") or "").casefold()
        if _is_armour_category(c_low) or _is_shield_category(c_low):
            continue
        eligible_equipped_items.append(item)

    effect_eval = evaluate_technick_and_talent_effects(
        level=level,
        all_technicks=all_technicks,
        selected_talents=selected_talents,
        technicks_catalog=technicks_catalog,
        talent_trees=combined_talent_trees,
        equipped_items=eligible_equipped_items,
        known_skill_names=[str(s["name"]) for s in canonical_skills],
        int_mod=attribute_modifiers["int"],
        active_effect_ids=active_effect_ids,
        unarmed_without_shield=(not equipped_weapons and not equipped_shield),
        proficient_in_equipped_armour=bool(
            equipped_armour and is_proficient_in_equipped_armour
        ),
        equipped_armour_category=str(equipped_armour.get("category") or "")
        if equipped_armour
        else "",
        has_slow_and_steady=has_slow_and_steady,
    )
    eff_totals = effect_eval["totals"]
    eff_flags = effect_eval["flags"]

    if armour_max_agi is not None:
        armour_max_agi += int(eff_totals["armour_max_agi"])
    armour_ref_bonus += int(eff_totals["armour_ref"])
    armour_dr += int(eff_totals["armour_dr"]) + int(eff_totals["dr"])

    # 4. Step 5 Derived Statistics (HP, MP, Defences, Break Threshold, Speed, Hero Points, Init)
    vit_mod = attribute_modifiers["vit"]
    agi_mod = attribute_modifiers["agi"]
    mnd_mod = attribute_modifiers["mnd"]
    int_mod = attribute_modifiers["int"]
    str_mod = attribute_modifiers["str"]

    raw_misc = _pick("misc_modifiers") or {}
    misc_map = raw_misc if isinstance(raw_misc, Mapping) else {}
    misc_hp = int(misc_map.get("hp", 0) or 0)
    misc_mp = int(misc_map.get("mp", 0) or 0)
    misc_ref = int(misc_map.get("ref", 0) or 0)
    misc_fort = int(misc_map.get("fort", 0) or 0)
    misc_will = int(misc_map.get("will", 0) or 0)
    misc_threshold = int(misc_map.get("break_threshold", 0) or 0)

    lv1_hp = max(1, int(class_rules["base_hp"]) + vit_mod)
    per_lvl_hp = max(1, int(class_rules["hp_per_level"]) + vit_mod)
    extra_level_hp = (int(starting_class["level"]) - 1) * per_lvl_hp
    for mc in resolved_classes[1:]:
        mc_hp_per_lvl = max(1, int(mc["rules"]["hp_per_level"]) + vit_mod)
        extra_level_hp += int(mc["level"]) * mc_hp_per_lvl
    technick_hp = int(eff_totals["hp"])
    computed_max_hp = lv1_hp + extra_level_hp + technick_hp + misc_hp

    lv1_mp = max(0, int(class_rules["base_mp"]) + mnd_mod)
    per_lvl_mp = max(1, int(class_rules["mp_per_level"]) + mnd_mod)
    extra_level_mp = (int(starting_class["level"]) - 1) * per_lvl_mp
    for mc in resolved_classes[1:]:
        mc_mp_per_lvl = max(1, int(mc["rules"]["mp_per_level"]) + mnd_mod)
        extra_level_mp += int(mc["level"]) * mc_mp_per_lvl
    technick_mp = int(eff_totals["mp"])
    computed_max_mp = max(0, lv1_mp + extra_level_mp + technick_mp + misc_mp)

    # Half-Elven Elven Heritage (+2 to chosen defence)
    elven_heritage_choice = (
        str(_pick("elven_heritage_defence", "will")).strip().casefold()
    )
    if elven_heritage_choice not in {"ref", "fort", "will"}:
        elven_heritage_choice = "will"

    race_ref = int(race_rules["defence_bonuses"]["ref"]) + (
        2 if race_rules["has_elven_heritage"] and elven_heritage_choice == "ref" else 0
    )
    race_fort = int(race_rules["defence_bonuses"]["fort"]) + (
        2 if race_rules["has_elven_heritage"] and elven_heritage_choice == "fort" else 0
    )
    race_will = int(race_rules["defence_bonuses"]["will"]) + (
        2 if race_rules["has_elven_heritage"] and elven_heritage_choice == "will" else 0
    )

    class_ref = max(int(c["rules"]["defence_bonuses"]["ref"]) for c in resolved_classes)
    class_fort = max(int(c["rules"]["defence_bonuses"]["fort"]) for c in resolved_classes)
    class_will = max(int(c["rules"]["defence_bonuses"]["will"]) for c in resolved_classes)

    effect_ref = int(eff_totals["ref"])
    effect_fort = int(eff_totals["fort"])
    effect_will = int(eff_totals["will"])

    effective_agi_for_ref = (
        min(agi_mod, armour_max_agi) if armour_max_agi is not None else agi_mod
    )

    reflex_defence = (
        10
        + level
        + effective_agi_for_ref
        + class_ref
        + race_ref
        + armour_ref_bonus
        + effect_ref
        + misc_ref
    )
    fortitude_defence = (
        10 + level + vit_mod + class_fort + race_fort + effect_fort + misc_fort
    )
    will_defence = (
        10 + level + mnd_mod + class_will + race_will + effect_will + misc_will
    )

    break_threshold = (
        fortitude_defence + int(eff_totals["break_threshold"]) + misc_threshold
    )

    base_init_die = int(class_rules["init_die"])
    init_die_sides = step_down_init_die(
        base_init_die, int(eff_totals["init_die_steps"])
    )
    init_die_str = f"d{init_die_sides}"
    hero_points_max = calculate_hero_points(level, has_heroic=False) + int(
        eff_totals["hero_points"]
    )

    has_orc_resilient = any(
        str(t.get("name") or "").strip().casefold() == "resilient"
        for t in race_rules["traits"]
    )
    second_wind_heal = (
        max(1, computed_max_hp // 4)
        + ((5 + (level // 2)) if has_orc_resilient else 0)
        + int(eff_totals["second_wind_heal"])
    )
    second_wind_uses = 1 + int(eff_totals["second_wind_uses"])
    effective_speed = max(
        1, int(race_rules["base_speed"]) + int(eff_totals["speed"]))

    base_senses = str(race_rules["special_senses"] or "").strip()
    sense_parts = [s.strip() for s in base_senses.split(",") if s.strip() and s.strip().lower() != "none"]
    for extra_sense in eff_totals.get("senses") or []:
        if extra_sense not in sense_parts:
            sense_parts.append(extra_sense)
    merged_special_senses = ", ".join(sense_parts) if sense_parts else "None"

    # 5. Step 6 Skills Calculation
    skill_focus_count = all_tech_counts.get("skill focus", 0)

    trained_skill_slots = (
        max(1, int(class_rules["base_trained_skills"]) + int_mod)
        + int(race_rules["bonus_trained_skills"])
        + int(eff_totals["skill_slots"])
    )

    raw_trained_skills = _pick("trained_skills") or []
    trained_skills_list = [
        str(s).strip()
        for s in (
            raw_trained_skills
            if isinstance(raw_trained_skills, Iterable)
            and not isinstance(raw_trained_skills, (str, bytes))
            else []
        )
        if str(s).strip()
    ]
    trained_skills_lower = {s.casefold() for s in trained_skills_list}

    raw_focused_skills = _pick("focused_skills") or []
    focused_skills_list = [
        str(s).strip()
        for s in (
            raw_focused_skills
            if isinstance(raw_focused_skills, Iterable)
            and not isinstance(raw_focused_skills, (str, bytes))
            else []
        )
        if str(s).strip()
    ]
    focused_skills_lower = {s.casefold() for s in focused_skills_list}

    eligible_class_skills_lower = {
        s.casefold()
        for s in [
            *(
                sk_name
                for c in resolved_classes
                for sk_name in c["rules"]["class_skills"]
            ),
            *race_rules["racial_class_skills"],
        ]
    }

    has_bard_educated = bool(eff_flags["untrained_lore"])
    has_agile_manoeuvres = bool(eff_flags["unarmed_agi"])
    half_level = level // 2

    computed_skills: list[dict[str, Any]] = []
    for sk in canonical_skills:
        s_name = sk["name"]
        s_low = s_name.casefold()
        raw_attr = str(sk.get("attribute") or "Str")
        attr_key = normalize_attribute_key(raw_attr) or "str"

        # Agile Manoeuvres lets Unarmed use Agi in place of Str
        if s_low == "unarmed" and has_agile_manoeuvres and agi_mod > str_mod:
            attr_key = "agi"

        attr_mod = attribute_modifiers[attr_key]
        is_class_skill = s_low in eligible_class_skills_lower
        is_trained = s_low in trained_skills_lower
        is_focused = is_trained and (s_low in focused_skills_lower)
        trained_bonus = 5 if is_trained else 0
        focus_bonus = 5 if is_focused else 0
        racial_bonus = int(race_rules["skill_bonuses"].get(s_name, 0))

        talent_skill_map = eff_totals["talent_skill_bonuses"]
        tech_skill_map = eff_totals["technick_skill_bonuses"]
        talent_bonus = (
            int(talent_skill_map.get(s_low, 0))
            + (int(talent_skill_map.get("lore", 0))
               if s_low.startswith("lore") else 0)
            + (
                int(talent_skill_map.get("perform", 0))
                if s_low.startswith("perform")
                else 0
            )
        )
        technick_skill_bonus = (
            int(tech_skill_map.get(s_low, 0))
            + (int(tech_skill_map.get("lore", 0))
               if s_low.startswith("lore") else 0)
            + (
                int(tech_skill_map.get("perform", 0))
                if s_low.startswith("perform")
                else 0
            )
        )
        can_use_untrained = not bool(sk["trained_only"]) or is_trained
        if s_low.startswith("lore") and has_bard_educated:
            can_use_untrained = True
            if not is_trained:
                talent_bonus += 5
            elif not is_focused:
                talent_bonus += 2

        acp_penalty = effective_acp if sk["armour_check_penalty"] else 0
        total_mod = (
            half_level
            + attr_mod
            + trained_bonus
            + focus_bonus
            + racial_bonus
            + talent_bonus
            + technick_skill_bonus
            - acp_penalty
        )

        if is_trained and not is_class_skill and eligible_class_skills_lower:
            warnings.append(
                f"Skill '{
                    s_name}' is trained but is not on your class skill list."
            )

        computed_skills.append(
            {
                "name": s_name,
                "attribute": attr_key.upper(),
                "class_skill": is_class_skill,
                "trained": is_trained,
                "focused": is_focused,
                "trained_only": bool(sk["trained_only"]),
                "can_use": can_use_untrained,
                "armour_check_penalty": bool(sk["armour_check_penalty"]),
                "acp_applied": -acp_penalty if acp_penalty else 0,
                "modifier": total_mod,
                "breakdown": {
                    "half_level": half_level,
                    "attribute_mod": attr_mod,
                    "trained_bonus": trained_bonus,
                    "focus_bonus": focus_bonus,
                    "racial_bonus": racial_bonus,
                    "talent_bonus": talent_bonus,
                    "technick_bonus": technick_skill_bonus,
                    "acp_penalty": -acp_penalty if acp_penalty else 0,
                },
                "description": sk.get("description", ""),
            }
        )

    if len(trained_skills_list) > trained_skill_slots:
        warnings.append(
            f"Selected {len(trained_skills_list)} trained skills, exceeding limit of {
                trained_skill_slots
            }."
        )
    if len(focused_skills_list) > skill_focus_count:
        warnings.append(
            f"Selected {
                len(focused_skills_list)
            } Skill Focus skills, but Skill Focus technick is taken {
                skill_focus_count
            } time(s)."
        )
    if len(character_technicks) > character_technick_slots:
        warnings.append(
            f"Selected {
                len(character_technicks)
            } character technick(s), exceeding limit of {character_technick_slots}."
        )
    if len(class_bonus_technicks) > class_bonus_technick_slots:
        warnings.append(
            f"Selected {
                len(class_bonus_technicks)
            } class bonus technick(s), exceeding limit of {class_bonus_technick_slots}."
        )
    elif class_bonus_technicks:
        # Verify each selected bonus technick can be assigned to a class pool
        # that grants it, respecting each class's floor(level / 2) capacity.
        slot_pools: list[set[str]] = []
        for cls_entry in resolved_classes:
            cap = int(cls_entry["level"]) // 2
            if cap <= 0:
                continue
            pool_norms = {
                str(p).rstrip("*").strip().casefold()
                for p in (cls_entry.get("bonus_technicks_pool") or [])
                if str(p).strip()
            }
            for _ in range(cap):
                slot_pools.append(pool_norms)

        def _pool_accepts(pool: set[str], pick_norm: str) -> bool:
            if not pool:
                return True
            if pick_norm in pool:
                return True
            if pick_norm == "weapon proficiency" and any(
                p.startswith("weapon proficiency") for p in pool
            ):
                return True
            if pick_norm.startswith("weapon proficiency") and "weapon proficiency" in pool:
                return True
            return False

        pick_norms = [
            str(t).rstrip("*").strip().casefold() for t in class_bonus_technicks
        ]
        slot_owner: list[int] = [-1] * len(slot_pools)

        def _try_match(pick_idx: int, visited: set[int]) -> bool:
            p_norm = pick_norms[pick_idx]
            for s_idx, pool in enumerate(slot_pools):
                if s_idx in visited or not _pool_accepts(pool, p_norm):
                    continue
                visited.add(s_idx)
                if slot_owner[s_idx] == -1 or _try_match(slot_owner[s_idx], visited):
                    slot_owner[s_idx] = pick_idx
                    return True
            return False

        unassignable = False
        for idx_pick in range(len(pick_norms)):
            if not _try_match(idx_pick, set()):
                unassignable = True
                break
        if unassignable:
            warnings.append(
                "Selected class bonus technick(s) cannot be assigned within each "
                "class's bonus technick pool and level capacity."
            )
    if len(selected_talents) > talent_slots:
        warnings.append(
            f"Selected {len(selected_talents)} talent(s), exceeding limit of {
                talent_slots
            }."
        )
    for tc in talents_by_class:
        c_label = tc["class_name"] or "Class"
        used_trees = tc.get("used_talent_trees") or []
        chosen_tree = tc.get("selected_talent_tree")
        if len(used_trees) > 1:
            warnings.append(
                f"Selected talents from multiple {c_label} talent trees "
                f"({', '.join(used_trees)}). Each class is restricted to 1 talent tree."
            )
        elif (
            chosen_tree
            and len(used_trees) == 1
            and used_trees[0].casefold() != str(chosen_tree).casefold()
        ):
            warnings.append(
                f"Selected {c_label} talents from '{used_trees[0]}', which conflicts "
                f"with chosen talent tree '{chosen_tree}'. Each class is restricted to 1 talent tree."
            )
    if is_multiclass:
        for tc in talents_by_class:
            if tc["selected_count"] > tc["slots_total"]:
                warnings.append(
                    f"Selected {tc['selected_count']} {tc['class_name']} talent(s), "
                    f"exceeding {tc['class_name']} limit of {tc['slots_total']}."
                )
        if technicks_catalog:
            tech_by_name = {
                str(t.get("name") or "").strip().casefold(): t
                for t in technicks_catalog
                if isinstance(t, Mapping) and str(t.get("name") or "").strip()
            }
            for mc in resolved_classes[1:]:
                chosen_st = mc.get("starting_technick_choice")
                if not chosen_st:
                    continue
                matched_tech = tech_by_name.get(str(chosen_st).casefold())
                if matched_tech and matched_tech.get("prerequisites"):
                    prereq_res = evaluate_prerequisites(
                        matched_tech.get("prerequisites"),
                        level=level,
                        final_attributes=final_attributes,
                        trained_skills=trained_skills_list,
                        active_technicks=[
                            t for t in all_technicks if t.casefold() != str(chosen_st).casefold()
                        ],
                        selected_talents=selected_talents,
                    )
                    if not prereq_res["met"]:
                        warnings.append(
                            f"Multiclass starting technick '{chosen_st}' ({mc['class_name']}) "
                            f"does not meet prerequisites."
                        )

    # 5b. Advanced Class prerequisites & level-cap warnings (non-blocking for GM waivers)
    talent_trees_lookup: dict[str, set[str]] = {}
    for tree in combined_talent_trees:
        if not isinstance(tree, Mapping):
            continue
        t_key = str(tree.get("name") or "").strip().casefold()
        if not t_key:
            continue
        talent_trees_lookup.setdefault(t_key, set()).update(
            str(t.get("name") or "").strip().casefold()
            for t in (tree.get("talents") or [])
            if isinstance(t, Mapping) and str(t.get("name") or "").strip()
        )

    def _get_min_level_req(c_rules_map: Mapping[str, Any]) -> int:
        if c_rules_map.get("class_tier") != "advanced":
            return 0
        reqs_raw = c_rules_map.get("requirements")
        if not isinstance(reqs_raw, Mapping):
            return 0
        raw_min = reqs_raw.get("min_level")
        if isinstance(raw_min, bool) or raw_min is None:
            return 0
        try:
            return max(0, int(raw_min))
        except (TypeError, ValueError):
            return 0

    for cls_entry in resolved_classes:
        c_rules = cls_entry["rules"]
        if c_rules.get("class_tier") != "advanced":
            continue
        c_label = cls_entry["class_name"] or c_rules.get("name") or "Advanced Class"
        c_max_lvl = int(c_rules.get("max_level") or 10)
        if int(cls_entry["level"]) > c_max_lvl:
            warnings.append(
                f"{c_label} level ({cls_entry['level']}) exceeds maximum Advanced Class level of {c_max_lvl}."
            )
        req_min_level = _get_min_level_req(c_rules)
        prior_level = (
            sum(
                int(other["level"])
                for other in resolved_classes
                if other is not cls_entry
                and _get_min_level_req(other["rules"]) < req_min_level
            )
            if req_min_level > 0
            else level
        )
        adv_eval = evaluate_advanced_class_requirements(
            c_rules,
            level=prior_level,
            trained_skills=trained_skills_list,
            active_technicks=all_technicks,
            selected_talents=selected_talents,
            talent_trees_by_name=talent_trees_lookup,
            focused_skills=focused_skills_list,
        )
        for req_item in adv_eval["items"]:
            if req_item["kind"] != "special" and not req_item["met"]:
                if req_item["kind"] == "level":
                    warnings.append(
                        f"{c_label} prerequisite not met: {req_item['text']} "
                        f"(have {prior_level} prior base/lower-tier levels before taking {c_label})."
                    )
                else:
                    warnings.append(
                        f"{c_label} prerequisite not met: {req_item['text']}."
                    )

    # 6. Spellbook & Performance capacity (Arcane Study & Bardic Study)
    arcane_study_count = all_tech_counts.get("arcane study", 0)
    bardic_study_count = all_tech_counts.get("bardic study", 0)
    max_spells_known = arcane_study_count * max(1, 1 + int_mod)
    max_performances_known = bardic_study_count * max(1, 1 + int_mod)

    raw_spells = _pick("spells") or _pick("known_spells") or []
    known_spells = [
        str(s).strip()
        for s in (
            raw_spells
            if isinstance(raw_spells, Iterable)
            and not isinstance(raw_spells, (str, bytes))
            else []
        )
        if str(s).strip()
    ]
    raw_perfs = _pick("performances") or _pick("known_performances") or []
    known_performances = [
        str(p).strip()
        for p in (
            raw_perfs
            if isinstance(raw_perfs, Iterable)
            and not isinstance(raw_perfs, (str, bytes))
            else []
        )
        if str(p).strip()
    ]
    if len(known_spells) > max_spells_known:
        warnings.append(
            f"Selected {len(known_spells)} spell(s), exceeding Arcane Study limit of {
                max_spells_known
            }."
        )
    if len(known_performances) > max_performances_known:
        warnings.append(
            f"Selected {
                len(known_performances)
            } performance(s), exceeding Bardic Study limit of {max_performances_known}."
        )

    # 7. Equipment Gold & Bulk
    raw_gold_override = _pick("starting_gold_override")
    computed_starting_gold = calculate_starting_gold(class_rules["starting_gold"], level)
    starting_gold = computed_starting_gold
    if raw_gold_override is not None and not isinstance(raw_gold_override, bool):
        try:
            starting_gold = max(0, int(raw_gold_override))
        except (TypeError, ValueError):
            starting_gold = computed_starting_gold
    gold_spent = sum(item["cost_value"] * item["quantity"]
                     for item in inventory_items)
    gold_remaining = starting_gold - gold_spent
    if gold_remaining < 0:
        warnings.append(
            f"Equipment cost ({gold_spent} gp) exceeds starting gold ({
                starting_gold
            } gp)."
        )
    if not bool(_pick("allow_uncommon_gear")):
        non_common = [
            item["name"]
            for item in inventory_items
            if item.get("availability")
            and str(item["availability"]).strip().casefold() != "common"
        ]
        if non_common:
            if level == 1:
                warnings.append(
                    f"Level 1 characters are restricted to Common gear ({
                        ', '.join(non_common)
                    })."
                )
            else:
                warnings.append(
                    f"Higher-availability gear ({
                        ', '.join(non_common)
                    }) requires GM discretion when starting above 1st level."
                )

    bulk_total = round(
        sum(item["bulk_value"] * item["quantity"] for item in inventory_items),
        2,
    )
    bulk_limit = max(1, 5 + str_mod + int(eff_totals["bulk_limit"]))

    # 8. Languages & Bio
    linguist_count = all_tech_counts.get("linguist", 0)
    bonus_language_slots = max(0, int_mod) + \
        (linguist_count * max(1, 1 + int_mod))
    raw_extra_langs = _pick("bonus_languages") or _pick("languages") or []
    extra_langs = [
        str(l).strip()
        for l in (
            raw_extra_langs
            if isinstance(raw_extra_langs, Iterable)
            and not isinstance(raw_extra_langs, (str, bytes))
            else []
        )
        if str(l).strip()
    ]
    all_languages: list[str] = list(race_rules["known_languages"])
    for lang in extra_langs:
        if lang not in all_languages:
            all_languages.append(lang)

    raw_bio = _pick("bio") or {}
    bio_map = raw_bio if isinstance(raw_bio, Mapping) else {}
    bio = {
        "ethos": str(_pick("ethos") or bio_map.get("ethos") or "").strip(),
        "gender": str(_pick("gender") or bio_map.get("gender") or "").strip(),
        "age": str(_pick("age") or bio_map.get("age") or "").strip(),
        "height": str(_pick("height") or bio_map.get("height") or "").strip(),
        "weight": str(_pick("weight") or bio_map.get("weight") or "").strip(),
        "eye_colour": str(
            _pick("eye_colour") or bio_map.get("eye_colour") or ""
        ).strip(),
        "skin_colour": str(
            _pick("skin_colour") or bio_map.get("skin_colour") or ""
        ).strip(),
        "hair_colour": str(
            _pick("hair_colour") or bio_map.get("hair_colour") or ""
        ).strip(),
        "deity": str(_pick("deity") or bio_map.get("deity") or "").strip(),
        "background": str(
            _pick("background") or bio_map.get("background") or ""
        ).strip(),
        "notes": str(_pick("notes") or bio_map.get("notes") or "").strip(),
        "languages": all_languages,
        "bonus_language_slots": bonus_language_slots,
    }

    # 9. Live Play Tracker State
    raw_play = _pick("play_state") or {}
    play_map = raw_play if isinstance(raw_play, Mapping) else {}

    raw_hp_curr = play_map.get("hp_current", _pick("hp_current"))
    hp_current = (
        min(computed_max_hp, max(0, int(raw_hp_curr)))
        if raw_hp_curr is not None
        else computed_max_hp
    )
    raw_mp_curr = play_map.get("mp_current", _pick("mp_current"))
    mp_current = (
        min(computed_max_mp, max(0, int(raw_mp_curr)))
        if raw_mp_curr is not None
        else computed_max_mp
    )
    raw_break_step = play_map.get("break_gauge", _pick("break_gauge", 0))
    break_gauge = min(0, max(-5, int(raw_break_step or 0)))
    raw_hp_pips = play_map.get(
        "hero_points_current", _pick("hero_points_current"))
    hero_points_current = (
        min(hero_points_max, max(0, int(raw_hp_pips)))
        if raw_hp_pips is not None
        else hero_points_max
    )
    raw_gold_curr = play_map.get("gold_current", _pick("gold_current"))
    gold_current = (
        max(0, int(raw_gold_curr))
        if raw_gold_curr is not None
        else max(0, gold_remaining)
    )
    raw_sw_used = play_map.get(
        "second_wind_used", _pick("second_wind_used", 0))
    second_wind_used = min(second_wind_uses, max(0, int(raw_sw_used or 0)))
    raw_xp_curr = play_map.get("xp_current", _pick("xp_current"))
    progression = calculate_xp_progress(level, raw_xp_curr)

    raw_aeons = _pick("aeons") or []
    bound_aeons: list[str] = []
    if isinstance(raw_aeons, Iterable) and not isinstance(raw_aeons, (str, bytes)):
        for a in raw_aeons:
            cleaned_a = str(a).strip()[:120]
            if cleaned_a and cleaned_a not in bound_aeons:
                bound_aeons.append(cleaned_a)
                if len(bound_aeons) >= 50:
                    break
    summoner_level = 0
    has_aeon_feature = False
    for c in resolved_classes:
        c_name_low = str(c["class_name"] or "").strip().casefold()
        if c_name_low == "summoner":
            summoner_level = max(summoner_level, int(c["level"]))
            has_aeon_feature = True
        for feat in c["rules"].get("class_features") or []:
            if "aeon" in str(feat.get("name") or "").casefold():
                has_aeon_feature = True
                summoner_level = max(summoner_level, int(c["level"]))
    can_summon_aeons = has_aeon_feature or len(bound_aeons) > 0

    raw_feature_uses = play_map.get("feature_uses")
    feature_uses: dict[str, dict[str, Any]] = {}
    if isinstance(raw_feature_uses, Mapping):
        for f_key, f_val in raw_feature_uses.items():
            if len(feature_uses) >= 100:
                break
            key_str = str(f_key).strip()[:200]
            if not key_str or not isinstance(f_val, Mapping):
                continue
            raw_max = f_val.get("max", 1)
            raw_used = f_val.get("used", 0)
            if isinstance(raw_max, bool) or isinstance(raw_used, bool):
                continue
            try:
                f_max = min(12, max(1, int(raw_max or 1)))
                f_used = min(f_max, max(0, int(raw_used or 0)))
            except (TypeError, ValueError):
                continue
            f_reset = str(f_val.get("reset") or "day").strip().lower()
            if f_reset not in {"encounter", "day", "custom"}:
                f_reset = "day"
            feature_uses[key_str] = {
                "used": f_used,
                "max": f_max,
                "reset": f_reset,
            }

    raw_pinned_features = play_map.get("pinned_features") or []
    pinned_features: list[str] = []
    if isinstance(raw_pinned_features, Iterable) and not isinstance(
        raw_pinned_features, (str, bytes)
    ):
        for pf in raw_pinned_features:
            cleaned_pf = str(pf).strip()[:200]
            if cleaned_pf and cleaned_pf not in pinned_features:
                pinned_features.append(cleaned_pf)
                if len(pinned_features) >= 100:
                    break

    raw_active_aeon = play_map.get("active_aeon")
    active_aeon: dict[str, Any] | None = None
    if isinstance(raw_active_aeon, Mapping) and str(raw_active_aeon.get("name") or "").strip():
        raw_a_hp = raw_active_aeon.get("hp_current", 0)
        raw_a_mp = raw_active_aeon.get("mp_current", 0)
        try:
            aeon_hp = 0 if isinstance(raw_a_hp, bool) else max(0, int(raw_a_hp or 0))
        except (TypeError, ValueError):
            aeon_hp = 0
        try:
            aeon_mp = 0 if isinstance(raw_a_mp, bool) else max(0, int(raw_a_mp or 0))
        except (TypeError, ValueError):
            aeon_mp = 0
        raw_turns = raw_active_aeon.get("turns_remaining")
        aeon_turns: int | None = None
        if raw_turns is not None and not isinstance(raw_turns, bool):
            try:
                aeon_turns = max(0, int(raw_turns))
            except (TypeError, ValueError):
                aeon_turns = None
        active_aeon = {
            "name": str(raw_active_aeon["name"]).strip()[:120],
            "hp_current": aeon_hp,
            "mp_current": aeon_mp,
            "turns_remaining": aeon_turns,
            "summoned": bool(raw_active_aeon.get("summoned", True)),
        }

    classes_summary_list = [
        {
            "class_id": c["class_id"],
            "class_name": c["class_name"],
            "class_tier": c["rules"].get("class_tier", "base"),
            "max_level": int(c["rules"].get("max_level", MAX_BUILDER_LEVEL)),
            "level": int(c["level"]),
            "is_starting": bool(c["is_starting"]),
            "talent_slots": int(c["talent_slots"]),
            "talents_selected": int(c["talents_selected"]),
            "selected_talent_tree": c.get("selected_talent_tree"),
            "bonus_technick_slots": int(c["bonus_technick_slots"]),
            "starting_technick_choice": c["starting_technick_choice"],
            "available_starting_technicks": list(c["available_starting_technicks"]),
            "bonus_technicks_pool": list(c["bonus_technicks_pool"]),
        }
        for c in resolved_classes
    ]
    class_summary_str = (
        " / ".join(
            f"{c['class_name'] or 'Class'} {c['level']}" for c in classes_summary_list
        )
        if is_multiclass
        else class_rules["name"]
    )

    return {
        "level": level,
        "race_name": race_rules["name"],
        "class_name": class_rules["name"],
        "class_summary": class_summary_str,
        "is_multiclass": is_multiclass,
        "classes": classes_summary_list,
        "attribute_method": generation_method,
        "racial_attribute_choice": flexible_attr_choice,
        "elven_heritage_defence": elven_heritage_choice,
        "attributes": final_attributes,
        "attribute_modifiers": attribute_modifiers,
        "attributes_detail": attributes_detail,
        "attribute_generation": {
            "method": generation_method,
            "point_buy": point_buy_info,
            "standard_array_valid": standard_array_ok,
            "milestones_reached": reached_milestones,
            "milestone_selections": milestone_selections,
            "level_increases_allowed": expected_inc_count,
            "level_increases_used": used_inc_count,
        },
        "stats": {
            "max_hp": computed_max_hp,
            "hp_current": hp_current,
            "lv1_hp": lv1_hp,
            "per_level_hp": per_lvl_hp,
            "technick_hp_bonus": technick_hp,
            "max_mp": computed_max_mp,
            "mp_current": mp_current,
            "lv1_mp": lv1_mp,
            "per_level_mp": per_lvl_mp,
            "technick_mp_bonus": technick_mp,
            "defences": {
                "ref": reflex_defence,
                "fort": fortitude_defence,
                "will": will_defence,
                "breakdown": {
                    "base": 10,
                    "level": level,
                    "agi_mod": effective_agi_for_ref,
                    "vit_mod": vit_mod,
                    "mnd_mod": mnd_mod,
                    "class": {
                        "ref": class_ref,
                        "fort": class_fort,
                        "will": class_will,
                    },
                    "race": {
                        "ref": race_ref,
                        "fort": race_fort,
                        "will": race_will,
                    },
                    "armour_ref": armour_ref_bonus,
                    "technick": {
                        "ref": effect_ref,
                        "fort": effect_fort,
                        "will": effect_will,
                    },
                    "misc": {
                        "ref": misc_ref,
                        "fort": misc_fort,
                        "will": misc_will,
                    },
                },
            },
            "break_threshold": break_threshold,
            "break_gauge": break_gauge,
            "damage_reduction": armour_dr,
            "init_die": init_die_str,
            "init_die_sides": init_die_sides,
            "speed": effective_speed,
            "size": race_rules["size"],
            "special_senses": merged_special_senses,
            "hero_points_max": hero_points_max,
            "hero_points_current": hero_points_current,
            "second_wind_heal": second_wind_heal,
            "second_wind_uses": second_wind_uses,
            "second_wind_used": second_wind_used,
        },
        "skills": {
            "slots_total": trained_skill_slots,
            "slots_used": len(trained_skills_list),
            "slots_remaining": trained_skill_slots - len(trained_skills_list),
            "focus_slots_total": skill_focus_count,
            "focus_slots_used": len(focused_skills_list),
            "trained_skills": trained_skills_list,
            "focused_skills": focused_skills_list,
            "list": computed_skills,
        },
        "technicks": {
            "starting": starting_technicks,
            "character_slots_total": character_technick_slots,
            "character_selected": character_technicks,
            "class_bonus_slots_total": class_bonus_technick_slots,
            "class_bonus_selected": class_bonus_technicks,
            "bonus_pool": combined_bonus_technicks_pool,
            "all": all_technicks,
        },
        "talents": {
            "slots_total": talent_slots,
            "selected": selected_talents,
            "by_class": talents_by_class,
        },
        "effects": effect_eval["effects"],
        "spellbook": {
            "arcane_study_count": arcane_study_count,
            "max_spells_known": max_spells_known,
            "spells": known_spells,
            "bardic_study_count": bardic_study_count,
            "max_performances_known": max_performances_known,
            "performances": known_performances,
            "aeons": bound_aeons,
            "can_summon_aeons": can_summon_aeons,
            "summoner_level": summoner_level,
        },
        "equipment": {
            "starting_gold": starting_gold,
            "gold_spent": gold_spent,
            "gold_remaining": gold_remaining,
            "gold_current": gold_current,
            "bulk_total": bulk_total,
            "bulk_limit": bulk_limit,
            "items": inventory_items,
            "equipped_armour": equipped_armour,
            "equipped_shield": equipped_shield,
            "equipped_shield_block": (
                get_shield_block_summary(
                    equipped_shield,
                    {
                        "stats": {"size": race_rules["size"]},
                        "attributes": final_attributes,
                        "technicks": {"all": all_technicks},
                        "skills": {"list": computed_skills},
                        "effects": effect_eval["effects"],
                    },
                )
                if equipped_shield is not None
                else None
            ),
            "shield_proficient": has_shield_proficiency(all_technicks),
            "equipped_weapons": equipped_weapons,
            "effective_acp": effective_acp,
        },
        "bio": bio,
        "progression": progression,
        "play_state": {
            "hp_current": hp_current,
            "mp_current": mp_current,
            "break_gauge": break_gauge,
            "hero_points_current": hero_points_current,
            "second_wind_used": second_wind_used,
            "gold_current": gold_current,
            "xp_current": progression["xp_current"],
            "active_effect_ids": active_effect_ids,
            "dual_wielding": bool(play_early_map.get("dual_wielding")),
            "feature_uses": feature_uses,
            "pinned_features": pinned_features,
            "active_aeon": active_aeon,
        },
        "warnings": warnings,
    }


__all__ = [
    "ATTRIBUTES",
    "ATTRIBUTE_ALIASES",
    "ATTRIBUTE_INCREASE_LEVELS",
    "ATTRIBUTE_NAMES",
    "CANONICAL_SKILLS",
    "DEFAULT_ATTRIBUTE_CAP",
    "DUAL_WIELD_BASE_PENALTY",
    "DUAL_WIELD_TIER_PENALTIES",
    "INIT_DIE_STEPS",
    "LEVEL_XP_THRESHOLDS",
    "LORE_SUBSKILLS",
    "MAX_BUILDER_LEVEL",
    "MELEE_WEAPON_CATEGORIES",
    "MIN_CHARACTER_LEVEL",
    "OVERSIZED_STR_ONE_HANDED_THRESHOLD",
    "PERFORM_SUBSKILLS",
    "POINT_BUY_BUDGET",
    "POINT_BUY_COSTS",
    "POINT_BUY_MAX_SCORE",
    "POINT_BUY_MIN_SCORE",
    "RANGED_WEAPON_CATEGORIES",
    "SHIELD_NON_PROFICIENT_CHECK_PENALTY",
    "SHIELD_NON_PROFICIENT_CUMULATIVE_PENALTY",
    "SHIELD_PROFICIENT_CUMULATIVE_PENALTY",
    "SHIELD_STR_ONE_HANDED_THRESHOLD",
    "SIZE_RANKS",
    "STANDARD_ARRAY",
    "WEAPON_CATEGORIES",
    "build_canonical_skills_catalog",
    "calculate_attribute_modifier",
    "calculate_character_sheet",
    "calculate_hero_points",
    "calculate_point_buy_cost",
    "calculate_starting_gold",
    "calculate_xp_progress",
    "can_wield_oversized_one_handed",
    "classify_shield_for_wielder",
    "classify_weapon_for_wielder",
    "evaluate_advanced_class_requirements",
    "evaluate_prerequisites",
    "expand_class_skill_names",
    "get_shield_block_summary",
    "get_shield_hands_required",
    "get_size_rank",
    "can_dual_wield_equipped_weapons",
    "get_dual_wield_summary",
    "get_weapon_attack_summary",
    "get_weapon_hands_required",
    "has_shield_proficiency",
    "normalize_attribute_key",
    "parse_bulk_value",
    "parse_class_rules",
    "parse_cost_value",
    "parse_race_rules",
    "parse_signed_bonus",
    "roll_attribute_pairs",
    "step_down_init_die",
    "validate_standard_array",
    "xp_threshold_for_level",
]
