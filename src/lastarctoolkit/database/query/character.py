"""Create, read, update, and delete queries for Character entities."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from lastarctoolkit.database.models.web_models import Character, User
from lastarctoolkit.database.query.class_ import get_class_by_id
from lastarctoolkit.database.query.race import get_race_by_id
from lastarctoolkit.shared.encounter_logic import resolve_uuid as _resolve_uuid


def _validate_race_id(session: Session, race_id: Any) -> int | None:
    if race_id is None:
        return None
    resolved_race_id = int(race_id)
    if get_race_by_id(session, resolved_race_id) is None:
        raise ValueError(f"Race with id {resolved_race_id} not found.")
    return resolved_race_id


def _validate_class_id(session: Session, class_id: Any) -> int | None:
    if class_id is None:
        return None
    resolved_class_id = int(class_id)
    if get_class_by_id(session, resolved_class_id) is None:
        raise ValueError(f"Class with id {resolved_class_id} not found.")
    return resolved_class_id


def get_character_by_id(
    session: Session,
    character_id: UUID | str,
) -> Character | None:
    """Return the :class:`Character` with primary key *character_id*, or ``None``."""

    try:
        resolved_id = _resolve_uuid(character_id)
    except ValueError:
        return None
    return session.get(Character, resolved_id)


def get_user_characters(
    session: Session,
    user_id: UUID | str,
) -> list[Character]:
    """Return all :class:`Character` records belonging to *user_id*."""

    resolved_user_id = _resolve_uuid(user_id)
    stmt = (
        select(Character)
        .where(Character.user_id == resolved_user_id)
        .order_by(Character.name.asc(), Character.created_at.asc())
    )
    return list(session.scalars(stmt).all())


def create_character(
    session: Session,
    user: User | UUID | str,
    data: dict[str, Any],
) -> Character:
    """Create a :class:`Character` for *user* from *data*."""

    user_id = user.id if isinstance(user, User) else _resolve_uuid(user)
    name = str(data.get("name", "")).strip()
    if not name:
        raise ValueError("Character data must include a non-empty 'name'.")

    raw_level = data.get("level", 1)
    level = max(1, int(raw_level)) if raw_level is not None else 1

    race_id = _validate_race_id(session, data.get("race_id"))
    class_id = _validate_class_id(session, data.get("class_id"))
    max_hp = data.get("max_hp")
    max_mp = data.get("max_mp")
    init_bonus = data.get("init_bonus")
    extra_data = data.get("data")

    character = Character(
        user_id=user_id,
        name=name,
        level=level,
        race_id=race_id,
        class_id=class_id,
        max_hp=int(max_hp) if max_hp is not None else None,
        max_mp=int(max_mp) if max_mp is not None else None,
        init_bonus=(
            str(init_bonus).strip()
            if init_bonus is not None and str(init_bonus).strip()
            else None
        ),
        data=dict(extra_data) if isinstance(extra_data, dict) else {},
    )
    session.add(character)
    session.flush()
    return character


def update_character(
    session: Session,
    character: Character | UUID | str,
    data: dict[str, Any],
) -> Character:
    """Update an existing :class:`Character` record."""

    target = (
        character
        if isinstance(character, Character)
        else get_character_by_id(session, character)
    )
    if target is None:
        raise ValueError("Character not found.")

    if "name" in data:
        new_name = str(data["name"]).strip()
        if not new_name:
            raise ValueError("Character 'name' must not be empty.")
        target.name = new_name

    if "level" in data and data["level"] is not None:
        target.level = max(1, int(data["level"]))

    if "race_id" in data:
        target.race_id = _validate_race_id(session, data["race_id"])

    if "class_id" in data:
        target.class_id = _validate_class_id(session, data["class_id"])

    if "max_hp" in data:
        target.max_hp = (
            int(data["max_hp"]) if data["max_hp"] is not None else None
        )

    if "max_mp" in data:
        target.max_mp = (
            int(data["max_mp"]) if data["max_mp"] is not None else None
        )

    if "init_bonus" in data:
        raw_init = data["init_bonus"]
        target.init_bonus = (
            str(raw_init).strip()
            if raw_init is not None and str(raw_init).strip()
            else None
        )

    if "data" in data:
        raw_extra = data["data"]
        target.data = dict(raw_extra) if isinstance(raw_extra, dict) else {}

    session.flush()
    return target


def delete_character(
    session: Session,
    character: Character | UUID | str,
) -> bool:
    """Delete a :class:`Character` record. Return ``True`` if deleted."""

    target = (
        character
        if isinstance(character, Character)
        else get_character_by_id(session, character)
    )
    if target is None:
        return False

    session.delete(target)
    session.flush()
    return True


def character_to_dict(character: Character) -> dict[str, Any]:
    """Serialize a :class:`Character` model into a dictionary."""

    return {
        "id": str(character.id),
        "user_id": str(character.user_id),
        "name": character.name,
        "level": character.level,
        "race_id": character.race_id,
        "race_name": character.race.name if character.race is not None else None,
        "class_id": character.class_id,
        "class_name": (
            character.base_class.name
            if character.base_class is not None
            else None
        ),
        "max_hp": character.max_hp,
        "max_mp": character.max_mp,
        "init_bonus": character.init_bonus,
        "data": dict(character.data) if character.data else {},
        "created_at": (
            character.created_at.isoformat() if character.created_at else None
        ),
        "updated_at": (
            character.updated_at.isoformat() if character.updated_at else None
        ),
    }


__all__ = [
    "character_to_dict",
    "create_character",
    "delete_character",
    "get_character_by_id",
    "get_user_characters",
    "update_character",
]
