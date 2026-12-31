"""Character CRUD, Builder Options, and Sheet Calculation API endpoints."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from lastarctoolkit.database.query.campaign import (
    get_campaign_by_id,
    upsert_campaign_character,
    user_can_view_campaign,
)
from lastarctoolkit.database.query.character import (
    character_to_dict,
    class_to_rule_dict,
    create_character,
    delete_character,
    get_character_builder_options,
    get_character_by_id,
    get_user_characters,
    resolve_character_builder_sections,
    update_character,
    user_can_edit_character,
    user_can_view_character,
)
from lastarctoolkit.database.query.class_ import (
    get_class_by_id,
    get_class_by_name,
)
from lastarctoolkit.database.query.race import (
    get_race_by_id,
    get_race_by_name,
    race_to_dict,
)
from lastarctoolkit.shared.character_logic import (
    MAX_BUILDER_LEVEL,
    MIN_CHARACTER_LEVEL,
    calculate_character_sheet,
    roll_attribute_pairs,
)
from lastarctoolkit.web.backend.apis.auth import (
    CurrentUserDep,
    DbSessionDep,
    OptionalUserDep,
)
from lastarctoolkit.web.backend.apis.caching import (
    build_query_cache_key,
    build_weak_etag,
    check_not_modified,
    get_catalog_fingerprint,
    get_engine_cache_key,
    is_request_debug,
    make_cached_json_response,
    store_and_build_json_response,
)
from lastarctoolkit.web.backend.apis.query_cache import query_response_cache

router = APIRouter(prefix="/v1/api/characters", tags=["characters"])
characters_router = router


class CharacterCreateRequest(BaseModel):
    """Payload for ``POST /v1/api/characters``."""

    name: str
    level: int = Field(default=1, ge=MIN_CHARACTER_LEVEL, le=25)
    race_id: int | None = None
    class_id: int | None = None
    max_hp: int | None = None
    max_mp: int | None = None
    init_bonus: str | None = None
    data: dict[str, Any] | None = None
    campaign_id: UUID | None = None
    active: bool = True


class CharacterUpdateRequest(BaseModel):
    """Payload for ``PATCH /v1/api/characters/{character_id}``."""

    name: str | None = None
    level: int | None = Field(default=None, ge=MIN_CHARACTER_LEVEL, le=25)
    race_id: int | None = None
    class_id: int | None = None
    max_hp: int | None = None
    max_mp: int | None = None
    init_bonus: str | None = None
    data: dict[str, Any] | None = None


class CharacterCalculateRequest(BaseModel):
    """Payload for ``POST /v1/api/characters/calculate``."""

    model_config = ConfigDict(extra="allow")

    level: int = Field(default=1, ge=MIN_CHARACTER_LEVEL, le=MAX_BUILDER_LEVEL)
    race_id: int | None = None
    race_name: str | None = None
    class_id: int | None = None
    class_name: str | None = None
    classes: list[dict[str, Any]] | None = None
    attribute_method: str = "standard_array"
    base_attributes: dict[str, int] | None = None
    racial_attribute_choice: str | None = None
    elven_heritage_defence: str | None = None
    level_attribute_increases: dict[str, list[str]] | None = None
    trained_skills: list[str] | None = None
    focused_skills: list[str] | None = None
    character_technicks: list[str] | None = None
    class_bonus_technicks: list[str] | None = None
    talents: list[str] | None = None
    equipment: list[dict[str, Any]] | None = None
    spells: list[str] | None = None
    performances: list[str] | None = None
    aeons: list[str] | None = None
    bio: dict[str, Any] | None = None
    play_state: dict[str, Any] | None = None
    xp_current: int | None = None
    misc_modifiers: dict[str, int] | None = None
    data: dict[str, Any] | None = None


class CharacterRollAttributesRequest(BaseModel):
    """Payload for ``POST /v1/api/characters/roll-attributes``."""

    base_rolls: list[Annotated[int, Field(ge=2, le=12)]] | None = Field(
        default=None, max_length=3
    )


def _parse_source_id_list(values: list[str] | None) -> list[UUID] | None:
    if not values:
        return None
    parsed: list[UUID] = []
    seen: set[UUID] = set()
    for raw in values:
        for token in raw.split(","):
            cleaned = token.strip()
            if not cleaned:
                continue
            try:
                uid = UUID(cleaned)
            except ValueError as exc:
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid UUID for 'source_id': '{cleaned}'.",
                ) from exc
            if uid not in seen:
                seen.add(uid)
                parsed.append(uid)
    return parsed or None


@router.get("/options")
def get_character_options_endpoint(
    request: Request,
    user: OptionalUserDep,
    session: DbSessionDep,
    campaign_id: Annotated[
        UUID | None,
        Query(
            description="Scope character builder options to a campaign's enabled Book sources."
        ),
    ] = None,
    source_id: Annotated[
        list[str] | None,
        Query(
            description="Filter character builder options by one or more Book UUIDs (repeatable or comma-separated)."
        ),
    ] = None,
    sources: Annotated[
        str | None,
        Query(
            description="Explicit source mode ('all' or 'none') when no source_id values are supplied."
        ),
    ] = None,
    sections: Annotated[
        str | None,
        Query(
            description=(
                "Comma-separated subset of option sections to load "
                "(races, classes, skills, technicks, magick, performances, equipage, aeons, core, deferred, all)."
            )
        ),
    ] = None,
) -> Any:
    """Return races, classes, skills, technicks, spells, performances, and equipage for the Character Builder."""

    source_ids: list[UUID] | None = None

    if campaign_id is not None:
        campaign = get_campaign_by_id(session, campaign_id)
        if campaign is None:
            raise HTTPException(status_code=404, detail="Campaign not found.")
        if not campaign.public and user is None:
            raise HTTPException(
                status_code=401,
                detail="Authentication required.",
            )
        if not user_can_view_campaign(
            campaign, user.id if user is not None else None
        ):
            raise HTTPException(
                status_code=403,
                detail="You do not have permission to view this campaign.",
            )
        enabled_ids = [
            cs.book_id for cs in campaign.campaign_sources if cs.enabled
        ]
        source_ids = enabled_ids

    normalized_sources_mode = sources.strip().lower() if sources else ""
    if normalized_sources_mode and normalized_sources_mode not in {"all", "none"}:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid value for 'sources': '{sources}'. Expected 'all' or 'none'.",
        )

    requested_source_ids = _parse_source_id_list(source_id)
    if normalized_sources_mode == "none" and not requested_source_ids:
        source_ids = []
    elif requested_source_ids is not None:
        if source_ids is not None:
            allowed_set = set(source_ids)
            source_ids = [sid for sid in requested_source_ids if sid in allowed_set]
        else:
            source_ids = requested_source_ids

    parsed_sections = (
        [part.strip() for part in sections.split(",") if part.strip()]
        if sections
        else None
    )
    try:
        resolved_sections = resolve_character_builder_sections(parsed_sections)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    canonical_params = {
        "source_ids": (
            sorted(str(sid) for sid in source_ids)
            if source_ids is not None
            else None
        ),
        "sections": sorted(resolved_sections),
    }
    debug = is_request_debug(request)
    is_private = campaign_id is not None
    fingerprint = get_catalog_fingerprint(session)
    engine_key = get_engine_cache_key(session)
    etag = build_weak_etag(
        fingerprint,
        "character-options",
        canonical_params,
    )

    if not is_private:
        not_modified = check_not_modified(request, etag=etag)
        if not_modified is not None:
            return not_modified

    cache_key = build_query_cache_key(
        engine_key,
        fingerprint,
        "character-options",
        canonical_params,
    )
    cached = query_response_cache.get(cache_key)
    if cached is not None:
        return make_cached_json_response(
            cached,
            debug=debug,
            cache_status="HIT",
            private=is_private,
        )

    try:
        payload = get_character_builder_options(
            session,
            source_ids=source_ids,
            sections=resolved_sections,
            use_cache=False,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return store_and_build_json_response(
        cache_key,
        payload,
        etag=etag,
        debug=debug,
        private=is_private,
    )


@router.post("/calculate")
def calculate_character_endpoint(
    payload: CharacterCalculateRequest,
    session: DbSessionDep,
) -> dict[str, Any]:
    """Statelessly calculate Last Arc character sheet stats, modifiers, and rule warnings."""

    raw = payload.model_dump(exclude_unset=True)
    race_obj = None
    if payload.race_id is not None:
        race_obj = get_race_by_id(session, payload.race_id)
        if race_obj is None:
            raise HTTPException(
                status_code=400,
                detail=f"Race with id {payload.race_id} not found.",
            )
    elif payload.race_name:
        race_obj = get_race_by_name(session, payload.race_name)

    class_obj = None
    if payload.class_id is not None:
        class_obj = get_class_by_id(session, payload.class_id)
        if class_obj is None:
            raise HTTPException(
                status_code=400,
                detail=f"Class with id {payload.class_id} not found.",
            )
    elif payload.class_name:
        class_obj = get_class_by_name(session, payload.class_name)

    race_dict = race_to_dict(race_obj) if race_obj is not None else None
    class_dict = class_to_rule_dict(class_obj) if class_obj is not None else None
    class_dicts: list[dict[str, Any]] = [class_dict] if class_dict is not None else []
    if payload.classes:
        for entry in payload.classes:
            if not isinstance(entry, dict):
                continue
            mc_obj = None
            raw_cid = entry.get("class_id")
            if raw_cid is not None:
                if isinstance(raw_cid, bool) or not isinstance(raw_cid, (int, str)):
                    raise HTTPException(
                        status_code=400,
                        detail=f"Invalid class_id in classes entry: {raw_cid!r}.",
                    )
                try:
                    cid = int(raw_cid)
                except (TypeError, ValueError) as exc:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Invalid class_id in classes entry: {raw_cid!r}.",
                    ) from exc
                mc_obj = get_class_by_id(session, cid)
                if mc_obj is not None:
                    class_dicts.append(class_to_rule_dict(mc_obj))
            elif entry.get("class_name"):
                mc_obj = get_class_by_name(session, str(entry["class_name"]))
                if mc_obj is not None:
                    class_dicts.append(class_to_rule_dict(mc_obj))
    deferred_opts = get_character_builder_options(session, sections=["deferred"])

    try:
        return calculate_character_sheet(
            raw,
            race_dict=race_dict,
            class_dict=class_dict,
            class_dicts=class_dicts,
            technicks_catalog=deferred_opts.get("technicks") or [],
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/roll-attributes")
def roll_character_attributes_endpoint(
    payload: CharacterRollAttributesRequest | None = None,
) -> dict[str, Any]:
    """Roll 6 attribute scores using the Last Arc 2d6 balanced pair method (`b+6` and `19-b`)."""

    base_rolls = payload.base_rolls if payload is not None else None
    return roll_attribute_pairs(base_rolls=base_rolls)


@router.get("")
def list_user_characters_endpoint(
    user: CurrentUserDep,
    session: DbSessionDep,
    campaign_id: Annotated[
        UUID | None,
        Query(description="Filter characters belonging to a specific campaign."),
    ] = None,
) -> dict[str, Any]:
    """List characters owned by the authenticated user (or assigned to a viewable campaign)."""

    if campaign_id is not None:
        campaign = get_campaign_by_id(session, campaign_id)
        if campaign is None:
            raise HTTPException(status_code=404, detail="Campaign not found.")
        if not user_can_view_campaign(campaign, user.id):
            raise HTTPException(
                status_code=403,
                detail="You do not have permission to view this campaign's characters.",
            )
        characters = get_user_characters(
            session, user.id, campaign_id=campaign_id
        )
    else:
        characters = get_user_characters(session, user.id)

    return {
        "count": len(characters),
        "results": [
            {
                **character_to_dict(c, viewer_user_id=user.id),
                "can_edit": user_can_edit_character(c, user.id),
            }
            for c in characters
        ],
    }


@router.post("", status_code=201)
def create_character_endpoint(
    payload: CharacterCreateRequest,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> dict[str, Any]:
    """Create a character for the authenticated user (optionally assigning it to a campaign)."""

    target_campaign = None
    if payload.campaign_id is not None:
        target_campaign = get_campaign_by_id(session, payload.campaign_id)
        if target_campaign is None:
            raise HTTPException(status_code=404, detail="Campaign not found.")
        if not user_can_view_campaign(target_campaign, user.id):
            raise HTTPException(
                status_code=403,
                detail="You do not have permission to add a character to this campaign.",
            )

    try:
        character = create_character(
            session,
            user,
            payload.model_dump(),
        )
        if target_campaign is not None:
            upsert_campaign_character(
                session,
                target_campaign,
                character,
                user_id=user.id,
                active=payload.active,
            )
        session.commit()
    except ValueError as exc:
        session.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        **character_to_dict(character, viewer_user_id=user.id),
        "can_edit": True,
    }


@router.get("/{character_id}")
def get_character_endpoint(
    character_id: UUID,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> dict[str, Any]:
    """Fetch a single character owned by the authenticated user or visible in a shared campaign."""

    character = get_character_by_id(session, character_id)
    if character is None:
        raise HTTPException(status_code=404, detail="Character not found.")
    if not user_can_view_character(character, user.id):
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to view this character.",
        )
    return {
        **character_to_dict(character, viewer_user_id=user.id),
        "can_edit": user_can_edit_character(character, user.id),
    }


@router.patch("/{character_id}")
def update_character_endpoint(
    character_id: UUID,
    payload: CharacterUpdateRequest,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> dict[str, Any]:
    """Update a character owned by the authenticated user."""

    character = get_character_by_id(session, character_id)
    if character is None:
        raise HTTPException(status_code=404, detail="Character not found.")
    if not user_can_edit_character(character, user.id):
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to edit this character.",
        )

    try:
        updated = update_character(
            session,
            character,
            payload.model_dump(exclude_unset=True),
        )
        session.commit()
    except ValueError as exc:
        session.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        **character_to_dict(updated, viewer_user_id=user.id),
        "can_edit": True,
    }


@router.delete("/{character_id}")
def delete_character_endpoint(
    character_id: UUID,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> dict[str, Any]:
    """Delete a character owned by the authenticated user."""

    character = get_character_by_id(session, character_id)
    if character is None:
        raise HTTPException(status_code=404, detail="Character not found.")
    if not user_can_edit_character(character, user.id):
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to delete this character.",
        )

    delete_character(session, character)
    session.commit()
    return {"deleted": True, "id": str(character_id)}


__all__ = [
    "CharacterCalculateRequest",
    "CharacterCreateRequest",
    "CharacterRollAttributesRequest",
    "CharacterUpdateRequest",
    "calculate_character_endpoint",
    "characters_router",
    "create_character_endpoint",
    "delete_character_endpoint",
    "get_character_endpoint",
    "get_character_options_endpoint",
    "list_user_characters_endpoint",
    "roll_character_attributes_endpoint",
    "router",
    "update_character_endpoint",
]
