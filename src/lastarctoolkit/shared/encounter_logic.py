"""Shared encounter difficulty rules, CR/XP tables, and combatant helpers."""

from __future__ import annotations

import random
import re
from collections.abc import Iterable, Sequence
from typing import Any
from uuid import UUID

# Last Arc CR-to-XP progression (CR 1..25 -> CR * 200 XP)
CR_XP_TABLE: dict[str, int] = {
    "1/8": 25,
    "1/4": 50,
    "1/3": 65,
    "1/2": 100,
    "1": 200,
    "2": 400,
    "3": 600,
    "4": 800,
    "5": 1000,
    "6": 1200,
    "7": 1400,
    "8": 1600,
    "9": 1800,
    "10": 2000,
    "11": 2200,
    "12": 2400,
    "13": 2600,
    "14": 2800,
    "15": 3000,
    "16": 3200,
    "17": 3400,
    "18": 3600,
    "19": 3800,
    "20": 4000,
    "21": 4200,
    "22": 4400,
    "23": 4600,
    "24": 4800,
    "25": 5000,
}

# Last Arc Encounter Design Rule Constants
STANDARD_PARTY_SIZE = 4
ENCOUNTER_CR_DIVISOR = 3.0
MAX_BALANCED_APL_DELTA = 3.0
MAX_ENEMY_LEVEL_ABOVE_APL = 5.0
MIN_ENEMY_LEVEL_BELOW_APL = 3.0
XP_PER_CR = 200

_INT_PATTERN = re.compile(r"[-+]?\d+")


def resolve_uuid(value: UUID | str) -> UUID:
    """Coerce *value* into a :class:`~uuid.UUID` instance."""

    return value if isinstance(value, UUID) else UUID(str(value).strip())


def parse_cr_value(cr: str | int | float | None) -> float:
    """Convert a Challenge Rating string (e.g. ``'1/2'``, ``'4'``) to a float."""

    if cr is None:
        return 0.0
    if isinstance(cr, (int, float)):
        return float(cr)
    text = str(cr).strip()
    if not text:
        return 0.0
    if "/" in text:
        parts = text.split("/", 1)
        try:
            num = float(parts[0].strip())
            den = float(parts[1].strip())
            return num / den if den != 0 else 0.0
        except ValueError:
            return 0.0
    try:
        return float(text)
    except ValueError:
        match = _INT_PATTERN.search(text)
        return float(match.group(0)) if match else 0.0


def parse_xp_value(
    xp: str | int | None,
    cr: str | int | float | None = None,
) -> int:
    """Parse an XP value from a statblock string or fall back to its CR XP table value."""

    if isinstance(xp, int):
        return max(0, xp)
    if isinstance(xp, str) and xp.strip():
        cleaned = xp.replace(",", "").strip()
        match = _INT_PATTERN.search(cleaned)
        if match:
            return max(0, int(match.group(0)))

    if cr is not None:
        cr_key = str(cr).strip()
        if cr_key in CR_XP_TABLE:
            return CR_XP_TABLE[cr_key]
        numeric_cr = parse_cr_value(cr)
        if numeric_cr > 0:
            rounded_key = str(int(round(numeric_cr)))
            if rounded_key in CR_XP_TABLE:
                return CR_XP_TABLE[rounded_key]
            return int(round(numeric_cr * XP_PER_CR))
    return 0


def parse_stat_int(raw: str | int | None, default: int = 0) -> int:
    """Extract the leading integer from a stat string such as ``'52'`` or ``'+5'``."""

    if raw is None:
        return default
    if isinstance(raw, int):
        return raw
    match = _INT_PATTERN.search(str(raw))
    return int(match.group(0)) if match else default


def _extract_monster_fields(
    monster_item: Any,
) -> tuple[str, Any, Any, Any]:
    """Extract ``(name, cr_raw, xp_raw, level_raw)`` from an ORM Monster or dict."""

    if isinstance(monster_item, dict):
        header = monster_item.get("header") or {}
        m_name = str(monster_item.get("name", "Unknown"))
        m_cr_raw = monster_item.get("cr", header.get("cr"))
        m_xp_raw = monster_item.get("xp", header.get("xp"))
        m_level_raw = monster_item.get("level", header.get("level"))
        return m_name, m_cr_raw, m_xp_raw, m_level_raw

    return (
        str(getattr(monster_item, "name", "Unknown")),
        getattr(monster_item, "challenge_rating", None),
        getattr(monster_item, "experience", None),
        getattr(monster_item, "level", None),
    )


def calculate_encounter_difficulty(
    monsters_with_counts: Iterable[tuple[Any, int]],
    *,
    player_count: int = STANDARD_PARTY_SIZE,
    player_levels: Sequence[int] | None = None,
) -> dict[str, Any]:
    """Calculate Last Arc encounter balance against Average Party Level (APL).

    Rules:
    1. Base APL is the average of the party's character levels.
    2. Party size adjustment assumes 4 players: reduce APL by 1 per missing
       player (< 4) or increase APL by 1 per additional player (> 4).
    3. Sum the CR of all enemies in the encounter and divide by 3
       (``encounter_score = total_cr / 3``).
    4. As long as ``encounter_score <= effective_apl + 3``, the party should
       be able to prevail; higher values are increasingly challenging.
    5. No single enemy should be more than 5 levels above the APL, nor too far
       below the APL to pose a challenge.
    """

    resolved_count = max(1, int(player_count or STANDARD_PARTY_SIZE))
    if player_levels:
        levels = [
            max(1, int(lv)) for lv in player_levels if lv is not None
        ]
    else:
        levels = []
    if not levels:
        levels = [1] * resolved_count
    elif len(levels) < resolved_count:
        levels = levels + [levels[-1]] * (resolved_count - len(levels))
    else:
        levels = levels[:resolved_count]

    base_apl = sum(levels) / len(levels)
    party_size_adjustment = resolved_count - STANDARD_PARTY_SIZE
    effective_apl = base_apl + party_size_adjustment

    total_monsters = 0
    total_xp = 0
    total_cr = 0.0
    max_enemy_level = 0.0
    min_enemy_level: float | None = None
    overleveled_enemies: list[str] = []
    underleveled_enemies: list[str] = []
    distinct_active_names: set[str] = set()

    for monster_item, count in monsters_with_counts:
        qty = max(0, int(count))
        if qty <= 0:
            continue
        m_name, m_cr_raw, m_xp_raw, m_level_raw = _extract_monster_fields(
            monster_item
        )

        m_cr = parse_cr_value(m_cr_raw)
        m_xp = parse_xp_value(m_xp_raw, m_cr_raw)
        m_level = (
            parse_cr_value(m_level_raw)
            if m_level_raw is not None and str(m_level_raw).strip()
            else m_cr
        )

        distinct_active_names.add(m_name)
        total_monsters += qty
        total_cr += m_cr * qty
        total_xp += m_xp * qty

        if m_level > max_enemy_level:
            max_enemy_level = m_level
        if min_enemy_level is None or m_level < min_enemy_level:
            min_enemy_level = m_level

        if m_level > effective_apl + MAX_ENEMY_LEVEL_ABOVE_APL:
            if m_name not in overleveled_enemies:
                overleveled_enemies.append(m_name)
        elif m_level < effective_apl - MIN_ENEMY_LEVEL_BELOW_APL:
            if m_name not in underleveled_enemies:
                underleveled_enemies.append(m_name)

    xp_per_player = total_xp // resolved_count if resolved_count > 0 else 0
    encounter_score = total_cr / ENCOUNTER_CR_DIVISOR
    apl_delta = encounter_score - effective_apl

    # Score thresholds relative to effective_apl (where score = total_cr / 3)
    easy_score = max(0.25, effective_apl - 1.0)
    moderate_score = max(0.5, effective_apl)
    hard_score = max(1.0, effective_apl + 1.5)
    deadly_score = max(1.5, effective_apl + MAX_BALANCED_APL_DELTA)

    if total_monsters == 0 or total_cr <= 0:
        difficulty = "trivial"
    elif encounter_score > deadly_score or bool(overleveled_enemies):
        difficulty = "deadly"
    elif encounter_score > hard_score:
        difficulty = "hard"
    elif encounter_score >= moderate_score:
        difficulty = "moderate"
    elif encounter_score >= easy_score:
        difficulty = "easy"
    else:
        difficulty = "trivial"

    warnings: list[str] = []
    if overleveled_enemies:
        names_str = ", ".join(overleveled_enemies)
        warnings.append(
            f"Enemy level exceeds APL + {int(MAX_ENEMY_LEVEL_ABOVE_APL)} cap: {names_str}."
        )
    if encounter_score > effective_apl + MAX_BALANCED_APL_DELTA:
        warnings.append(
            f"Encounter score ({round(encounter_score, 2)}) exceeds adjusted APL ({round(effective_apl, 2)}) by more than {int(MAX_BALANCED_APL_DELTA)}."
        )
    if (
        underleveled_enemies
        and total_monsters > 0
        and len(underleveled_enemies) == len(distinct_active_names)
    ):
        warnings.append(
            "All enemies are significantly below the party's APL and may offer little challenge."
        )

    cr_thresholds = {
        "easy": round(easy_score * ENCOUNTER_CR_DIVISOR, 2),
        "moderate": round(moderate_score * ENCOUNTER_CR_DIVISOR, 2),
        "hard": round(hard_score * ENCOUNTER_CR_DIVISOR, 2),
        "deadly": round(deadly_score * ENCOUNTER_CR_DIVISOR, 2),
    }
    xp_thresholds = {
        key: int(round(cr_val * XP_PER_CR))
        for key, cr_val in cr_thresholds.items()
    }

    return {
        "player_count": resolved_count,
        "player_levels": levels,
        "average_party_level": round(base_apl, 2),
        "party_size_adjustment": party_size_adjustment,
        "effective_apl": round(effective_apl, 2),
        "total_monsters": total_monsters,
        "total_cr": round(total_cr, 2),
        "encounter_score": round(encounter_score, 2),
        "effective_cr": round(encounter_score, 2),
        "apl_delta": round(apl_delta, 2),
        "max_balanced_score": round(
            effective_apl + MAX_BALANCED_APL_DELTA, 2
        ),
        "is_balanced": (
            total_monsters > 0
            and encounter_score <= effective_apl + MAX_BALANCED_APL_DELTA
            and not overleveled_enemies
        ),
        "max_enemy_level": round(max_enemy_level, 2),
        "min_enemy_level": (
            round(min_enemy_level, 2) if min_enemy_level is not None else 0.0
        ),
        "overleveled_enemies": overleveled_enemies,
        "underleveled_enemies": underleveled_enemies,
        "warnings": warnings,
        "total_xp": total_xp,
        "xp_per_player": xp_per_player,
        "difficulty": difficulty,
        "cr_thresholds": cr_thresholds,
        "thresholds": xp_thresholds,
    }


def build_combatant_instances(
    encounter_monsters: Iterable[Any],
    characters: Iterable[Any] = (),
    *,
    roll_initiative: bool = False,
) -> list[dict[str, Any]]:
    """Build initiative-sorted combatant dictionaries from campaign characters and encounter monsters."""

    combatants: list[dict[str, Any]] = []

    for char in characters:
        init_mod = parse_stat_int(getattr(char, "init_bonus", None), default=0)
        init_val = (
            random.randint(1, 20) + init_mod
            if roll_initiative
            else 10 + init_mod
        )
        raw_hp = getattr(char, "max_hp", None)
        raw_mp = getattr(char, "max_mp", None)
        hp_max = raw_hp if raw_hp is not None else 24
        mp_max = raw_mp if raw_mp is not None else 10
        combatants.append(
            {
                "instance_id": f"character-{char.id}",
                "type": "character",
                "ref_id": str(char.id),
                "name": char.name,
                "level": char.level,
                "initiative": init_val,
                "init_modifier": init_mod,
                "hp_current": hp_max,
                "hp_max": hp_max,
                "mp_current": mp_max,
                "mp_max": mp_max,
                "conditions": [],
                "notes": "",
                "is_defeated": False,
            }
        )

    for em in encounter_monsters:
        monster = getattr(em, "monster", None)
        count = int(getattr(em, "count", 0) or 0)
        if monster is None or count <= 0:
            continue
        base_name = getattr(em, "custom_name", None) or monster.name
        hp_max = max(1, parse_stat_int(monster.hit_points, default=10))
        mp_max = max(0, parse_stat_int(monster.magic_points, default=0))
        init_mod = parse_stat_int(monster.initiative, default=0)

        for idx in range(1, count + 1):
            display_name = f"{base_name} #{idx}" if count > 1 else base_name
            init_val = (
                random.randint(1, 20) + init_mod
                if roll_initiative
                else 10 + init_mod
            )
            combatants.append(
                {
                    "instance_id": f"monster-{monster.id}-{idx}",
                    "type": "monster",
                    "ref_id": monster.id,
                    "name": display_name,
                    "cr": monster.challenge_rating,
                    "initiative": init_val,
                    "init_modifier": init_mod,
                    "hp_current": hp_max,
                    "hp_max": hp_max,
                    "mp_current": mp_max,
                    "mp_max": mp_max,
                    "defences": {
                        "ref": monster.reflex,
                        "fort": monster.fortitude,
                        "will": monster.will,
                        "dr": monster.damage_reduction,
                    },
                    "conditions": [],
                    "notes": getattr(em, "notes", None) or "",
                    "is_defeated": False,
                }
            )

    combatants.sort(
        key=lambda c: (int(c.get("initiative", 0)), str(c.get("name", ""))),
        reverse=True,
    )
    return combatants


__all__ = [
    "CR_XP_TABLE",
    "ENCOUNTER_CR_DIVISOR",
    "MAX_BALANCED_APL_DELTA",
    "MAX_ENEMY_LEVEL_ABOVE_APL",
    "MIN_ENEMY_LEVEL_BELOW_APL",
    "STANDARD_PARTY_SIZE",
    "XP_PER_CR",
    "build_combatant_instances",
    "calculate_encounter_difficulty",
    "parse_cr_value",
    "parse_stat_int",
    "parse_xp_value",
    "resolve_uuid",
]
