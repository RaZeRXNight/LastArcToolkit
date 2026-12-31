"""Campaign and Source Book API endpoints for Last Arc Toolkit."""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from lastarctoolkit.database.query.book import book_to_dict, get_books
from lastarctoolkit.database.query.campaign import (
    attach_campaign_encounter,
    campaign_to_dict,
    create_campaign,
    delete_campaign,
    detach_campaign_encounter,
    get_campaign_by_id,
    list_campaigns,
    remove_campaign_character,
    set_campaign_sources,
    update_campaign,
    upsert_campaign_character,
    user_can_edit_campaign,
    user_can_view_campaign,
)
from lastarctoolkit.database.query.character import get_character_by_id
from lastarctoolkit.database.query.encounter import (
    MAX_CHARACTER_LEVEL,
    MAX_PARTY_SIZE,
    MAX_ROSTER_ENTRIES,
    create_encounter,
    get_encounter_by_id,
    user_can_edit_encounter,
)
from lastarctoolkit.web.backend.apis.auth import (
    CurrentUserDep,
    DbSessionDep,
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

router = APIRouter(prefix="/v1/api", tags=["campaigns"])
campaigns_router = router


class CampaignCreateRequest(BaseModel):
    """Payload for ``POST /v1/api/campaigns``."""

    name: str = "Untitled Campaign"
    description: str | None = ""
    public: bool = False
    sources: list[dict[str, Any] | str] | None = None


class CampaignUpdateRequest(BaseModel):
    """Payload for ``PATCH /v1/api/campaigns/{campaign_id}``."""

    name: str | None = None
    description: str | None = None
    public: bool | None = None
    sources: list[dict[str, Any] | str] | None = None


class CampaignSourcesUpdateRequest(BaseModel):
    """Payload for ``PUT /v1/api/campaigns/{campaign_id}/sources``."""

    sources: list[dict[str, Any] | str]


class CampaignCharacterUpsertRequest(BaseModel):
    """Payload for ``POST /v1/api/campaigns/{campaign_id}/characters``."""

    character_id: UUID
    active: bool = True


class CampaignEncounterRequest(BaseModel):
    """Payload for ``POST /v1/api/campaigns/{campaign_id}/encounters``."""

    encounter_id: UUID | None = None
    name: str | None = None
    summary: str | None = None
    player_count: int | None = Field(default=None, ge=1, le=MAX_PARTY_SIZE)
    player_levels: (
        list[Annotated[int, Field(ge=1, le=MAX_CHARACTER_LEVEL)]] | None
    ) = Field(default=None, max_length=MAX_PARTY_SIZE)
    monsters: list[dict[str, Any]] | None = Field(
        default=None, max_length=MAX_ROSTER_ENTRIES
    )


@router.get("/books")
def list_books_endpoint(
    request: Request,
    session: DbSessionDep,
) -> Any:
    """List all imported source books."""

    debug = is_request_debug(request)
    fingerprint = get_catalog_fingerprint(session)
    engine_key = get_engine_cache_key(session)
    etag = build_weak_etag(fingerprint, "books")
    not_modified = check_not_modified(request, etag=etag)
    if not_modified is not None:
        return not_modified

    cache_key = build_query_cache_key(engine_key, fingerprint, "books")
    cached = query_response_cache.get(cache_key)
    if cached is not None:
        return make_cached_json_response(
            cached,
            debug=debug,
            cache_status="HIT",
        )

    books = get_books(session)
    return store_and_build_json_response(
        cache_key,
        {
            "count": len(books),
            "results": [book_to_dict(b) for b in books],
        },
        etag=etag,
        debug=debug,
    )


@router.get("/campaigns")
def list_campaigns_endpoint(
    user: CurrentUserDep,
    session: DbSessionDep,
    include_public: Annotated[
        bool,
        Query(description="Include public campaigns in the response."),
    ] = True,
) -> dict[str, Any]:
    """List campaigns visible to the authenticated user."""

    campaigns = list_campaigns(
        session,
        user_id=user.id,
        include_public=include_public,
    )
    return {
        "count": len(campaigns),
        "results": [
            campaign_to_dict(c, include_details=True, viewer_user_id=user.id) for c in campaigns
        ],
    }


@router.post("/campaigns", status_code=201)
def create_campaign_endpoint(
    payload: CampaignCreateRequest,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> dict[str, Any]:
    """Create a new campaign owned by the authenticated user."""

    try:
        campaign = create_campaign(
            session,
            user,
            name=payload.name,
            description=payload.description,
            public=payload.public,
            source_ids=payload.sources,
        )
        session.commit()
    except ValueError as exc:
        session.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return campaign_to_dict(campaign, include_details=True, viewer_user_id=user.id)


@router.get("/campaigns/{campaign_id}")
def get_campaign_endpoint(
    campaign_id: UUID,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> dict[str, Any]:
    """Get a campaign with its enabled sources, characters, and encounters."""

    campaign = get_campaign_by_id(session, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")

    if not user_can_view_campaign(campaign, user.id):
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to view this campaign.",
        )

    return campaign_to_dict(campaign, include_details=True, viewer_user_id=user.id)


@router.patch("/campaigns/{campaign_id}")
def update_campaign_endpoint(
    campaign_id: UUID,
    payload: CampaignUpdateRequest,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> dict[str, Any]:
    """Update a campaign (creator only)."""

    campaign = get_campaign_by_id(session, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    if not user_can_edit_campaign(campaign, user.id):
        raise HTTPException(
            status_code=403,
            detail="Only the campaign creator can update this campaign.",
        )

    try:
        updated = update_campaign(
            session,
            campaign,
            payload.model_dump(exclude_unset=True),
        )
        session.commit()
    except ValueError as exc:
        session.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return campaign_to_dict(updated, include_details=True, viewer_user_id=user.id)


@router.delete("/campaigns/{campaign_id}")
def delete_campaign_endpoint(
    campaign_id: UUID,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> dict[str, Any]:
    """Delete a campaign (creator only)."""

    campaign = get_campaign_by_id(session, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    if not user_can_edit_campaign(campaign, user.id):
        raise HTTPException(
            status_code=403,
            detail="Only the campaign creator can delete this campaign.",
        )

    delete_campaign(session, campaign)
    session.commit()
    return {"deleted": True, "campaign_id": str(campaign_id)}


@router.put("/campaigns/{campaign_id}/sources")
def update_campaign_sources_endpoint(
    campaign_id: UUID,
    payload: CampaignSourcesUpdateRequest,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> dict[str, Any]:
    """Update enabled Book sources for a campaign (creator only)."""

    campaign = get_campaign_by_id(session, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    if not user_can_edit_campaign(campaign, user.id):
        raise HTTPException(
            status_code=403,
            detail="Only the campaign creator can update campaign sources.",
        )

    try:
        set_campaign_sources(session, campaign, payload.sources)
        session.commit()
    except ValueError as exc:
        session.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return campaign_to_dict(campaign, include_details=True, viewer_user_id=user.id)


@router.post("/campaigns/{campaign_id}/characters")
def upsert_campaign_character_endpoint(
    campaign_id: UUID,
    payload: CampaignCharacterUpsertRequest,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> dict[str, Any]:
    """Add a character to a campaign or toggle its active flag."""

    campaign = get_campaign_by_id(session, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")

    character = get_character_by_id(session, payload.character_id)
    if character is None:
        raise HTTPException(status_code=404, detail="Character not found.")

    is_creator = user_can_edit_campaign(campaign, user.id)
    is_char_owner = character.user_id == user.id
    is_existing_member = any(
        cc.character_id == character.id for cc in campaign.campaign_characters
    )
    if not (
        (is_char_owner and user_can_view_campaign(campaign, user.id))
        or (is_creator and is_existing_member)
    ):
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to modify this character in the campaign.",
        )

    try:
        upsert_campaign_character(
            session,
            campaign,
            character,
            user_id=character.user_id,
            active=payload.active,
        )
        session.commit()
    except ValueError as exc:
        session.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return campaign_to_dict(campaign, include_details=True, viewer_user_id=user.id)


@router.delete("/campaigns/{campaign_id}/characters/{character_id}")
def remove_campaign_character_endpoint(
    campaign_id: UUID,
    character_id: UUID,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> dict[str, Any]:
    """Remove a character from a campaign."""

    campaign = get_campaign_by_id(session, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")

    character = get_character_by_id(session, character_id)
    is_creator = user_can_edit_campaign(campaign, user.id)
    is_char_owner = character is not None and character.user_id == user.id
    if not is_creator and not is_char_owner:
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to remove this character from the campaign.",
        )

    removed = remove_campaign_character(session, campaign, character_id)
    if not removed:
        raise HTTPException(
            status_code=404,
            detail="Character is not part of this campaign.",
        )
    session.commit()
    return campaign_to_dict(campaign, include_details=True, viewer_user_id=user.id)


@router.post("/campaigns/{campaign_id}/encounters")
def attach_or_create_campaign_encounter_endpoint(
    campaign_id: UUID,
    payload: CampaignEncounterRequest,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> dict[str, Any]:
    """Attach an existing encounter or create a new encounter for a campaign (creator only)."""

    campaign = get_campaign_by_id(session, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    if not user_can_edit_campaign(campaign, user.id):
        raise HTTPException(
            status_code=403,
            detail="Only the campaign creator can manage campaign encounters.",
        )

    try:
        if payload.encounter_id is not None:
            target_encounter = get_encounter_by_id(session, payload.encounter_id)
            if target_encounter is None:
                raise HTTPException(status_code=404, detail="Encounter not found.")
            if not user_can_edit_encounter(target_encounter, user.id):
                raise HTTPException(
                    status_code=403,
                    detail="You do not have permission to attach this encounter.",
                )
            attach_campaign_encounter(session, campaign, target_encounter)
        else:
            active_chars = [
                cc.character
                for cc in campaign.campaign_characters
                if cc.active and cc.character is not None
            ]
            resolved_player_count = (
                payload.player_count
                if payload.player_count is not None
                else (len(active_chars) if active_chars else 4)
            )
            resolved_player_levels = (
                payload.player_levels
                if payload.player_levels is not None
                else (
                    [c.level for c in active_chars]
                    if active_chars
                    else [1] * resolved_player_count
                )
            )
            create_encounter(
                session,
                {
                    "name": payload.name or "Untitled Encounter",
                    "summary": payload.summary or "",
                    "player_count": resolved_player_count,
                    "player_levels": resolved_player_levels,
                    "monsters": payload.monsters or [],
                },
                creator=user,
                campaign=campaign,
            )
        session.commit()
    except ValueError as exc:
        session.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return campaign_to_dict(campaign, include_details=True, viewer_user_id=user.id)


@router.delete("/campaigns/{campaign_id}/encounters/{encounter_id}")
def detach_campaign_encounter_endpoint(
    campaign_id: UUID,
    encounter_id: UUID,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> dict[str, Any]:
    """Detach an encounter from a campaign (creator only)."""

    campaign = get_campaign_by_id(session, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    if not user_can_edit_campaign(campaign, user.id):
        raise HTTPException(
            status_code=403,
            detail="Only the campaign creator can detach campaign encounters.",
        )

    removed = detach_campaign_encounter(session, campaign, encounter_id)
    if not removed:
        raise HTTPException(
            status_code=404,
            detail="Encounter is not linked to this campaign.",
        )
    session.commit()
    return campaign_to_dict(campaign, include_details=True, viewer_user_id=user.id)


__all__ = [
    "CampaignCharacterUpsertRequest",
    "CampaignCreateRequest",
    "CampaignEncounterRequest",
    "CampaignSourcesUpdateRequest",
    "CampaignUpdateRequest",
    "attach_or_create_campaign_encounter_endpoint",
    "campaigns_router",
    "create_campaign_endpoint",
    "delete_campaign_endpoint",
    "detach_campaign_encounter_endpoint",
    "get_campaign_endpoint",
    "list_books_endpoint",
    "list_campaigns_endpoint",
    "remove_campaign_character_endpoint",
    "router",
    "update_campaign_endpoint",
    "update_campaign_sources_endpoint",
    "upsert_campaign_character_endpoint",
]
