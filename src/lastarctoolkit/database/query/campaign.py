"""Create, read, update, and delete queries for Campaign entities and links."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from lastarctoolkit.database.models.book_models import Book
from lastarctoolkit.database.models.web_models import (
    Campaign,
    CampaignCharacter,
    CampaignEncounter,
    CampaignSource,
    Character,
    Encounter,
    User,
)
from lastarctoolkit.database.query.book import get_book_by_id, get_books
from lastarctoolkit.database.query.character import (
    character_to_dict,
    get_character_by_id,
)
from lastarctoolkit.shared.encounter_logic import resolve_uuid as _resolve_uuid


def get_campaign_by_id(
    session: Session,
    campaign_id: UUID | str,
) -> Campaign | None:
    """Return the :class:`Campaign` with primary key *campaign_id*, or ``None``."""

    try:
        resolved_id = _resolve_uuid(campaign_id)
    except ValueError:
        return None
    return session.get(Campaign, resolved_id)


def user_can_view_campaign(
    campaign: Campaign,
    user_id: UUID | str | None,
) -> bool:
    """Return ``True`` when *user_id* may view *campaign*."""

    if campaign.public:
        return True
    if user_id is None:
        return False
    try:
        resolved_user_id = _resolve_uuid(user_id)
    except ValueError:
        return False
    if campaign.creator_id == resolved_user_id:
        return True
    return any(
        cc.user_id == resolved_user_id for cc in campaign.campaign_characters
    )


def user_can_edit_campaign(
    campaign: Campaign,
    user_id: UUID | str | None,
) -> bool:
    """Return ``True`` when *user_id* is the creator of *campaign*."""

    if user_id is None:
        return False
    try:
        resolved_user_id = _resolve_uuid(user_id)
    except ValueError:
        return False
    return campaign.creator_id == resolved_user_id


def list_campaigns(
    session: Session,
    *,
    user_id: UUID | str | None = None,
    include_public: bool = True,
) -> list[Campaign]:
    """Return :class:`Campaign` records visible to *user_id*."""

    conditions = []
    if include_public:
        conditions.append(Campaign.public.is_(True))

    if user_id is not None:
        resolved_user_id = _resolve_uuid(user_id)
        member_campaign_ids = select(CampaignCharacter.campaign_id).where(
            CampaignCharacter.user_id == resolved_user_id
        )
        conditions.append(Campaign.creator_id == resolved_user_id)
        conditions.append(Campaign.campaign_id.in_(member_campaign_ids))

    if not conditions:
        return []

    stmt = (
        select(Campaign)
        .options(
            joinedload(Campaign.creator),
            selectinload(Campaign.campaign_sources).joinedload(
                CampaignSource.book
            ),
            selectinload(Campaign.campaign_characters)
            .joinedload(CampaignCharacter.character)
            .joinedload(Character.race),
            selectinload(Campaign.campaign_characters)
            .joinedload(CampaignCharacter.character)
            .joinedload(Character.base_class),
            selectinload(Campaign.campaign_encounters)
            .joinedload(CampaignEncounter.encounter)
            .joinedload(Encounter.state),
            selectinload(Campaign.campaign_encounters)
            .joinedload(CampaignEncounter.encounter)
            .selectinload(Encounter.encounter_monsters),
        )
        .where(or_(*conditions))
        .order_by(Campaign.created_at.desc(), Campaign.name.asc())
    )
    return list(session.scalars(stmt).all())


def set_campaign_sources(
    session: Session,
    campaign: Campaign | UUID | str,
    sources: Iterable[dict[str, Any] | Book | UUID | str],
) -> list[CampaignSource]:
    """Configure :class:`CampaignSource` records for *campaign*.

    Each item in *sources* can be:
    - a ``dict`` with ``{"book_id": <UUID|str>, "enabled": <bool>}``
    - a :class:`Book`, ``UUID``, or ``str`` book UUID (treated as ``enabled=True``,
      while any other existing books in the database are marked ``enabled=False``).
    """

    target = (
        campaign
        if isinstance(campaign, Campaign)
        else get_campaign_by_id(session, campaign)
    )
    if target is None:
        raise ValueError("Campaign not found.")

    source_list = list(sources)
    existing_by_book: dict[UUID, CampaignSource] = {
        cs.book_id: cs for cs in target.campaign_sources
    }

    if source_list and all(isinstance(item, dict) for item in source_list):
        for item in source_list:
            assert isinstance(item, dict)
            raw_book_id = item.get("book_id") or item.get("uuid")
            if raw_book_id is None:
                continue
            book_uuid = _resolve_uuid(raw_book_id)
            book = get_book_by_id(session, book_uuid)
            if book is None:
                raise ValueError(f"Book '{book_uuid}' not found.")
            enabled = bool(item.get("enabled", True))
            if book_uuid in existing_by_book:
                existing_by_book[book_uuid].enabled = enabled
            else:
                new_source = CampaignSource(book_id=book_uuid, enabled=enabled)
                target.campaign_sources.append(new_source)
                existing_by_book[book_uuid] = new_source
    else:
        enabled_book_ids: set[UUID] = set()
        for item in source_list:
            if isinstance(item, Book):
                enabled_book_ids.add(item.uuid)
            elif isinstance(item, dict):
                raw_id = item.get("book_id") or item.get("uuid")
                if raw_id is not None and bool(item.get("enabled", True)):
                    enabled_book_ids.add(_resolve_uuid(raw_id))
            else:
                enabled_book_ids.add(_resolve_uuid(item))

        all_books = get_books(session)
        known_book_ids = {b.uuid for b in all_books}
        for book_uuid in enabled_book_ids:
            if book_uuid not in known_book_ids:
                raise ValueError(f"Book '{book_uuid}' not found.")

        for book_uuid in known_book_ids:
            is_enabled = book_uuid in enabled_book_ids
            if book_uuid in existing_by_book:
                existing_by_book[book_uuid].enabled = is_enabled
            else:
                new_source = CampaignSource(
                    book_id=book_uuid, enabled=is_enabled
                )
                target.campaign_sources.append(new_source)
                existing_by_book[book_uuid] = new_source

    session.flush()
    return list(target.campaign_sources)


def create_campaign(
    session: Session,
    creator: User | UUID | str,
    data: dict[str, Any] | None = None,
    *,
    name: str | None = None,
    description: str | None = None,
    public: bool | None = None,
    source_ids: Iterable[dict[str, Any] | Book | UUID | str] | None = None,
) -> Campaign:
    """Create and persist a :class:`Campaign`."""

    payload = dict(data or {})
    creator_id = (
        creator.id if isinstance(creator, User) else _resolve_uuid(creator)
    )

    raw_name = name if name is not None else payload.get("name")
    resolved_name = (
        str(raw_name).strip()
        if raw_name is not None and str(raw_name).strip()
        else "Untitled Campaign"
    )
    raw_desc = (
        description if description is not None else payload.get("description", "")
    )
    resolved_desc = str(raw_desc).strip() if raw_desc is not None else ""
    raw_public = public if public is not None else payload.get("public", False)

    campaign = Campaign(
        creator_id=creator_id,
        name=resolved_name,
        description=resolved_desc,
        public=bool(raw_public),
    )
    session.add(campaign)
    session.flush()

    resolved_sources = (
        source_ids
        if source_ids is not None
        else payload.get("sources", payload.get("source_ids"))
    )
    if resolved_sources is not None:
        set_campaign_sources(session, campaign, resolved_sources)
    else:
        for book in get_books(session):
            campaign.campaign_sources.append(
                CampaignSource(book_id=book.uuid, enabled=True)
            )
        session.flush()

    return campaign


def update_campaign(
    session: Session,
    campaign: Campaign | UUID | str,
    data: dict[str, Any],
) -> Campaign:
    """Update a :class:`Campaign` record."""

    target = (
        campaign
        if isinstance(campaign, Campaign)
        else get_campaign_by_id(session, campaign)
    )
    if target is None:
        raise ValueError("Campaign not found.")

    if "name" in data and data["name"] is not None:
        clean_name = str(data["name"]).strip()
        if not clean_name:
            raise ValueError("Campaign 'name' must not be empty.")
        target.name = clean_name

    if "description" in data:
        target.description = (
            str(data["description"]).strip()
            if data["description"] is not None
            else ""
        )

    if "public" in data and data["public"] is not None:
        target.public = bool(data["public"])

    if "sources" in data and data["sources"] is not None:
        set_campaign_sources(session, target, data["sources"])
    elif "source_ids" in data and data["source_ids"] is not None:
        set_campaign_sources(session, target, data["source_ids"])

    session.flush()
    return target


def delete_campaign(
    session: Session,
    campaign: Campaign | UUID | str,
) -> bool:
    """Delete a :class:`Campaign`. Return ``True`` if deleted."""

    target = (
        campaign
        if isinstance(campaign, Campaign)
        else get_campaign_by_id(session, campaign)
    )
    if target is None:
        return False

    session.delete(target)
    session.flush()
    return True


def upsert_campaign_character(
    session: Session,
    campaign: Campaign | UUID | str,
    character: Character | UUID | str,
    *,
    user_id: UUID | str | None = None,
    active: bool = True,
) -> CampaignCharacter:
    """Add or update a :class:`CampaignCharacter` association."""

    target_campaign = (
        campaign
        if isinstance(campaign, Campaign)
        else get_campaign_by_id(session, campaign)
    )
    if target_campaign is None:
        raise ValueError("Campaign not found.")

    target_char = (
        character
        if isinstance(character, Character)
        else get_character_by_id(session, character)
    )
    if target_char is None:
        raise ValueError("Character not found.")

    resolved_user_id = (
        _resolve_uuid(user_id) if user_id is not None else target_char.user_id
    )

    existing = session.get(
        CampaignCharacter,
        (target_campaign.campaign_id, target_char.id),
    )
    if existing is None:
        existing = CampaignCharacter(
            campaign=target_campaign,
            character=target_char,
            user_id=resolved_user_id,
            active=bool(active),
        )
        session.add(existing)
    else:
        existing.user_id = resolved_user_id
        existing.active = bool(active)

    session.flush()
    return existing


def remove_campaign_character(
    session: Session,
    campaign: Campaign | UUID | str,
    character_id: UUID | str,
) -> bool:
    """Remove a character from a campaign. Return ``True`` if removed."""

    target_campaign = (
        campaign
        if isinstance(campaign, Campaign)
        else get_campaign_by_id(session, campaign)
    )
    if target_campaign is None:
        return False
    char_uuid = _resolve_uuid(character_id)

    link = session.get(
        CampaignCharacter, (target_campaign.campaign_id, char_uuid)
    )
    if link is None:
        return False

    character_obj = link.character
    session.delete(link)
    session.flush()
    session.expire(target_campaign, ["campaign_characters", "characters"])
    if character_obj is not None:
        session.expire(character_obj, ["campaign_links", "campaigns"])
    return True


def attach_campaign_encounter(
    session: Session,
    campaign: Campaign | UUID | str,
    encounter: Encounter | UUID | str,
) -> CampaignEncounter:
    """Idempotently link an :class:`Encounter` to a :class:`Campaign`."""

    target_campaign = (
        campaign
        if isinstance(campaign, Campaign)
        else get_campaign_by_id(session, campaign)
    )
    if target_campaign is None:
        raise ValueError("Campaign not found.")

    target_encounter = (
        encounter
        if isinstance(encounter, Encounter)
        else session.get(Encounter, _resolve_uuid(encounter))
    )
    if target_encounter is None:
        raise ValueError("Encounter not found.")

    link = session.get(
        CampaignEncounter,
        (target_campaign.campaign_id, target_encounter.id),
    )
    if link is None:
        link = CampaignEncounter(
            campaign=target_campaign,
            encounter=target_encounter,
        )
        session.add(link)
        session.flush()
    return link


def detach_campaign_encounter(
    session: Session,
    campaign: Campaign | UUID | str,
    encounter_id: UUID | str,
) -> bool:
    """Remove an :class:`Encounter` link from a :class:`Campaign`."""

    target_campaign = (
        campaign
        if isinstance(campaign, Campaign)
        else get_campaign_by_id(session, campaign)
    )
    if target_campaign is None:
        return False
    encounter_uuid = _resolve_uuid(encounter_id)

    link = session.get(
        CampaignEncounter, (target_campaign.campaign_id, encounter_uuid)
    )
    if link is None:
        return False

    encounter_obj = link.encounter
    session.delete(link)
    session.flush()
    session.expire(target_campaign, ["campaign_encounters", "encounters"])
    if encounter_obj is not None:
        session.expire(encounter_obj, ["campaign_links", "campaigns"])
    return True


def campaign_to_dict(
    campaign: Campaign,
    *,
    include_details: bool = True,
    viewer_user_id: UUID | str | None = None,
) -> dict[str, Any]:
    """Serialize a :class:`Campaign` into a dictionary."""

    payload: dict[str, Any] = {
        "campaign_id": str(campaign.campaign_id),
        "creator_id": str(campaign.creator_id),
        "creator_name": (
            campaign.creator.name if campaign.creator is not None else None
        ),
        "name": campaign.name,
        "description": campaign.description or "",
        "public": bool(campaign.public),
        "created_at": (
            campaign.created_at.isoformat() if campaign.created_at else None
        ),
        "updated_at": (
            campaign.updated_at.isoformat() if campaign.updated_at else None
        ),
    }

    if include_details:
        payload["sources"] = [
            {
                "campaign_id": str(cs.campaign_id),
                "book_id": str(cs.book_id),
                "book_name": cs.book.name if cs.book is not None else None,
                "enabled": bool(cs.enabled),
            }
            for cs in campaign.campaign_sources
        ]
        payload["characters"] = [
            {
                "campaign_id": str(cc.campaign_id),
                "character_id": str(cc.character_id),
                "user_id": str(cc.user_id),
                "active": bool(cc.active),
                "character": (
                    character_to_dict(
                        cc.character, viewer_user_id=viewer_user_id
                    )
                    if cc.character is not None
                    else None
                ),
                "created_at": (
                    cc.created_at.isoformat() if cc.created_at else None
                ),
                "updated_at": (
                    cc.updated_at.isoformat() if cc.updated_at else None
                ),
            }
            for cc in campaign.campaign_characters
        ]
        payload["encounters"] = [
            {
                "campaign_id": str(ce.campaign_id),
                "encounter_id": str(ce.encounter_id),
                "name": (
                    ce.encounter.name if ce.encounter is not None else None
                ),
                "summary": (
                    ce.encounter.summary if ce.encounter is not None else None
                ),
                "player_count": (
                    ce.encounter.player_count
                    if ce.encounter is not None
                    else None
                ),
                "status": (
                    ce.encounter.state.status
                    if ce.encounter is not None
                    and ce.encounter.state is not None
                    else "building"
                ),
                "total_monsters": (
                    sum(em.count for em in ce.encounter.encounter_monsters)
                    if ce.encounter is not None
                    else 0
                ),
                "created_at": (
                    ce.created_at.isoformat() if ce.created_at else None
                ),
                "updated_at": (
                    ce.updated_at.isoformat() if ce.updated_at else None
                ),
            }
            for ce in campaign.campaign_encounters
        ]

    return payload


__all__ = [
    "attach_campaign_encounter",
    "campaign_to_dict",
    "create_campaign",
    "delete_campaign",
    "detach_campaign_encounter",
    "get_campaign_by_id",
    "list_campaigns",
    "remove_campaign_character",
    "set_campaign_sources",
    "update_campaign",
    "upsert_campaign_character",
    "user_can_edit_campaign",
    "user_can_view_campaign",
]
