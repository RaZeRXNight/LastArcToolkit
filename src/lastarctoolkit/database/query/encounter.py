"""Create, read, update, and delete queries for Encounters, States, and Monsters."""

from __future__ import annotations

import random
import re
from collections.abc import Iterable, Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from lastarctoolkit.database.models.book_models import Monster
from lastarctoolkit.database.models.web_models import (
    Campaign,
    CampaignEncounter,
    Encounter,
    EncounterMonster,
    EncounterState,
    User,
)
from lastarctoolkit.database.query.monster import (
    get_monster_by_id,
    monster_to_dict,
)

# Last Arc CR-to-XP progression (CR 1..25 -> CR * 200 XP)
_CR_XP_TABLE: dict[str, int] = {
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


def _resolve_uuid(value: UUID | str) -> UUID:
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
        if cr_key in _CR_XP_TABLE:
            return _CR_XP_TABLE[cr_key]
        numeric_cr = parse_cr_value(cr)
        if numeric_cr > 0:
            rounded_key = str(int(round(numeric_cr)))
            if rounded_key in _CR_XP_TABLE:
                return _CR_XP_TABLE[rounded_key]
            return int(round(numeric_cr * 200))
    return 0


def parse_stat_int(raw: str | int | None, default: int = 0) -> int:
    """Extract the leading integer from a stat string such as ``'52'`` or ``'+5'``."""

    if raw is None:
        return default
    if isinstance(raw, int):
        return raw
    match = _INT_PATTERN.search(str(raw))
    return int(match.group(0)) if match else default


def calculate_encounter_difficulty(
    monsters_with_counts: Iterable[tuple[Monster | dict[str, Any], int]],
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

    for monster_item, count in monsters_with_counts:
        qty = max(0, int(count))
        if qty <= 0:
            continue
        if isinstance(monster_item, Monster):
            m_name = monster_item.name
            m_cr_raw = monster_item.challenge_rating
            m_xp_raw = monster_item.experience
            m_level_raw = monster_item.level
        else:
            header = monster_item.get("header") or {}
            m_name = str(monster_item.get("name", "Unknown"))
            m_cr_raw = monster_item.get("cr", header.get("cr"))
            m_xp_raw = monster_item.get("xp", header.get("xp"))
            m_level_raw = monster_item.get("level", header.get("level"))

        m_cr = parse_cr_value(m_cr_raw)
        m_xp = parse_xp_value(m_xp_raw, m_cr_raw)
        m_level = (
            parse_cr_value(m_level_raw)
            if m_level_raw is not None and str(m_level_raw).strip()
            else m_cr
        )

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
        and len(underleveled_enemies) == len({
            m[0].name if isinstance(m[0], Monster) else str(m[0].get("name"))
            for m in monsters_with_counts
            if m[1] > 0
        })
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


def get_encounter_by_id(
    session: Session,
    encounter_id: UUID | str,
) -> Encounter | None:
    """Return the :class:`Encounter` with primary key *encounter_id*, or ``None``."""

    try:
        resolved_id = _resolve_uuid(encounter_id)
    except ValueError:
        return None
    return session.get(Encounter, resolved_id)


def list_encounters(
    session: Session,
    *,
    creator_id: UUID | str | None = None,
    campaign_id: UUID | str | None = None,
) -> list[Encounter]:
    """Return :class:`Encounter` records filtered by *creator_id* and/or *campaign_id*."""

    stmt = select(Encounter)
    if creator_id is not None:
        stmt = stmt.where(Encounter.creator_id == _resolve_uuid(creator_id))
    if campaign_id is not None:
        resolved_campaign_id = _resolve_uuid(campaign_id)
        linked_ids = select(CampaignEncounter.encounter_id).where(
            CampaignEncounter.campaign_id == resolved_campaign_id
        )
        stmt = stmt.where(Encounter.id.in_(linked_ids))

    stmt = stmt.order_by(Encounter.created_at.desc(), Encounter.name.asc())
    return list(session.scalars(stmt).all())


def set_encounter_monsters(
    session: Session,
    encounter: Encounter | UUID | str,
    monsters_data: Iterable[dict[str, Any]],
    *,
    creator_id: UUID | str | None = None,
) -> list[EncounterMonster]:
    """Replace the :class:`EncounterMonster` roster on *encounter*."""

    target = (
        encounter
        if isinstance(encounter, Encounter)
        else get_encounter_by_id(session, encounter)
    )
    if target is None:
        raise ValueError("Encounter not found.")

    resolved_creator_id = (
        _resolve_uuid(creator_id)
        if creator_id is not None
        else target.creator_id
    )

    aggregated: dict[int, dict[str, Any]] = {}
    for entry in monsters_data:
        if not isinstance(entry, dict):
            continue
        raw_monster_id = entry.get("monster_id", entry.get("id"))
        if raw_monster_id is None:
            continue
        monster_id = int(raw_monster_id)
        count = int(entry.get("count", 1))
        if count <= 0:
            continue

        monster = get_monster_by_id(session, monster_id)
        if monster is None:
            raise ValueError(f"Monster with id {monster_id} not found.")

        if monster_id in aggregated:
            aggregated[monster_id]["count"] += count
        else:
            aggregated[monster_id] = {
                "monster": monster,
                "count": count,
                "custom_name": entry.get("custom_name"),
                "notes": entry.get("notes"),
            }

    target.encounter_monsters.clear()
    session.flush()

    for monster_id, item in aggregated.items():
        custom_name = item["custom_name"]
        notes = item["notes"]
        target.encounter_monsters.append(
            EncounterMonster(
                encounter_id=target.id,
                monster_id=monster_id,
                creator_id=resolved_creator_id,
                count=item["count"],
                custom_name=(
                    str(custom_name).strip()
                    if custom_name is not None and str(custom_name).strip()
                    else None
                ),
                notes=(
                    str(notes).strip()
                    if notes is not None and str(notes).strip()
                    else None
                ),
            )
        )

    session.flush()
    return list(target.encounter_monsters)


def upsert_encounter_monster(
    session: Session,
    encounter: Encounter | UUID | str,
    monster_id: int,
    *,
    count: int = 1,
    creator_id: UUID | str | None = None,
    custom_name: str | None = None,
    notes: str | None = None,
) -> EncounterMonster | None:
    """Add, update, or remove (when ``count <= 0``) a single monster on *encounter*."""

    target = (
        encounter
        if isinstance(encounter, Encounter)
        else get_encounter_by_id(session, encounter)
    )
    if target is None:
        raise ValueError("Encounter not found.")

    existing = session.get(EncounterMonster, (target.id, int(monster_id)))
    if count <= 0:
        if existing is not None:
            monster_obj = existing.monster
            session.delete(existing)
            session.flush()
            session.expire(target, ["encounter_monsters", "monsters"])
            if monster_obj is not None:
                session.expire(monster_obj, ["encounter_monsters"])
        return None

    monster = get_monster_by_id(session, int(monster_id))
    if monster is None:
        raise ValueError(f"Monster with id {monster_id} not found.")

    resolved_creator_id = (
        _resolve_uuid(creator_id)
        if creator_id is not None
        else target.creator_id
    )

    if existing is None:
        existing = EncounterMonster(
            encounter=target,
            monster=monster,
            creator_id=resolved_creator_id,
            count=int(count),
            custom_name=custom_name,
            notes=notes,
        )
        session.add(existing)
    else:
        existing.count = int(count)
        if custom_name is not None:
            existing.custom_name = custom_name.strip() or None
        if notes is not None:
            existing.notes = notes.strip() or None

    session.flush()
    return existing


def get_or_create_encounter_state(
    session: Session,
    encounter: Encounter | UUID | str,
) -> EncounterState:
    """Return the :class:`EncounterState` for *encounter*, creating a default one if absent."""

    target = (
        encounter
        if isinstance(encounter, Encounter)
        else get_encounter_by_id(session, encounter)
    )
    if target is None:
        raise ValueError("Encounter not found.")

    if target.state is None:
        target.state = EncounterState(
            encounter_id=target.id,
            status="building",
            round_number=1,
            active_turn_index=0,
            combatants=[],
            log=[],
        )
        session.add(target.state)
        session.flush()

    return target.state


def initialize_encounter_state_from_roster(
    session: Session,
    encounter: Encounter | UUID | str,
    *,
    include_campaign_characters: bool = True,
    roll_initiative: bool = False,
) -> EncounterState:
    """Populate :class:`EncounterState` combatants from the encounter's monsters and campaign party."""

    target = (
        encounter
        if isinstance(encounter, Encounter)
        else get_encounter_by_id(session, encounter)
    )
    if target is None:
        raise ValueError("Encounter not found.")

    state = get_or_create_encounter_state(session, target)
    combatants: list[dict[str, Any]] = []

    if include_campaign_characters:
        seen_char_ids: set[UUID] = set()
        for campaign_link in target.campaign_links:
            campaign = campaign_link.campaign
            if campaign is None:
                continue
            for cc in campaign.campaign_characters:
                if not cc.active or cc.character is None:
                    continue
                if cc.character.id in seen_char_ids:
                    continue
                seen_char_ids.add(cc.character.id)
                char = cc.character
                init_mod = parse_stat_int(char.init_bonus, default=0)
                init_val = (
                    random.randint(1, 20) + init_mod
                    if roll_initiative
                    else 10 + init_mod
                )
                hp_max = char.max_hp if char.max_hp is not None else 24
                mp_max = char.max_mp if char.max_mp is not None else 10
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

    for em in target.encounter_monsters:
        monster = em.monster
        if monster is None or em.count <= 0:
            continue
        base_name = em.custom_name or monster.name
        hp_max = max(1, parse_stat_int(monster.hit_points, default=10))
        mp_max = max(0, parse_stat_int(monster.magic_points, default=0))
        init_mod = parse_stat_int(monster.initiative, default=0)

        for idx in range(1, em.count + 1):
            display_name = (
                f"{base_name} #{idx}" if em.count > 1 else base_name
            )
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
                    "notes": em.notes or "",
                    "is_defeated": False,
                }
            )

    combatants.sort(
        key=lambda c: (int(c.get("initiative", 0)), str(c.get("name", ""))),
        reverse=True,
    )
    state.combatants = combatants
    state.status = "active"
    state.round_number = 1
    state.active_turn_index = 0
    session.flush()
    return state


def update_encounter_state(
    session: Session,
    encounter: Encounter | UUID | str,
    data: dict[str, Any],
) -> EncounterState:
    """Update fields on an :class:`EncounterState` record."""

    state = get_or_create_encounter_state(session, encounter)

    if "status" in data and data["status"] is not None:
        state.status = str(data["status"]).strip()

    if "round_number" in data and data["round_number"] is not None:
        state.round_number = max(1, int(data["round_number"]))

    if "active_turn_index" in data and data["active_turn_index"] is not None:
        state.active_turn_index = max(0, int(data["active_turn_index"]))

    if "combatants" in data and isinstance(data["combatants"], list):
        state.combatants = list(data["combatants"])

    if "log" in data and isinstance(data["log"], list):
        state.log = list(data["log"])

    session.flush()
    return state


def create_encounter(
    session: Session,
    data: dict[str, Any],
    *,
    creator: User | UUID | str | None = None,
    campaign: Campaign | UUID | str | None = None,
) -> Encounter:
    """Create an :class:`Encounter`, its :class:`EncounterState`, and optional monster/campaign links."""

    name = str(data.get("name", "")).strip() or "Untitled Encounter"
    summary = str(data.get("summary", "") or "").strip()
    player_count = max(1, int(data.get("player_count", 4) or 4))

    raw_levels = data.get("player_levels")
    if isinstance(raw_levels, list) and raw_levels:
        player_levels = [max(1, int(lv)) for lv in raw_levels]
    else:
        default_level = max(1, int(data.get("party_level", 1) or 1))
        player_levels = [default_level] * player_count

    creator_id: UUID | None = None
    if creator is not None:
        creator_id = (
            creator.id if isinstance(creator, User) else _resolve_uuid(creator)
        )
    elif data.get("creator_id") is not None:
        creator_id = _resolve_uuid(data["creator_id"])

    encounter = Encounter(
        creator_id=creator_id,
        name=name,
        summary=summary,
        player_count=player_count,
        player_levels=player_levels,
    )
    session.add(encounter)
    session.flush()

    get_or_create_encounter_state(session, encounter)

    raw_monsters = data.get("monsters")
    if isinstance(raw_monsters, list):
        set_encounter_monsters(
            session,
            encounter,
            raw_monsters,
            creator_id=creator_id,
        )

    resolved_campaign = campaign or data.get("campaign_id")
    if resolved_campaign is not None:
        target_campaign = (
            resolved_campaign
            if isinstance(resolved_campaign, Campaign)
            else session.get(Campaign, _resolve_uuid(resolved_campaign))
        )
        if target_campaign is None:
            raise ValueError(f"Campaign '{resolved_campaign}' not found.")
        session.add(
            CampaignEncounter(
                campaign=target_campaign,
                encounter=encounter,
            )
        )
        session.flush()

    return encounter


def update_encounter(
    session: Session,
    encounter: Encounter | UUID | str,
    data: dict[str, Any],
    *,
    actor_id: UUID | str | None = None,
) -> Encounter:
    """Update an :class:`Encounter` record and its monster roster if supplied."""

    target = (
        encounter
        if isinstance(encounter, Encounter)
        else get_encounter_by_id(session, encounter)
    )
    if target is None:
        raise ValueError("Encounter not found.")

    if "name" in data and data["name"] is not None:
        clean_name = str(data["name"]).strip()
        if not clean_name:
            raise ValueError("Encounter 'name' must not be empty.")
        target.name = clean_name

    if "summary" in data:
        target.summary = (
            str(data["summary"]).strip()
            if data["summary"] is not None
            else ""
        )

    if "player_count" in data and data["player_count"] is not None:
        target.player_count = max(1, int(data["player_count"]))

    if "player_levels" in data and isinstance(data["player_levels"], list):
        target.player_levels = [
            max(1, int(lv)) for lv in data["player_levels"]
        ]
    elif "party_level" in data and data["party_level"] is not None:
        lvl = max(1, int(data["party_level"]))
        target.player_levels = [lvl] * target.player_count

    if "monsters" in data and isinstance(data["monsters"], list):
        set_encounter_monsters(
            session,
            target,
            data["monsters"],
            creator_id=actor_id or target.creator_id,
        )

    if "state" in data and isinstance(data["state"], dict):
        update_encounter_state(session, target, data["state"])

    session.flush()
    return target


def delete_encounter(
    session: Session,
    encounter: Encounter | UUID | str,
) -> bool:
    """Delete an :class:`Encounter` record. Return ``True`` if deleted."""

    target = (
        encounter
        if isinstance(encounter, Encounter)
        else get_encounter_by_id(session, encounter)
    )
    if target is None:
        return False

    session.delete(target)
    session.flush()
    return True


def encounter_monster_to_dict(
    em: EncounterMonster,
    *,
    include_monster: bool = True,
) -> dict[str, Any]:
    """Serialize an :class:`EncounterMonster` row."""

    payload: dict[str, Any] = {
        "encounter_id": str(em.encounter_id),
        "monster_id": em.monster_id,
        "creator_id": str(em.creator_id) if em.creator_id else None,
        "count": em.count,
        "custom_name": em.custom_name,
        "notes": em.notes,
        "created_at": em.created_at.isoformat() if em.created_at else None,
        "updated_at": em.updated_at.isoformat() if em.updated_at else None,
    }
    if include_monster and em.monster is not None:
        monster_dict = monster_to_dict(em.monster)
        payload["monster"] = {
            "id": em.monster.id,
            "source_id": str(em.monster.source_id),
            **monster_dict,
        }
    return payload


def encounter_state_to_dict(state: EncounterState) -> dict[str, Any]:
    """Serialize an :class:`EncounterState` record."""

    return {
        "encounter_id": str(state.encounter_id),
        "status": state.status,
        "round_number": state.round_number,
        "active_turn_index": state.active_turn_index,
        "combatants": list(state.combatants or []),
        "log": list(state.log or []),
        "created_at": (
            state.created_at.isoformat() if state.created_at else None
        ),
        "updated_at": (
            state.updated_at.isoformat() if state.updated_at else None
        ),
    }


def encounter_to_dict(
    encounter: Encounter,
    *,
    include_state: bool = True,
    include_monsters: bool = True,
) -> dict[str, Any]:
    """Serialize an :class:`Encounter` including difficulty calculation, monsters, and state."""

    monsters_with_counts = [
        (em.monster, em.count)
        for em in encounter.encounter_monsters
        if em.monster is not None
    ]
    difficulty = calculate_encounter_difficulty(
        monsters_with_counts,
        player_count=encounter.player_count,
        player_levels=encounter.player_levels,
    )

    payload: dict[str, Any] = {
        "id": str(encounter.id),
        "creator_id": (
            str(encounter.creator_id) if encounter.creator_id else None
        ),
        "name": encounter.name,
        "summary": encounter.summary or "",
        "player_count": encounter.player_count,
        "player_levels": list(encounter.player_levels or []),
        "campaign_ids": [
            str(link.campaign_id) for link in encounter.campaign_links
        ],
        "difficulty": difficulty,
        "created_at": (
            encounter.created_at.isoformat() if encounter.created_at else None
        ),
        "updated_at": (
            encounter.updated_at.isoformat() if encounter.updated_at else None
        ),
    }

    if include_monsters:
        payload["monsters"] = [
            encounter_monster_to_dict(em, include_monster=True)
            for em in encounter.encounter_monsters
        ]

    if include_state:
        payload["state"] = (
            encounter_state_to_dict(encounter.state)
            if encounter.state is not None
            else {
                "encounter_id": str(encounter.id),
                "status": "building",
                "round_number": 1,
                "active_turn_index": 0,
                "combatants": [],
                "log": [],
                "created_at": None,
                "updated_at": None,
            }
        )

    return payload


__all__ = [
    "ENCOUNTER_CR_DIVISOR",
    "MAX_BALANCED_APL_DELTA",
    "MAX_ENEMY_LEVEL_ABOVE_APL",
    "MIN_ENEMY_LEVEL_BELOW_APL",
    "STANDARD_PARTY_SIZE",
    "XP_PER_CR",
    "calculate_encounter_difficulty",
    "create_encounter",
    "delete_encounter",
    "encounter_monster_to_dict",
    "encounter_state_to_dict",
    "encounter_to_dict",
    "get_encounter_by_id",
    "get_or_create_encounter_state",
    "initialize_encounter_state_from_roster",
    "list_encounters",
    "parse_cr_value",
    "parse_stat_int",
    "parse_xp_value",
    "set_encounter_monsters",
    "update_encounter",
    "update_encounter_state",
    "upsert_encounter_monster",
]
