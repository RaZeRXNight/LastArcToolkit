"""Encounter Builder and Live Combat Tracker API endpoints for Last Arc Toolkit."""

from __future__ import annotations

import threading
from typing import Annotated, Any
from uuid import UUID
from weakref import WeakValueDictionary

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from lastarctoolkit.database.models.book_models import Monster
from lastarctoolkit.database.query.campaign import (
    get_campaign_by_id,
    user_can_edit_campaign,
    user_can_view_campaign,
)
from lastarctoolkit.database.query.encounter import (
    MAX_CHARACTER_LEVEL,
    MAX_MONSTER_COUNT,
    MAX_PARTY_SIZE,
    MAX_ROSTER_ENTRIES,
    EncounterStateConflictError,
    calculate_encounter_difficulty,
    create_encounter,
    delete_encounter,
    encounter_state_to_dict,
    encounter_to_dict,
    get_encounter_by_id,
    initialize_encounter_state_from_roster,
    list_encounters,
    parse_cr_value,
    parse_xp_value,
    update_encounter,
    update_encounter_state,
    user_can_edit_encounter,
    user_can_view_encounter,
)
from lastarctoolkit.database.query.monster import (
    _MONSTER_SORT_COLUMNS,
    get_monster_by_id,
    monster_to_dict,
)
from lastarctoolkit.shared.constants import (
    DEFAULT_QUERY_LIMIT,
    DEFAULT_QUERY_OFFSET,
    MAX_QUERY_LIMIT,
    MIN_QUERY_LIMIT,
)
from lastarctoolkit.shared.database_query import apply_query_options
from lastarctoolkit.web.backend.apis.auth import (
    CurrentUserDep,
    DbSessionDep,
    OptionalUserDep,
)

router = APIRouter(prefix="/v1/api/encounters", tags=["encounters"])
encounters_router = router


class EncounterCalculateMonsterEntry(BaseModel):
    """Monster entry in ``POST /v1/api/encounters/calculate``."""

    model_config = ConfigDict(extra="allow")

    monster_id: int | None = None
    id: int | None = None
    count: int = 1
    name: str | None = None
    cr: str | int | float | None = None
    xp: str | int | None = None
    level: str | int | float | None = None
    header: dict[str, Any] | None = None


class EncounterCalculateRequest(BaseModel):
    """Payload for ``POST /v1/api/encounters/calculate``."""

    player_count: int = Field(default=4, ge=1, le=MAX_PARTY_SIZE)
    player_levels: (
        list[Annotated[int, Field(ge=1, le=MAX_CHARACTER_LEVEL)]] | None
    ) = Field(default=None, max_length=MAX_PARTY_SIZE)
    party_level: int | None = Field(
        default=None, ge=1, le=MAX_CHARACTER_LEVEL
    )
    monsters: list[EncounterCalculateMonsterEntry] = Field(
        default_factory=list, max_length=MAX_ROSTER_ENTRIES
    )


class EncounterCreateRequest(BaseModel):
    """Payload for ``POST /v1/api/encounters``."""

    name: str = "Untitled Encounter"
    summary: str | None = ""
    player_count: int = Field(default=4, ge=1, le=MAX_PARTY_SIZE)
    player_levels: (
        list[Annotated[int, Field(ge=1, le=MAX_CHARACTER_LEVEL)]] | None
    ) = Field(default=None, max_length=MAX_PARTY_SIZE)
    party_level: int | None = Field(
        default=None, ge=1, le=MAX_CHARACTER_LEVEL
    )
    campaign_id: UUID | None = None
    monsters: list[dict[str, Any]] = Field(
        default_factory=list, max_length=MAX_ROSTER_ENTRIES
    )


class EncounterUpdateRequest(BaseModel):
    """Payload for ``PUT /v1/api/encounters/{encounter_id}``."""

    name: str | None = None
    summary: str | None = None
    player_count: int | None = Field(default=None, ge=1, le=MAX_PARTY_SIZE)
    player_levels: (
        list[Annotated[int, Field(ge=1, le=MAX_CHARACTER_LEVEL)]] | None
    ) = Field(default=None, max_length=MAX_PARTY_SIZE)
    party_level: int | None = Field(
        default=None, ge=1, le=MAX_CHARACTER_LEVEL
    )
    monsters: list[dict[str, Any]] | None = Field(
        default=None, max_length=MAX_ROSTER_ENTRIES
    )
    state: dict[str, Any] | None = None


class EncounterStateStartRequest(BaseModel):
    """Payload for ``POST /v1/api/encounters/{encounter_id}/state/start``."""

    include_campaign_characters: bool = True
    roll_initiative: bool = False
    group_initiative: bool = False
    revision: int | None = Field(default=None, ge=1)


class EncounterStateUpdateRequest(BaseModel):
    """Payload for ``PUT /v1/api/encounters/{encounter_id}/state``."""

    status: str | None = None
    round_number: int | None = None
    active_turn_index: int | None = None
    combatants: list[dict[str, Any]] | None = None
    log: list[dict[str, Any]] | None = None
    revision: int | None = Field(default=None, ge=1)


class _EncounterStateLock:
    """Weak-referenceable re-entrant lock wrapper to avoid unbounded lock-table growth."""

    __slots__ = ("_lock", "__weakref__")

    def __init__(self) -> None:
        self._lock = threading.RLock()

    def __enter__(self) -> _EncounterStateLock:
        self._lock.acquire()
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self._lock.release()


_ENCOUNTER_STATE_LOCKS_GUARD = threading.Lock()
_ENCOUNTER_STATE_LOCKS: WeakValueDictionary[UUID, _EncounterStateLock] = (
    WeakValueDictionary()
)


def _get_encounter_state_lock(encounter_id: UUID) -> _EncounterStateLock:
    with _ENCOUNTER_STATE_LOCKS_GUARD:
        lock = _ENCOUNTER_STATE_LOCKS.get(encounter_id)
        if lock is None:
            lock = _EncounterStateLock()
            _ENCOUNTER_STATE_LOCKS[encounter_id] = lock
        return lock


def _remove_encounter_state_lock(encounter_id: UUID) -> None:
    with _ENCOUNTER_STATE_LOCKS_GUARD:
        _ENCOUNTER_STATE_LOCKS.pop(encounter_id, None)


def _can_modify_encounter(encounter: Any, user: Any) -> bool:
    if user is None:
        return False
    return user_can_edit_encounter(encounter, user.id)


def _can_view_encounter(encounter: Any, user: Any) -> bool:
    if user is None:
        return False
    return user_can_view_encounter(encounter, user.id)


@router.get("/monsters")
def query_encounter_monsters_endpoint(
    user: OptionalUserDep,
    session: DbSessionDep,
    campaign_id: Annotated[
        UUID | None,
        Query(description="Filter monsters by a campaign's enabled Book sources."),
    ] = None,
    source_id: Annotated[
        UUID | None,
        Query(description="Filter monsters by a specific Book UUID."),
    ] = None,
    query: Annotated[
        str | None,
        Query(description="Case-insensitive search across name, type, and description."),
    ] = None,
    name: Annotated[
        str | None,
        Query(description="Case-insensitive substring match on monster name."),
    ] = None,
    cr: Annotated[
        str | None,
        Query(description="Exact match on Challenge Rating (e.g. '1/2', '4')."),
    ] = None,
    monster_type: Annotated[
        str | None,
        Query(description="Case-insensitive substring match on monster type."),
    ] = None,
    size: Annotated[
        str | None,
        Query(description="Case-insensitive exact match on monster size."),
    ] = None,
    alignment: Annotated[
        str | None,
        Query(description="Case-insensitive substring match on alignment."),
    ] = None,
    level: Annotated[
        str | None,
        Query(description="Exact match on monster level."),
    ] = None,
    sort_by: Annotated[
        str,
        Query(description="Sort field."),
    ] = "name",
    sort_order: Annotated[
        str,
        Query(description="Sort order ('asc' or 'desc')."),
    ] = "asc",
    limit: Annotated[
        int,
        Query(
            description=(
                f"Maximum number of monsters to return ({MIN_QUERY_LIMIT}..{MAX_QUERY_LIMIT})."
            )
        ),
    ] = DEFAULT_QUERY_LIMIT,
    offset: Annotated[
        int,
        Query(description="Pagination offset."),
    ] = DEFAULT_QUERY_OFFSET,
) -> dict[str, Any]:
    """Query bestiary monsters with database ``id`` and ``source_id`` for the Encounter Builder."""

    stmt = select(Monster)

    if campaign_id is not None:
        if user is None:
            raise HTTPException(
                status_code=401,
                detail="Authentication required.",
            )
        campaign = get_campaign_by_id(session, campaign_id)
        if campaign is None:
            raise HTTPException(status_code=404, detail="Campaign not found.")
        if not user_can_view_campaign(campaign, user.id):
            raise HTTPException(
                status_code=403,
                detail="You do not have permission to view this campaign.",
            )
        enabled_book_ids = [
            cs.book_id for cs in campaign.campaign_sources if cs.enabled
        ]
        if not enabled_book_ids:
            return {"count": 0, "results": []}
        stmt = stmt.where(Monster.source_id.in_(enabled_book_ids))

    try:
        stmt = apply_query_options(
            stmt,
            Monster,
            source_id=source_id,
            query=query,
            search_columns=(
                Monster.name,
                Monster.monster_type,
                Monster.description,
            ),
            ilike_filters=(
                (Monster.name, name),
                (Monster.monster_type, monster_type),
                (Monster.alignment, alignment),
            ),
            exact_filters=(
                (Monster.challenge_rating, cr),
                (Monster.size, size),
                (Monster.level, level),
            ),
            sort_columns=_MONSTER_SORT_COLUMNS,
            sort_by=sort_by,
            sort_order=sort_order,
            limit=limit,
            offset=offset,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    monsters = list(session.scalars(stmt).all())
    results = [
        {
            "id": m.id,
            "source_id": str(m.source_id),
            "cr_value": parse_cr_value(m.challenge_rating),
            "xp_value": parse_xp_value(m.experience, m.challenge_rating),
            **monster_to_dict(m),
        }
        for m in monsters
    ]
    return {
        "count": len(results),
        "results": results,
    }


@router.post("/calculate")
def calculate_encounter_endpoint(
    payload: EncounterCalculateRequest,
    session: DbSessionDep,
) -> dict[str, Any]:
    """Calculate Last Arc encounter difficulty and XP budget without persisting."""

    resolved_count = min(
        MAX_PARTY_SIZE, max(1, int(payload.player_count or 4))
    )
    if payload.player_levels:
        levels = [
            min(MAX_CHARACTER_LEVEL, max(1, int(lv)))
            for lv in payload.player_levels[:MAX_PARTY_SIZE]
        ]
    elif payload.party_level is not None:
        levels = [
            min(MAX_CHARACTER_LEVEL, max(1, int(payload.party_level)))
        ] * resolved_count
    else:
        levels = [1] * resolved_count

    aggregated_db_monsters: dict[int, tuple[Monster | dict[str, Any], int]] = {}
    inline_monsters: list[tuple[dict[str, Any], int]] = []

    for item in payload.monsters[:MAX_ROSTER_ENTRIES]:
        entry = item.model_dump(exclude_unset=True)
        raw_qty = int(entry.get("count", 1) or 0)
        if raw_qty <= 0:
            continue
        raw_monster_id = entry.get("monster_id", entry.get("id"))
        has_inline_stats = (
            entry.get("cr") is not None or entry.get("header") is not None
        )
        if raw_monster_id is not None and not has_inline_stats:
            monster_id = int(raw_monster_id)
            if monster_id in aggregated_db_monsters:
                prev_monster, prev_count = aggregated_db_monsters[monster_id]
                aggregated_db_monsters[monster_id] = (
                    prev_monster,
                    min(MAX_MONSTER_COUNT, prev_count + raw_qty),
                )
            else:
                monster = get_monster_by_id(session, monster_id)
                if monster is None:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Monster with id {monster_id} not found.",
                    )
                aggregated_db_monsters[monster_id] = (
                    monster,
                    min(MAX_MONSTER_COUNT, raw_qty),
                )
        elif raw_monster_id is not None:
            monster_id = int(raw_monster_id)
            if monster_id in aggregated_db_monsters:
                prev_monster, prev_count = aggregated_db_monsters[monster_id]
                aggregated_db_monsters[monster_id] = (
                    prev_monster,
                    min(MAX_MONSTER_COUNT, prev_count + raw_qty),
                )
            else:
                aggregated_db_monsters[monster_id] = (
                    entry,
                    min(MAX_MONSTER_COUNT, raw_qty),
                )
        else:
            inline_monsters.append((entry, min(MAX_MONSTER_COUNT, raw_qty)))

    monsters_with_counts: list[tuple[Monster | dict[str, Any], int]] = [
        *aggregated_db_monsters.values(),
        *inline_monsters,
    ]

    return calculate_encounter_difficulty(
        monsters_with_counts,
        player_count=resolved_count,
        player_levels=levels,
    )


@router.get("")
def list_encounters_endpoint(
    user: CurrentUserDep,
    session: DbSessionDep,
    campaign_id: Annotated[
        UUID | None,
        Query(description="Filter encounters linked to a specific campaign."),
    ] = None,
) -> dict[str, Any]:
    """List encounters for a campaign or the authenticated user."""

    if campaign_id is not None:
        campaign = get_campaign_by_id(session, campaign_id)
        if campaign is None:
            raise HTTPException(status_code=404, detail="Campaign not found.")
        if not user_can_view_campaign(campaign, user.id):
            raise HTTPException(
                status_code=403,
                detail="You do not have permission to view this campaign's encounters.",
            )
        encounters = list_encounters(session, campaign_id=campaign_id)
    else:
        encounters = list_encounters(session, creator_id=user.id)

    return {
        "count": len(encounters),
        "results": [encounter_to_dict(e) for e in encounters],
    }


@router.post("", status_code=201)
def create_encounter_endpoint(
    payload: EncounterCreateRequest,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> dict[str, Any]:
    """Create a new encounter, monster roster, and initial combat state."""

    target_campaign = None
    if payload.campaign_id is not None:
        target_campaign = get_campaign_by_id(session, payload.campaign_id)
        if target_campaign is None:
            raise HTTPException(status_code=404, detail="Campaign not found.")
        if not user_can_edit_campaign(target_campaign, user.id):
            raise HTTPException(
                status_code=403,
                detail="Only the campaign creator can add encounters to this campaign.",
            )

    try:
        encounter = create_encounter(
            session,
            payload.model_dump(),
            creator=user,
            campaign=target_campaign,
        )
        session.commit()
    except ValueError as exc:
        session.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return encounter_to_dict(encounter)


@router.get("/{encounter_id}")
def get_encounter_endpoint(
    encounter_id: UUID,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> dict[str, Any]:
    """Fetch an encounter with its monster statblocks, difficulty breakdown, and state."""

    encounter = get_encounter_by_id(session, encounter_id)
    if encounter is None:
        raise HTTPException(status_code=404, detail="Encounter not found.")
    if not _can_view_encounter(encounter, user):
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to view this encounter.",
        )

    return encounter_to_dict(encounter)


@router.put("/{encounter_id}")
def update_encounter_endpoint(
    encounter_id: UUID,
    payload: EncounterUpdateRequest,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> dict[str, Any]:
    """Update an encounter's metadata, party configuration, monster roster, or state."""

    with _get_encounter_state_lock(encounter_id):
        encounter = get_encounter_by_id(session, encounter_id)
        if encounter is None:
            raise HTTPException(status_code=404, detail="Encounter not found.")
        if not _can_modify_encounter(encounter, user):
            raise HTTPException(
                status_code=403,
                detail="You do not have permission to edit this encounter.",
            )

        try:
            updated = update_encounter(
                session,
                encounter,
                payload.model_dump(exclude_unset=True),
                actor_id=user.id,
            )
            session.commit()
        except EncounterStateConflictError as exc:
            session.rollback()
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValueError as exc:
            session.rollback()
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        return encounter_to_dict(updated)


@router.delete("/{encounter_id}")
def delete_encounter_endpoint(
    encounter_id: UUID,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> dict[str, Any]:
    """Delete an encounter."""

    with _get_encounter_state_lock(encounter_id):
        encounter = get_encounter_by_id(session, encounter_id)
        if encounter is None:
            raise HTTPException(status_code=404, detail="Encounter not found.")
        if not _can_modify_encounter(encounter, user):
            raise HTTPException(
                status_code=403,
                detail="You do not have permission to delete this encounter.",
            )

        delete_encounter(session, encounter)
        session.commit()
    _remove_encounter_state_lock(encounter_id)
    return {"deleted": True, "id": str(encounter_id)}


@router.get("/{encounter_id}/state")
def get_encounter_state_endpoint(
    encounter_id: UUID,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> dict[str, Any]:
    """Fetch the combat tracker state for an encounter."""

    encounter = get_encounter_by_id(session, encounter_id)
    if encounter is None:
        raise HTTPException(status_code=404, detail="Encounter not found.")
    if not _can_view_encounter(encounter, user):
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to view this encounter's state.",
        )

    if encounter.state is not None:
        return encounter_state_to_dict(encounter.state)

    return {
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


@router.post("/{encounter_id}/state/start")
def start_encounter_state_endpoint(
    encounter_id: UUID,
    user: CurrentUserDep,
    session: DbSessionDep,
    payload: EncounterStateStartRequest | None = None,
) -> dict[str, Any]:
    """Initialize combatant instances from the encounter roster and start the tracker."""

    with _get_encounter_state_lock(encounter_id):
        encounter = get_encounter_by_id(session, encounter_id)
        if encounter is None:
            raise HTTPException(status_code=404, detail="Encounter not found.")
        if not _can_modify_encounter(encounter, user):
            raise HTTPException(
                status_code=403,
                detail="You do not have permission to modify this encounter's state.",
            )

        opts = payload or EncounterStateStartRequest()
        try:
            state = initialize_encounter_state_from_roster(
                session,
                encounter,
                include_campaign_characters=opts.include_campaign_characters,
                roll_initiative=opts.roll_initiative,
                group_initiative=opts.group_initiative,
                revision=opts.revision,
            )
            session.commit()
        except EncounterStateConflictError as exc:
            session.rollback()
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return encounter_state_to_dict(state)


@router.put("/{encounter_id}/state")
def update_encounter_state_endpoint(
    encounter_id: UUID,
    payload: EncounterStateUpdateRequest,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> dict[str, Any]:
    """Update the live combat tracker state for an encounter."""

    with _get_encounter_state_lock(encounter_id):
        encounter = get_encounter_by_id(session, encounter_id)
        if encounter is None:
            raise HTTPException(status_code=404, detail="Encounter not found.")
        if not _can_modify_encounter(encounter, user):
            raise HTTPException(
                status_code=403,
                detail="You do not have permission to modify this encounter's state.",
            )

        try:
            state = update_encounter_state(
                session,
                encounter,
                payload.model_dump(exclude_unset=True),
                revision=payload.revision,
            )
            session.commit()
        except EncounterStateConflictError as exc:
            session.rollback()
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return encounter_state_to_dict(state)


__all__ = [
    "EncounterCalculateRequest",
    "EncounterCreateRequest",
    "EncounterStateStartRequest",
    "EncounterStateUpdateRequest",
    "EncounterUpdateRequest",
    "calculate_encounter_endpoint",
    "create_encounter_endpoint",
    "delete_encounter_endpoint",
    "encounters_router",
    "get_encounter_endpoint",
    "get_encounter_state_endpoint",
    "list_encounters_endpoint",
    "query_encounter_monsters_endpoint",
    "router",
    "start_encounter_state_endpoint",
    "update_encounter_endpoint",
    "update_encounter_state_endpoint",
]
