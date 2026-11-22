"""Shared encounter difficulty rules, CR/XP tables, and combatant helpers."""

from __future__ import annotations

import math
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
MAX_PARTY_SIZE = 20
MAX_CHARACTER_LEVEL = 25
MAX_MONSTER_COUNT = 100
MAX_ROSTER_ENTRIES = 100
ENCOUNTER_CR_DIVISOR = 3.0
MAX_BALANCED_APL_DELTA = 3.0
MAX_ENEMY_LEVEL_ABOVE_APL = 5.0
MIN_ENEMY_LEVEL_BELOW_APL = 3.0
XP_PER_CR = 200

# Last Arc Initiative System Constants (lowest roll is fastest; d4 fastest .. d12 slowest)
VALID_INIT_DICE: tuple[int, ...] = (4, 6, 8, 10, 12)
MIN_INIT_DIE = 4
MAX_INIT_DIE = 12
DEFAULT_INIT_DIE = 8

_INT_PATTERN = re.compile(r"[-+]?\d+")
_DIE_PATTERN = re.compile(r"d\s*(\d+)", re.IGNORECASE)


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


_FRACTIONAL_CR_KEYS: tuple[tuple[float, str], ...] = (
    (1.0 / 8.0, "1/8"),
    (1.0 / 4.0, "1/4"),
    (1.0 / 3.0, "1/3"),
    (1.0 / 2.0, "1/2"),
)


def _normalize_cr_table_key(cr: str | int | float) -> str | None:
    cr_key = str(cr).strip()
    if cr_key in CR_XP_TABLE:
        return cr_key
    numeric_cr = parse_cr_value(cr)
    if numeric_cr <= 0:
        return None
    for frac_val, frac_key in _FRACTIONAL_CR_KEYS:
        if math.isclose(numeric_cr, frac_val, abs_tol=1e-2):
            return frac_key
    nearest_int = round(numeric_cr)
    if nearest_int >= 1 and math.isclose(numeric_cr, nearest_int, abs_tol=1e-6):
        int_key = str(int(nearest_int))
        if int_key in CR_XP_TABLE:
            return int_key
    return None


def parse_xp_value(
    xp: str | int | None,
    cr: str | float | None = None,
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
        table_key = _normalize_cr_table_key(cr)
        if table_key is not None:
            return CR_XP_TABLE[table_key]
        numeric_cr = parse_cr_value(cr)
        if numeric_cr > 0:
            return round(numeric_cr * XP_PER_CR)
    return 0


def parse_stat_int(raw: str | int | None, default: int = 0) -> int:
    """Extract the leading integer from a stat string such as ``'52'`` or ``'+5'``."""

    if raw is None:
        return default
    if isinstance(raw, int):
        return raw
    match = _INT_PATTERN.search(str(raw))
    return int(match.group(0)) if match else default


def parse_init_die(
    raw: str | int | None,
    default: int = DEFAULT_INIT_DIE,
) -> int:
    """Parse a Last Arc initiative die (e.g. ``'d6'``, ``'1d8.'``, ``'d12'``) into die sides.

    Last Arc uses a lowest-is-fastest initiative system where combatants roll
    their initiative die (``d4`` through ``d12``). Values outside ``4..12`` are
    clamped to :data:`MIN_INIT_DIE`..:data:`MAX_INIT_DIE`.
    """

    if raw is None:
        return default
    if isinstance(raw, int):
        if raw <= 0:
            return default
        return min(MAX_INIT_DIE, max(MIN_INIT_DIE, raw))

    text = str(raw).strip()
    if not text:
        return default

    die_match = _DIE_PATTERN.search(text)
    if die_match:
        sides = int(die_match.group(1))
        if sides <= 0:
            return default
        return min(MAX_INIT_DIE, max(MIN_INIT_DIE, sides))

    if text.startswith(("+", "-")):
        return default

    int_match = _INT_PATTERN.search(text)
    if int_match:
        val = int(int_match.group(0))
        if val > 0:
            return min(MAX_INIT_DIE, max(MIN_INIT_DIE, val))

    return default


def format_init_die(
    raw: str | int | None,
    default: int = DEFAULT_INIT_DIE,
) -> str:
    """Return canonical ``'d<N>'`` notation for an initiative die value."""

    return f"d{parse_init_die(raw, default=default)}"


def roll_init_die(
    raw: str | int | None,
    *,
    roll_initiative: bool = True,
    rng: Any = None,
) -> int:
    """Roll a Last Arc initiative die (`1..sides`), or return its passive midpoint (`sides // 2`)."""

    sides = parse_init_die(raw)
    if roll_initiative:
        roller = getattr(rng, "randint", random.randint)
        return int(roller(1, sides))
    return max(1, sides // 2)


def extract_agi_score(entity: Any, default: int = 0) -> int:
    """Extract the Agility (`agi`) score from a :class:`Monster`, :class:`Character`, or dict."""

    if entity is None:
        return default

    def _lookup_agi_in_dict(mapping: Any) -> Any:
        if not isinstance(mapping, dict):
            return None
        for k, v in mapping.items():
            if str(k).strip().casefold() in {"agi", "agility"} and v is not None:
                return v
        return None

    if isinstance(entity, dict):
        direct = _lookup_agi_in_dict(entity)
        if direct is not None:
            return parse_stat_int(direct, default=default)
        from_attrs = _lookup_agi_in_dict(entity.get("attributes"))
        if from_attrs is not None:
            return parse_stat_int(from_attrs, default=default)
        stats = entity.get("statistics")
        if isinstance(stats, dict):
            from_stats = _lookup_agi_in_dict(stats.get("attributes"))
            if from_stats is not None:
                return parse_stat_int(from_stats, default=default)
        extra_data = entity.get("data")
        if isinstance(extra_data, dict):
            from_data = _lookup_agi_in_dict(extra_data)
            if from_data is None:
                from_data = _lookup_agi_in_dict(extra_data.get("attributes"))
            if from_data is not None:
                return parse_stat_int(from_data, default=default)
        return default

    direct_attr = getattr(entity, "agi", None)
    if direct_attr is not None:
        return parse_stat_int(direct_attr, default=default)

    attrs = getattr(entity, "attributes", None)
    from_attrs = _lookup_agi_in_dict(attrs)
    if from_attrs is not None:
        return parse_stat_int(from_attrs, default=default)

    extra_data = getattr(entity, "data", None)
    if isinstance(extra_data, dict):
        from_data = _lookup_agi_in_dict(extra_data)
        if from_data is None:
            from_data = _lookup_agi_in_dict(extra_data.get("attributes"))
        if from_data is not None:
            return parse_stat_int(from_data, default=default)

    return default


def extract_init_die(entity: Any, default: int = DEFAULT_INIT_DIE) -> int:
    """Extract the initiative die sides from a :class:`Monster`, :class:`Character`, or dict.

    Maps directly to ``Monster.initiative`` (DB column ``init``) and
    ``Character.init_bonus`` / ``Character.base_class.initiative``.
    """

    if entity is None:
        return default

    if isinstance(entity, dict):
        header = entity.get("header")
        header_dict = header if isinstance(header, dict) else {}
        extra_data = entity.get("data")
        data_dict = extra_data if isinstance(extra_data, dict) else {}
        candidates = (
            entity.get("init_die"),
            entity.get("init"),
            header_dict.get("init"),
            entity.get("init_bonus"),
            entity.get("class_initiative"),
            data_dict.get("init_die"),
            data_dict.get("init"),
            data_dict.get("initiative"),
            entity.get("initiative")
            if isinstance(entity.get("initiative"), str)
            else None,
            header_dict.get("initiative"),
        )
    else:
        base_class = getattr(entity, "base_class", None)
        class_init = (
            getattr(base_class, "initiative", None)
            if base_class is not None
            else None
        )
        extra_data = getattr(entity, "data", None)
        data_dict = extra_data if isinstance(extra_data, dict) else {}
        candidates = (
            getattr(entity, "init_die", None),
            getattr(entity, "initiative", None),
            getattr(entity, "init", None),
            getattr(entity, "init_bonus", None),
            class_init,
            data_dict.get("init_die"),
            data_dict.get("init"),
            data_dict.get("initiative"),
        )

    for candidate in candidates:
        if candidate is None:
            continue
        parsed = parse_init_die(candidate, default=-1)
        if parsed > 0:
            return parsed

    return default


def sort_combatants_by_initiative(
    combatants: Iterable[dict[str, Any]],
    *,
    coin_flip: bool = False,
    rng: Any = None,
) -> list[dict[str, Any]]:
    """Sort combatants in Last Arc turn order:

    1. Lowest ``initiative`` result acts first (ascending).
    2. On a tie, the combatant with the higher ``agi`` score acts first (descending).
    3. If still tied, flip a coin when *coin_flip* is ``True``, or fall back to name order.
    """

    coin_fn = getattr(rng, "random", random.random)
    items = list(combatants)
    items.sort(
        key=lambda c: (
            int(c.get("initiative", DEFAULT_INIT_DIE)),
            -int(c.get("agi", extract_agi_score(c, default=0))),
            float(coin_fn()) if coin_flip else 0.0,
            str(c.get("name", "")),
        )
    )
    return items


def roll_all_initiatives(
    combatants: Iterable[dict[str, Any]],
    *,
    group_initiative: bool = False,
    rng: Any = None,
) -> list[dict[str, Any]]:
    """Re-roll initiative for all *combatants* using their ``init_die`` and sort in ascending order."""

    items = [dict(c) for c in combatants]
    group_monster_roll: int | None = None

    if group_initiative:
        monster_dice = [
            extract_init_die(c)
            for c in items
            if c.get("type") == "monster" and not c.get("is_defeated", False)
        ]
        if monster_dice:
            largest_die = max(monster_dice)
            group_monster_roll = roll_init_die(
                largest_die, roll_initiative=True, rng=rng
            )

    for item in items:
        die_sides = extract_init_die(item)
        item["init_die"] = f"d{die_sides}"
        if group_initiative and item.get("type") == "monster" and group_monster_roll is not None:
            item["initiative"] = group_monster_roll
        else:
            item["initiative"] = roll_init_die(
                die_sides, roll_initiative=True, rng=rng
            )

    return sort_combatants_by_initiative(items, coin_flip=True, rng=rng)


def join_combat(
    combatants: Sequence[dict[str, Any]],
    new_combatant: dict[str, Any],
    *,
    roll_initiative: bool = True,
    rng: Any = None,
) -> list[dict[str, Any]]:
    """Add *new_combatant* to an ongoing encounter according to Last Arc Joining Combat rules.

    When a character or creature enters an ongoing encounter, they roll their
    initiative die and act on their initiative result after the combatant with
    the highest initiative result has ended their turn. Joining combat with a
    1/encounter ability active treats the ability as used for that encounter.
    """

    entrant = dict(new_combatant)
    die_sides = extract_init_die(entrant)
    agi_score = extract_agi_score(entrant)
    entrant["init_die"] = f"d{die_sides}"
    entrant["agi"] = agi_score

    if roll_initiative or entrant.get("initiative") is None:
        entrant["initiative"] = roll_init_die(
            die_sides, roll_initiative=roll_initiative, rng=rng
        )
    else:
        entrant["initiative"] = max(1, int(entrant["initiative"]))

    active_abilities = list(entrant.get("active_encounter_abilities") or [])
    if active_abilities:
        used_abilities = list(entrant.get("used_encounter_abilities") or [])
        for ability in active_abilities:
            if ability not in used_abilities:
                used_abilities.append(ability)
        entrant["used_encounter_abilities"] = used_abilities
        entrant["active_encounter_abilities"] = []

    if combatants:
        entrant["joined_mid_round"] = True

    return sort_combatants_by_initiative(
        [*combatants, entrant],
        coin_flip=roll_initiative,
        rng=rng,
    )


def _extract_monster_fields(
    monster_item: Any,
) -> tuple[str, Any, Any, Any]:
    """Extract ``(name, cr_raw, xp_raw, level_raw)`` from an ORM Monster or dict."""

    if isinstance(monster_item, dict):
        raw_header = monster_item.get("header")
        header = raw_header if isinstance(raw_header, dict) else {}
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

    resolved_count = min(
        MAX_PARTY_SIZE, max(1, int(player_count or STANDARD_PARTY_SIZE))
    )
    if player_levels:
        levels = [
            min(MAX_CHARACTER_LEVEL, max(1, int(lv)))
            for lv in list(player_levels)[:MAX_PARTY_SIZE]
            if lv is not None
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
    active_entry_count = 0
    underleveled_entry_count = 0

    for monster_item, count in monsters_with_counts:
        qty = min(MAX_MONSTER_COUNT, max(0, int(count)))
        if qty <= 0:
            continue
        m_name, m_cr_raw, m_xp_raw, m_level_raw = _extract_monster_fields(
            monster_item)

        m_cr = parse_cr_value(m_cr_raw)
        m_xp = parse_xp_value(m_xp_raw, m_cr_raw)
        m_level = (
            parse_cr_value(m_level_raw)
            if m_level_raw is not None and str(m_level_raw).strip()
            else m_cr
        )

        active_entry_count += 1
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
            underleveled_entry_count += 1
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
            f"Enemy level exceeds APL + {int(MAX_ENEMY_LEVEL_ABOVE_APL)} cap: {
                names_str
            }."
        )
    if encounter_score > effective_apl + MAX_BALANCED_APL_DELTA:
        warnings.append(
            f"Encounter score ({round(encounter_score, 2)}) exceeds adjusted APL ({
                round(effective_apl, 2)
            }) by more than {int(MAX_BALANCED_APL_DELTA)}."
        )
    if (
        underleveled_enemies
        and total_monsters > 0
        and active_entry_count > 0
        and underleveled_entry_count == active_entry_count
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
        key: round(cr_val * XP_PER_CR) for key, cr_val in cr_thresholds.items()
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
        "max_balanced_score": round(effective_apl + MAX_BALANCED_APL_DELTA, 2),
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
    group_initiative: bool = False,
    rng: Any = None,
) -> list[dict[str, Any]]:
    """Build initiative-sorted combatant dictionaries from campaign characters and encounter monsters.

    Follows Last Arc initiative rules:
    - Each player rolls their class/character initiative die (``d4``..``d12``).
    - GM monsters roll their ``init`` attribute die individually, or as a group
      using the creature with the largest initiative die when *group_initiative*
      is ``True``.
    - Combatants act in ascending order (lowest roll goes first, highest last).
    - Ties are broken by higher ``agi`` score, then a coin flip.
    """

    combatants: list[dict[str, Any]] = []

    for char in characters:
        if isinstance(char, dict):
            char_id = char.get("id", "unknown")
            char_name = char.get("name", "Player")
            char_level = char.get("level", 1)
            raw_hp = char.get("max_hp")
            raw_mp = char.get("max_mp")
        else:
            char_id = getattr(char, "id", "unknown")
            char_name = getattr(char, "name", "Player")
            char_level = getattr(char, "level", 1)
            raw_hp = getattr(char, "max_hp", None)
            raw_mp = getattr(char, "max_mp", None)

        die_sides = extract_init_die(char)
        agi_score = extract_agi_score(char)
        init_val = roll_init_die(
            die_sides, roll_initiative=roll_initiative, rng=rng
        )
        hp_max = raw_hp if raw_hp is not None else 24
        mp_max = raw_mp if raw_mp is not None else 10
        combatants.append(
            {
                "instance_id": f"character-{char_id}",
                "type": "character",
                "ref_id": str(char_id),
                "name": char_name,
                "level": char_level,
                "initiative": init_val,
                "init_die": f"d{die_sides}",
                "init_modifier": 0,
                "agi": agi_score,
                "hp_current": hp_max,
                "hp_max": hp_max,
                "mp_current": mp_max,
                "mp_max": mp_max,
                "conditions": [],
                "notes": "",
                "is_defeated": False,
            }
        )

    resolved_monsters: list[tuple[Any, Any, int, int]] = []
    for em in encounter_monsters:
        if isinstance(em, dict):
            monster = em.get("monster") or em
            count = int(em.get("count", 1) or 0)
        else:
            monster = getattr(em, "monster", None)
            count = int(getattr(em, "count", 0) or 0)
        if monster is None or count <= 0:
            continue
        count = min(MAX_MONSTER_COUNT, count)
        die_sides = extract_init_die(monster)
        resolved_monsters.append((em, monster, count, die_sides))

    group_monster_init: int | None = None
    if group_initiative and resolved_monsters:
        largest_monster_die = max(item[3] for item in resolved_monsters)
        group_monster_init = roll_init_die(
            largest_monster_die, roll_initiative=roll_initiative, rng=rng
        )

    for em, monster, count, die_sides in resolved_monsters:
        if isinstance(em, dict):
            custom_name = em.get("custom_name")
            em_notes = em.get("notes") or ""
        else:
            custom_name = getattr(em, "custom_name", None)
            em_notes = getattr(em, "notes", None) or ""

        if isinstance(monster, dict):
            raw_header = monster.get("header")
            header = raw_header if isinstance(raw_header, dict) else {}
            raw_defence = monster.get("defence")
            defence = raw_defence if isinstance(raw_defence, dict) else {}
            monster_id = monster.get("id", monster.get("monster_id", "unknown"))
            monster_name = str(monster.get("name", "Unknown"))
            monster_cr = monster.get("cr", header.get("cr"))
            monster_level = monster.get("level", header.get("level"))
            raw_hp = monster.get("hp", header.get("hp"))
            raw_mp = monster.get("mp", header.get("mp"))
            def_ref = monster.get("ref", defence.get("ref"))
            def_fort = monster.get("fort", defence.get("fort"))
            def_will = monster.get("will", defence.get("will"))
            def_dr = monster.get("dr", defence.get("dr"))
        else:
            monster_id = monster.id
            monster_name = monster.name
            monster_cr = monster.challenge_rating
            monster_level = monster.level
            raw_hp = monster.hit_points
            raw_mp = monster.magic_points
            def_ref = monster.reflex
            def_fort = monster.fortitude
            def_will = monster.will
            def_dr = monster.damage_reduction

        base_name = custom_name or monster_name
        hp_max = max(1, parse_stat_int(raw_hp, default=10))
        mp_max = max(0, parse_stat_int(raw_mp, default=0))
        agi_score = extract_agi_score(monster)

        for idx in range(1, count + 1):
            display_name = f"{base_name} #{idx}" if count > 1 else base_name
            init_val = (
                group_monster_init
                if group_monster_init is not None
                else roll_init_die(
                    die_sides, roll_initiative=roll_initiative, rng=rng
                )
            )
            combatants.append(
                {
                    "instance_id": f"monster-{monster_id}-{idx}",
                    "type": "monster",
                    "ref_id": monster_id,
                    "name": display_name,
                    "cr": monster_cr,
                    "level": monster_level,
                    "initiative": init_val,
                    "init_die": f"d{die_sides}",
                    "init_modifier": 0,
                    "agi": agi_score,
                    "hp_current": hp_max,
                    "hp_max": hp_max,
                    "mp_current": mp_max,
                    "mp_max": mp_max,
                    "defences": {
                        "ref": def_ref,
                        "fort": def_fort,
                        "will": def_will,
                        "dr": def_dr,
                    },
                    "conditions": [],
                    "notes": em_notes,
                    "is_defeated": False,
                }
            )

    return sort_combatants_by_initiative(
        combatants, coin_flip=roll_initiative, rng=rng
    )


__all__ = [
    "CR_XP_TABLE",
    "DEFAULT_INIT_DIE",
    "ENCOUNTER_CR_DIVISOR",
    "MAX_BALANCED_APL_DELTA",
    "MAX_CHARACTER_LEVEL",
    "MAX_ENEMY_LEVEL_ABOVE_APL",
    "MAX_INIT_DIE",
    "MAX_MONSTER_COUNT",
    "MAX_PARTY_SIZE",
    "MAX_ROSTER_ENTRIES",
    "MIN_ENEMY_LEVEL_BELOW_APL",
    "MIN_INIT_DIE",
    "STANDARD_PARTY_SIZE",
    "VALID_INIT_DICE",
    "XP_PER_CR",
    "build_combatant_instances",
    "calculate_encounter_difficulty",
    "extract_agi_score",
    "extract_init_die",
    "format_init_die",
    "join_combat",
    "parse_cr_value",
    "parse_init_die",
    "parse_stat_int",
    "parse_xp_value",
    "resolve_uuid",
    "roll_all_initiatives",
    "roll_init_die",
    "sort_combatants_by_initiative",
]
