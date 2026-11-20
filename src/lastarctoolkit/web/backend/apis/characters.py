"""Character CRUD API endpoints for Last Arc Toolkit."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from lastarctoolkit.database.query.character import (
    character_to_dict,
    create_character,
    delete_character,
    get_character_by_id,
    get_user_characters,
    update_character,
)
from lastarctoolkit.web.backend.apis.auth import CurrentUserDep, DbSessionDep

router = APIRouter(prefix="/v1/api/characters", tags=["characters"])
characters_router = router


class CharacterCreateRequest(BaseModel):
    """Payload for ``POST /v1/api/characters``."""

    name: str
    level: int = 1
    race_id: int | None = None
    class_id: int | None = None
    max_hp: int | None = None
    max_mp: int | None = None
    init_bonus: str | None = None
    data: dict[str, Any] | None = None


class CharacterUpdateRequest(BaseModel):
    """Payload for ``PATCH /v1/api/characters/{character_id}``."""

    name: str | None = None
    level: int | None = None
    race_id: int | None = None
    class_id: int | None = None
    max_hp: int | None = None
    max_mp: int | None = None
    init_bonus: str | None = None
    data: dict[str, Any] | None = None


@router.get("")
def list_user_characters_endpoint(
    user: CurrentUserDep,
    session: DbSessionDep,
) -> dict[str, Any]:
    """List characters owned by the authenticated user."""

    characters = get_user_characters(session, user.id)
    return {
        "count": len(characters),
        "results": [character_to_dict(c) for c in characters],
    }


@router.post("", status_code=201)
def create_character_endpoint(
    payload: CharacterCreateRequest,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> dict[str, Any]:
    """Create a character for the authenticated user."""

    try:
        character = create_character(
            session,
            user,
            payload.model_dump(),
        )
        session.commit()
    except ValueError as exc:
        session.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return character_to_dict(character)


@router.get("/{character_id}")
def get_character_endpoint(
    character_id: UUID,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> dict[str, Any]:
    """Fetch a single character owned by the authenticated user."""

    character = get_character_by_id(session, character_id)
    if character is None:
        raise HTTPException(status_code=404, detail="Character not found.")
    if character.user_id != user.id:
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to view this character.",
        )
    return character_to_dict(character)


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
    if character.user_id != user.id:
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

    return character_to_dict(updated)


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
    if character.user_id != user.id:
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to delete this character.",
        )

    delete_character(session, character)
    session.commit()
    return {"deleted": True, "id": str(character_id)}


__all__ = [
    "CharacterCreateRequest",
    "CharacterUpdateRequest",
    "characters_router",
    "create_character_endpoint",
    "delete_character_endpoint",
    "get_character_endpoint",
    "list_user_characters_endpoint",
    "router",
    "update_character_endpoint",
]
