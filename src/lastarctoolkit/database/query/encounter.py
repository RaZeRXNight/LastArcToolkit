"""Create, read, update, and delete queries for Encounters, States, and Monsters."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, joinedload, selectinload

from lastarctoolkit.database.models.book_models import Monster
from lastarctoolkit.database.models.web_models import (
    Campaign,
    CampaignEncounter,
    Encounter,
    EncounterMonster,
    EncounterState,
    User,
)
from lastarctoolkit.database.query.campaign import user_can_view_campaign
from lastarctoolkit.database.query.character import get_user_characters
from lastarctoolkit.database.query.monster import (
    get_monster_by_id,
    monster_to_dict,
)
from lastarctoolkit.shared.database_query import resolve_uuid
from lastarctoolkit.shared.encounter_logic import (
    CR_XP_TABLE,
    DEFAULT_INIT_DIE,
    ENCOUNTER_CR_DIVISOR,
    MAX_BALANCED_APL_DELTA,
    MAX_CHARACTER_LEVEL,
    MAX_ENEMY_LEVEL_ABOVE_APL,
    MAX_INIT_DIE,
    MAX_MONSTER_COUNT,
    MAX_PARTY_SIZE,
    MAX_ROSTER_ENTRIES,
    MIN_ENEMY_LEVEL_BELOW_APL,
    MIN_INIT_DIE,
    STANDARD_PARTY_SIZE,
    VALID_INIT_DICE,
    XP_PER_CR,
    build_combatant_instances,
    calculate_encounter_difficulty,
    extract_agi_score,
    extract_init_die,
    format_init_die,
    join_combat,
    parse_cr_value,
    parse_init_die,
    parse_stat_int,
    parse_xp_value,
    roll_all_initiatives,
    roll_init_die,
    sort_combatants_by_initiative,
)


def get_encounter_by_id(
    session: Session,
    encounter_id: UUID | str,
) -> Encounter | None:
    """Return the :class:`Encounter` with primary key *encounter_id*, or ``None``."""

    try:
        resolved_id = resolve_uuid(encounter_id)
    except ValueError:
        return None
    return session.get(Encounter, resolved_id)


def user_can_edit_encounter(
    encounter: Encounter,
    user_id: UUID | str | None,
) -> bool:
    """Return ``True`` when *user_id* is the encounter creator or creator of a linked campaign."""

    if user_id is None:
        return False
    try:
        resolved_user_id = resolve_uuid(user_id)
    except ValueError:
        return False
    if encounter.creator_id is not None and encounter.creator_id == resolved_user_id:
        return True
    return any(
        link.campaign is not None and link.campaign.creator_id == resolved_user_id
        for link in encounter.campaign_links
    )


def user_can_view_encounter(
    encounter: Encounter,
    user_id: UUID | str | None,
) -> bool:
    """Return ``True`` when *user_id* may view *encounter*."""

    if user_id is None:
        return False
    if user_can_edit_encounter(encounter, user_id):
        return True
    return any(
        link.campaign is not None
        and user_can_view_campaign(link.campaign, user_id)
        for link in encounter.campaign_links
    )


def list_encounters(
    session: Session,
    *,
    creator_id: UUID | str | None = None,
    campaign_id: UUID | str | None = None,
) -> list[Encounter]:
    """Return :class:`Encounter` records filtered by *creator_id* and/or *campaign_id*."""

    stmt = select(Encounter).options(
        joinedload(Encounter.state),
        selectinload(Encounter.campaign_links),
        selectinload(Encounter.encounter_monsters).joinedload(
            EncounterMonster.monster
        ),
    )
    if creator_id is not None:
        stmt = stmt.where(Encounter.creator_id == resolve_uuid(creator_id))
    if campaign_id is not None:
        resolved_campaign_id = resolve_uuid(campaign_id)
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
        resolve_uuid(creator_id)
        if creator_id is not None
        else target.creator_id
    )

    aggregated: dict[int, dict[str, Any]] = {}
    for entry in list(monsters_data)[:MAX_ROSTER_ENTRIES]:
        if not isinstance(entry, dict):
            continue
        raw_monster_id = entry.get("monster_id", entry.get("id"))
        if raw_monster_id is None:
            continue
        monster_id = int(raw_monster_id)
        count = min(MAX_MONSTER_COUNT, int(entry.get("count", 1)))
        if count <= 0:
            continue

        if monster_id in aggregated:
            aggregated[monster_id]["count"] = min(
                MAX_MONSTER_COUNT, aggregated[monster_id]["count"] + count
            )
        else:
            aggregated[monster_id] = {
                "count": count,
                "custom_name": entry.get("custom_name"),
                "notes": entry.get("notes"),
            }

    if aggregated:
        existing_ids = set(
            session.scalars(
                select(Monster.id).where(Monster.id.in_(aggregated.keys()))
            ).all()
        )
        for monster_id in aggregated:
            if monster_id not in existing_ids:
                raise ValueError(f"Monster with id {monster_id} not found.")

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
        resolve_uuid(creator_id)
        if creator_id is not None
        else target.creator_id
    )

    resolved_count = min(MAX_MONSTER_COUNT, int(count))
    if existing is None:
        existing = EncounterMonster(
            encounter=target,
            monster=monster,
            creator_id=resolved_creator_id,
            count=resolved_count,
            custom_name=custom_name,
            notes=notes,
        )
        session.add(existing)
    else:
        existing.count = resolved_count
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
            revision=0,
            combatants=[],
            log=[],
        )
        session.add(target.state)
        session.flush()

    return target.state


class EncounterStateConflictError(ValueError):
    """Raised when an encounter state write uses a stale revision."""


_MAX_STATE_REVISION = 2_147_483_647


def _validate_state_revision(revision: int) -> int:
    if isinstance(revision, bool):
        raise ValueError("Encounter state revision must be an integer.")
    requested_revision = int(revision)
    if requested_revision < 0 or requested_revision > _MAX_STATE_REVISION:
        raise ValueError(
            f"Encounter state revision must be between 0 and {_MAX_STATE_REVISION}."
        )
    return requested_revision


def _apply_atomic_state_update(
    session: Session,
    state: EncounterState,
    *,
    revision: int | None,
    values: dict[str, Any],
) -> EncounterState:
    """Atomically apply *values* to *state* using a DB-level revision predicate."""

    current_revision = int(state.revision or 0)
    update_values = {**values, "updated_at": func.now()}

    if revision is not None:
        requested_revision = _validate_state_revision(revision)
        if requested_revision <= current_revision:
            raise EncounterStateConflictError(
                f"Stale encounter state revision {requested_revision} (current: {current_revision})."
            )
        stmt = (
            update(EncounterState)
            .where(
                EncounterState.encounter_id == state.encounter_id,
                EncounterState.revision == current_revision,
                EncounterState.revision < requested_revision,
            )
            .values(revision=requested_revision, **update_values)
        )
        result = session.execute(stmt)
        if int(result.rowcount or 0) != 1:
            latest = session.scalar(
                select(EncounterState.revision).where(
                    EncounterState.encounter_id == state.encounter_id
                )
            )
            raise EncounterStateConflictError(
                f"Stale encounter state revision {requested_revision} (current: {latest})."
            )
    else:
        stmt = (
            update(EncounterState)
            .where(
                EncounterState.encounter_id == state.encounter_id,
                EncounterState.revision == current_revision,
            )
            .values(revision=EncounterState.revision + 1, **update_values)
        )
        result = session.execute(stmt)
        if int(result.rowcount or 0) != 1:
            latest = session.scalar(
                select(EncounterState.revision).where(
                    EncounterState.encounter_id == state.encounter_id
                )
            )
            raise EncounterStateConflictError(
                f"Concurrent encounter state update detected (current revision: {latest})."
            )

    session.flush()
    session.refresh(state)
    return state


def initialize_encounter_state_from_roster(
    session: Session,
    encounter: Encounter | UUID | str,
    *,
    include_campaign_characters: bool = True,
    roll_initiative: bool = False,
    group_initiative: bool = False,
    revision: int | None = None,
) -> EncounterState:
    """Populate :class:`EncounterState` combatants from the encounter's monsters and campaign party.

    Party precedence when *include_campaign_characters* is ``True``:
    1. Active characters from any linked :class:`Campaign` take precedence as the tracker party.
    2. When no linked campaign has active characters, the encounter's explicit ``player_count``
       and ``player_levels`` are used (seeding unlinked encounters with up to ``player_count``
       characters owned by ``creator_id`` before filling remaining slots with generic players).
    Note: :func:`encounter_to_dict` computes difficulty from the encounter's stored
    ``player_count`` and ``player_levels``.
    """

    target = (
        encounter
        if isinstance(encounter, Encounter)
        else get_encounter_by_id(session, encounter)
    )
    if target is None:
        raise ValueError("Encounter not found.")

    state = get_or_create_encounter_state(session, target)
    if revision is not None:
        requested = _validate_state_revision(revision)
        current_revision = int(state.revision or 0)
        if requested <= current_revision:
            raise EncounterStateConflictError(
                f"Stale encounter state revision {requested} (current: {current_revision})."
            )
    active_characters: list[Any] = []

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
                active_characters.append(cc.character)

        if not active_characters:
            player_count = min(
                MAX_PARTY_SIZE, max(1, int(target.player_count or 4))
            )
            if not target.campaign_links and target.creator_id is not None:
                for user_char in get_user_characters(session, target.creator_id):
                    if len(active_characters) >= player_count:
                        break
                    if user_char.id in seen_char_ids:
                        continue
                    seen_char_ids.add(user_char.id)
                    active_characters.append(user_char)

            levels = list(target.player_levels or [])
            for idx in range(len(active_characters), player_count):
                lvl = levels[idx] if idx < len(levels) else (levels[-1] if levels else 1)
                active_characters.append(
                    {
                        "id": f"player-{idx + 1}",
                        "name": f"Player {idx + 1}",
                        "level": min(MAX_CHARACTER_LEVEL, max(1, int(lvl))),
                        "max_hp": 24,
                        "max_mp": 10,
                        "init_bonus": f"d{DEFAULT_INIT_DIE}",
                    }
                )

    combatants = build_combatant_instances(
        target.encounter_monsters,
        active_characters,
        roll_initiative=roll_initiative,
        group_initiative=group_initiative,
    )
    return _apply_atomic_state_update(
        session,
        state,
        revision=revision,
        values={
            "combatants": combatants,
            "status": "active",
            "round_number": 1,
            "active_turn_index": 0,
            "log": [],
        },
    )


def update_encounter_state(
    session: Session,
    encounter: Encounter | UUID | str,
    data: dict[str, Any],
    *,
    revision: int | None = None,
) -> EncounterState:
    """Update fields on an :class:`EncounterState` record."""

    state = get_or_create_encounter_state(session, encounter)
    effective_revision = (
        revision if revision is not None else data.get("revision")
    )

    next_status = (
        str(data["status"]).strip()
        if "status" in data and data["status"] is not None
        else state.status
    )
    next_round = (
        max(1, int(data["round_number"]))
        if "round_number" in data and data["round_number"] is not None
        else state.round_number
    )
    next_combatants = (
        list(data["combatants"])
        if "combatants" in data and isinstance(data["combatants"], list)
        else list(state.combatants or [])
    )
    next_turn = (
        max(0, int(data["active_turn_index"]))
        if "active_turn_index" in data and data["active_turn_index"] is not None
        else int(state.active_turn_index or 0)
    )

    combatant_count = len(next_combatants)
    if combatant_count == 0:
        next_turn = 0
    else:
        next_turn = min(max(0, next_turn), combatant_count - 1)

    next_log = (
        list(data["log"])
        if "log" in data and isinstance(data["log"], list)
        else list(state.log or [])
    )

    return _apply_atomic_state_update(
        session,
        state,
        revision=effective_revision,
        values={
            "status": next_status,
            "round_number": next_round,
            "combatants": next_combatants,
            "active_turn_index": next_turn,
            "log": next_log,
        },
    )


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
    player_count = min(
        MAX_PARTY_SIZE, max(1, int(data.get("player_count", 4) or 4))
    )

    raw_levels = data.get("player_levels")
    if isinstance(raw_levels, list) and raw_levels:
        player_levels = [
            min(MAX_CHARACTER_LEVEL, max(1, int(lv)))
            for lv in raw_levels[:MAX_PARTY_SIZE]
        ]
    else:
        default_level = min(
            MAX_CHARACTER_LEVEL, max(1, int(data.get("party_level", 1) or 1))
        )
        player_levels = [default_level] * player_count

    creator_id: UUID | None = None
    if creator is not None:
        creator_id = (
            creator.id if isinstance(creator, User) else resolve_uuid(creator)
        )
    elif data.get("creator_id") is not None:
        creator_id = resolve_uuid(data["creator_id"])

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
            else session.get(Campaign, resolve_uuid(resolved_campaign))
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
        target.player_count = min(
            MAX_PARTY_SIZE, max(1, int(data["player_count"]))
        )

    if "player_levels" in data and isinstance(data["player_levels"], list):
        target.player_levels = [
            min(MAX_CHARACTER_LEVEL, max(1, int(lv)))
            for lv in data["player_levels"][:MAX_PARTY_SIZE]
        ]
    elif "party_level" in data and data["party_level"] is not None:
        lvl = min(MAX_CHARACTER_LEVEL, max(1, int(data["party_level"])))
        target.player_levels = [lvl] * min(MAX_PARTY_SIZE, target.player_count)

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
            "cr_value": parse_cr_value(em.monster.challenge_rating),
            "xp_value": parse_xp_value(
                em.monster.experience, em.monster.challenge_rating
            ),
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
        "revision": int(state.revision or 0),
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
                "revision": 0,
                "combatants": [],
                "log": [],
                "created_at": None,
                "updated_at": None,
            }
        )

    return payload


__all__ = [
    "CR_XP_TABLE",
    "DEFAULT_INIT_DIE",
    "ENCOUNTER_CR_DIVISOR",
    "EncounterStateConflictError",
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
    "create_encounter",
    "delete_encounter",
    "encounter_monster_to_dict",
    "encounter_state_to_dict",
    "encounter_to_dict",
    "extract_agi_score",
    "extract_init_die",
    "format_init_die",
    "get_encounter_by_id",
    "get_or_create_encounter_state",
    "initialize_encounter_state_from_roster",
    "join_combat",
    "list_encounters",
    "parse_cr_value",
    "parse_init_die",
    "parse_stat_int",
    "parse_xp_value",
    "roll_all_initiatives",
    "roll_init_die",
    "set_encounter_monsters",
    "sort_combatants_by_initiative",
    "update_encounter",
    "update_encounter_state",
    "upsert_encounter_monster",
    "user_can_edit_encounter",
    "user_can_view_encounter",
]
