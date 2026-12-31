"""Create, read, update, and delete queries for Character entities."""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Sequence
import copy
from threading import Lock
import time
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, object_session, selectinload

from lastarctoolkit.database.models.book_models import (
    Aeon,
    BaseClass,
    Book,
    ClassSkill,
    ClassTalentTree,
    ClassTechnick,
    Equipage,
    Magick,
    MagickEquipage,
    Performance,
    Race,
    Skill,
    SupplementalTalentTree,
    Technick,
)
from lastarctoolkit.database.models.web_models import (
    CampaignCharacter,
    Character,
    User,
)
from lastarctoolkit.database.query.aeon import aeon_to_dict
from lastarctoolkit.database.query.class_ import (
    class_to_dict,
    get_class_by_id,
    get_class_by_name,
)
from lastarctoolkit.database.query.equipage import equipage_to_dict
from lastarctoolkit.database.query.magick import magick_to_dict
from lastarctoolkit.database.query.performance import performance_to_dict
from lastarctoolkit.database.query.race import (
    get_race_by_id,
    get_race_by_name,
    race_to_dict,
)
from lastarctoolkit.database.query.technick import technick_to_dict
from lastarctoolkit.shared.character_logic import (
    build_canonical_skills_catalog,
    calculate_character_sheet,
    parse_class_rules,
    parse_cost_value,
    parse_race_rules,
)
from lastarctoolkit.shared.database_query import resolve_uuid as _resolve_uuid

_BUILDER_DATA_KEYS = frozenset(
    {
        "classes",
        "attribute_method",
        "base_attributes",
        "racial_attribute_choice",
        "elven_heritage_defence",
        "level_attribute_increases",
        "trained_skills",
        "focused_skills",
        "character_technicks",
        "class_bonus_technicks",
        "talents",
        "spells",
        "performances",
        "aeons",
        "misc_modifiers",
    }
)

CHARACTER_BUILDER_OPTION_SECTIONS: tuple[str, ...] = (
    "races",
    "classes",
    "skills",
    "technicks",
    "magick",
    "performances",
    "equipage",
    "aeons",
)
CHARACTER_BUILDER_CORE_SECTIONS: tuple[str, ...] = (
    "races",
    "classes",
    "skills",
)
CHARACTER_BUILDER_DEFERRED_SECTIONS: tuple[str, ...] = (
    "technicks",
    "magick",
    "performances",
    "equipage",
    "aeons",
)

_OPTIONS_CACHE_TTL_SECONDS = 300.0
_OPTIONS_CACHE_MAX_ENTRIES = 64
_OPTIONS_CACHE_LOCK = Lock()
_OPTIONS_CACHE: OrderedDict[
    tuple[int, tuple[UUID, ...] | None, tuple[str, ...]],
    tuple[float, dict[str, Any]],
] = OrderedDict()


def _prune_expired_options_cache_locked(now: float) -> None:
    """Evict any expired entries from ``_OPTIONS_CACHE`` (caller holds lock)."""

    expired_keys = [
        key
        for key, (ts, _payload) in _OPTIONS_CACHE.items()
        if (now - ts) >= _OPTIONS_CACHE_TTL_SECONDS
    ]
    for key in expired_keys:
        _OPTIONS_CACHE.pop(key, None)


def clear_character_builder_options_cache() -> None:
    """Clear the in-memory character builder options cache."""

    with _OPTIONS_CACHE_LOCK:
        _OPTIONS_CACHE.clear()


def resolve_character_builder_sections(
    sections: Sequence[str] | None = None,
) -> tuple[str, ...]:
    """Expand and validate requested option sections (including 'core', 'deferred', 'all')."""

    if not sections:
        return CHARACTER_BUILDER_OPTION_SECTIONS

    resolved: list[str] = []
    valid_set = set(CHARACTER_BUILDER_OPTION_SECTIONS)
    for raw in sections:
        token = str(raw).strip().casefold()
        if not token:
            continue
        if token == "all":
            expanded: Sequence[str] = CHARACTER_BUILDER_OPTION_SECTIONS
        elif token == "core":
            expanded = CHARACTER_BUILDER_CORE_SECTIONS
        elif token == "deferred":
            expanded = CHARACTER_BUILDER_DEFERRED_SECTIONS
        elif token in valid_set:
            expanded = (token,)
        else:
            raise ValueError(
                f"Unknown character builder option section: {raw!r}. "
                f"Valid sections: {', '.join(CHARACTER_BUILDER_OPTION_SECTIONS)}, core, deferred, all."
            )
        for sec in expanded:
            if sec not in resolved:
                resolved.append(sec)

    return tuple(resolved) if resolved else CHARACTER_BUILDER_OPTION_SECTIONS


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


def user_can_edit_character(
    character: Character,
    user_id: UUID | str | None,
) -> bool:
    """Return ``True`` when *user_id* owns *character*."""

    if user_id is None:
        return False
    try:
        resolved_user_id = _resolve_uuid(user_id)
    except ValueError:
        return False
    return character.user_id == resolved_user_id


def user_can_view_character(
    character: Character,
    user_id: UUID | str | None,
) -> bool:
    """Return ``True`` when *user_id* owns *character* or can view any campaign containing it."""

    if user_can_edit_character(character, user_id):
        return True
    if user_id is None:
        return False
    try:
        resolved_user_id = _resolve_uuid(user_id)
    except ValueError:
        return False

    return any(
        _viewer_can_see_campaign(link.campaign, resolved_user_id)
        for link in character.campaign_links
    )


def _character_eager_options() -> tuple[Any, ...]:
    return (
        joinedload(Character.race),
        joinedload(Character.base_class),
        selectinload(Character.campaign_links).joinedload(
            CampaignCharacter.campaign
        ),
    )


def get_campaign_characters(
    session: Session,
    campaign_id: UUID | str,
) -> list[Character]:
    """Return all :class:`Character` records assigned to *campaign_id*."""

    resolved_camp_id = _resolve_uuid(campaign_id)
    stmt = (
        select(Character)
        .options(*_character_eager_options())
        .join(
            CampaignCharacter,
            CampaignCharacter.character_id == Character.id,
        )
        .where(CampaignCharacter.campaign_id == resolved_camp_id)
        .order_by(Character.name.asc(), Character.created_at.asc())
    )
    return list(session.scalars(stmt).all())


def get_user_characters(
    session: Session,
    user_id: UUID | str,
    *,
    campaign_id: UUID | str | None = None,
) -> list[Character]:
    """Return all :class:`Character` records belonging to *user_id* (or in *campaign_id*)."""

    resolved_user_id = _resolve_uuid(user_id)
    if campaign_id is not None:
        return get_campaign_characters(session, campaign_id)

    stmt = (
        select(Character)
        .options(*_character_eager_options())
        .where(Character.user_id == resolved_user_id)
        .order_by(Character.name.asc(), Character.created_at.asc())
    )
    return list(session.scalars(stmt).all())


def _has_builder_payload(extra_data: dict[str, Any]) -> bool:
    return any(k in extra_data for k in _BUILDER_DATA_KEYS)


def class_to_rule_dict(base_class: BaseClass) -> dict[str, Any]:
    """Serialize a :class:`BaseClass` with its ORM ``id`` and ``source_id`` for sheet calculations."""

    return {
        "id": base_class.id,
        "source_id": str(base_class.source_id),
        **class_to_dict(base_class),
    }


def _resolve_class_dicts_from_data(
    session: Session | None,
    extra_data: dict[str, Any],
    primary_class_dict: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    resolved: list[dict[str, Any]] = []
    seen_ids: set[int] = set()
    seen_names: set[tuple[str | None, str]] = set()

    def _add(cd: dict[str, Any] | None) -> None:
        if not cd:
            return
        cid = cd.get("id")
        if isinstance(cid, int) and not isinstance(cid, bool):
            if cid in seen_ids:
                return
            seen_ids.add(cid)
            resolved.append(cd)
            return
        cname = str(cd.get("name") or "").strip().casefold()
        source_id = str(cd["source_id"]) if cd.get("source_id") is not None else None
        name_key = (source_id, cname)
        if cname and name_key in seen_names:
            return
        if cname:
            seen_names.add(name_key)
        resolved.append(cd)

    _add(primary_class_dict)
    raw_classes = extra_data.get("classes")
    if session is not None and isinstance(raw_classes, list):
        for entry in raw_classes:
            if not isinstance(entry, dict):
                continue
            cls_obj = None
            raw_cid = entry.get("class_id")
            if raw_cid is not None and not isinstance(raw_cid, bool):
                try:
                    cid = int(raw_cid)
                except (TypeError, ValueError):
                    cid = None
                if cid is not None:
                    if cid in seen_ids:
                        continue
                    cls_obj = get_class_by_id(session, cid)
            if cls_obj is None and entry.get("class_name"):
                cname = str(entry["class_name"]).strip()
                if cname:
                    cls_obj = get_class_by_name(session, cname)
            if cls_obj is not None:
                _add(class_to_rule_dict(cls_obj))

    return resolved


def _sync_multiclass_fields(
    session: Session,
    extra_data: dict[str, Any],
    *,
    level: int,
    class_id: int | None,
) -> tuple[int, int | None]:
    raw_classes = extra_data.get("classes")
    if not isinstance(raw_classes, list) or len(raw_classes) == 0:
        return level, class_id

    valid_levels = [
        max(1, int(entry.get("level", 1) or 1))
        for entry in raw_classes
        if isinstance(entry, dict)
    ]
    if valid_levels:
        level = min(20, max(1, sum(valid_levels)))

    first_entry = next((e for e in raw_classes if isinstance(e, dict)), None)
    if first_entry is not None:
        first_cid = first_entry.get("class_id")
        if first_cid is not None:
            class_id = _validate_class_id(session, first_cid)
        elif first_entry.get("class_name"):
            matched = get_class_by_name(session, str(first_entry["class_name"]))
            if matched is not None:
                class_id = matched.id

    return level, class_id


def _merge_supplemental_talent_trees(
    session: Session,
    class_dicts: Sequence[dict[str, Any]],
    *,
    source_ids: Sequence[UUID] | None = None,
) -> None:
    """Append matching :class:`SupplementalTalentTree` entries onto each class dict's ``talent_trees``."""

    if not class_dicts:
        return

    class_names_lower = {
        str(cd.get("name") or "").strip().casefold()
        for cd in class_dicts
        if str(cd.get("name") or "").strip()
    }
    if not class_names_lower:
        return

    stmt = (
        select(SupplementalTalentTree)
        .options(
            selectinload(SupplementalTalentTree.talents),
            joinedload(SupplementalTalentTree.source),
        )
        .where(func.lower(SupplementalTalentTree.target_class_name).in_(class_names_lower))
        .order_by(
            SupplementalTalentTree.sort_order.asc(),
            SupplementalTalentTree.id.asc(),
        )
    )
    if source_ids is not None:
        if len(source_ids) == 0:
            return
        stmt = stmt.where(SupplementalTalentTree.source_id.in_(source_ids))

    supp_trees = list(session.scalars(stmt).all())
    if not supp_trees:
        return

    by_class: dict[str, list[dict[str, Any]]] = {}
    for tree in supp_trees:
        key = tree.target_class_name.strip().casefold()
        by_class.setdefault(key, []).append(
            {
                "name": tree.name,
                "description": tree.description or "",
                "talents": [
                    {
                        "name": t.name,
                        "description": t.description or "",
                        "prerequisites": list(t.prerequisites or []),
                    }
                    for t in tree.talents
                ],
                "source_id": str(tree.source_id),
                "source_name": tree.source.name if tree.source is not None else None,
                "is_supplemental": True,
            }
        )

    for cd in class_dicts:
        key = str(cd.get("name") or "").strip().casefold()
        extras = by_class.get(key)
        if not extras:
            continue
        existing = list(cd.get("talent_trees") or [])
        seen_tree_names = {
            str(t.get("name") or "").strip().casefold() for t in existing if isinstance(t, dict)
        }
        for extra in extras:
            extra_key = str(extra.get("name") or "").strip().casefold()
            if extra_key and extra_key not in seen_tree_names:
                existing.append(extra)
                seen_tree_names.add(extra_key)
        cd["talent_trees"] = existing


def _resolve_advanced_available_talent_trees(
    session: Session,
    class_dicts: Sequence[dict[str, Any]],
    *,
    source_ids: Sequence[UUID] | None = None,
) -> None:
    """Resolve ``available_talent_trees`` references on Advanced Classes from Base & Supplemental trees."""

    needed_names: set[str] = set()
    for cd in class_dicts:
        for ref in cd.get("available_talent_trees") or []:
            cleaned = str(ref).strip().casefold()
            if cleaned:
                needed_names.add(cleaned)
    if not needed_names:
        return

    tree_by_lower: dict[str, dict[str, Any]] = {}
    origin_by_lower: dict[str, str | None] = {}
    for cd in class_dicts:
        origin_name = str(cd.get("name") or "").strip() or None
        for tree in cd.get("talent_trees") or []:
            if not isinstance(tree, dict):
                continue
            key = str(tree.get("name") or "").strip().casefold()
            if key and key not in tree_by_lower:
                tree_by_lower[key] = tree
                origin_by_lower[key] = origin_name

    missing_names = needed_names - set(tree_by_lower.keys())
    if missing_names:
        base_tree_stmt = (
            select(ClassTalentTree)
            .join(BaseClass, ClassTalentTree.class_id == BaseClass.id)
            .options(
                selectinload(ClassTalentTree.talents),
                joinedload(ClassTalentTree.base_class).joinedload(BaseClass.source),
            )
            .where(func.lower(ClassTalentTree.name).in_(missing_names))
        )
        if source_ids is not None:
            if len(source_ids) > 0:
                base_tree_stmt = base_tree_stmt.where(
                    BaseClass.source_id.in_(source_ids)
                )
            else:
                base_tree_stmt = None
        if base_tree_stmt is not None:
            for tr in session.scalars(base_tree_stmt).all():
                key = tr.name.strip().casefold()
                if key not in tree_by_lower:
                    tree_by_lower[key] = {
                        "name": tr.name,
                        "description": tr.description or "",
                        "talents": [
                            {
                                "name": t.name,
                                "description": t.description or "",
                                "prerequisites": list(t.prerequisites or []),
                            }
                            for t in tr.talents
                        ],
                        "source_id": (
                            str(tr.base_class.source_id)
                            if tr.base_class is not None
                            else None
                        ),
                        "source_name": (
                            tr.base_class.source.name
                            if tr.base_class is not None
                            and tr.base_class.source is not None
                            else None
                        ),
                    }
                    origin_by_lower[key] = (
                        tr.base_class.name if tr.base_class is not None else None
                    )

    still_missing = needed_names - set(tree_by_lower.keys())
    if still_missing:
        supp_stmt = (
            select(SupplementalTalentTree)
            .options(
                selectinload(SupplementalTalentTree.talents),
                joinedload(SupplementalTalentTree.source),
            )
            .where(func.lower(SupplementalTalentTree.name).in_(still_missing))
        )
        if source_ids is not None:
            if len(source_ids) > 0:
                supp_stmt = supp_stmt.where(
                    SupplementalTalentTree.source_id.in_(source_ids)
                )
            else:
                supp_stmt = None
        if supp_stmt is not None:
            for tr in session.scalars(supp_stmt).all():
                key = tr.name.strip().casefold()
                if key not in tree_by_lower:
                    tree_by_lower[key] = {
                        "name": tr.name,
                        "description": tr.description or "",
                        "talents": [
                            {
                                "name": t.name,
                                "description": t.description or "",
                                "prerequisites": list(t.prerequisites or []),
                            }
                            for t in tr.talents
                        ],
                        "source_id": str(tr.source_id),
                        "source_name": (
                            tr.source.name if tr.source is not None else None
                        ),
                        "is_supplemental": True,
                    }
                    origin_by_lower[key] = tr.target_class_name or None

    for cd in class_dicts:
        refs = cd.get("available_talent_trees") or []
        if not refs:
            continue
        existing = list(cd.get("talent_trees") or [])
        seen_names = {
            str(t.get("name") or "").strip().casefold()
            for t in existing
            if isinstance(t, dict)
        }
        for ref in refs:
            ref_key = str(ref).strip().casefold()
            matched = tree_by_lower.get(ref_key)
            if matched is not None and ref_key not in seen_names:
                existing.append(
                    {
                        **copy.deepcopy(matched),
                        "is_inherited": True,
                        "origin_class_name": origin_by_lower.get(ref_key),
                    }
                )
                seen_names.add(ref_key)
        cd["talent_trees"] = existing


def _extract_enabled_source_uuids(extra_data: dict[str, Any]) -> tuple[UUID, ...] | None:
    raw = extra_data.get("enabled_source_ids")
    if raw is None or not isinstance(raw, list):
        return None
    resolved: list[UUID] = []
    for item in raw:
        try:
            resolved.append(_resolve_uuid(item))
        except ValueError:
            continue
    return tuple(resolved)


def _compute_sheet_for_character(
    session: Session,
    *,
    level: int,
    race_id: int | None,
    class_id: int | None,
    extra_data: dict[str, Any],
) -> dict[str, Any]:
    race_obj = get_race_by_id(session, race_id) if race_id is not None else None
    class_obj = (
        get_class_by_id(session, class_id) if class_id is not None else None
    )
    race_dict = race_to_dict(race_obj) if race_obj is not None else None
    class_dict = class_to_rule_dict(class_obj) if class_obj is not None else None
    class_dicts = _resolve_class_dicts_from_data(session, extra_data, class_dict)
    enabled_sources = _extract_enabled_source_uuids(extra_data)
    _merge_supplemental_talent_trees(
        session,
        class_dicts,
        source_ids=enabled_sources,
    )
    _resolve_advanced_available_talent_trees(
        session,
        class_dicts,
        source_ids=enabled_sources,
    )
    if class_dict is not None and class_dict not in class_dicts:
        _merge_supplemental_talent_trees(
            session,
            [class_dict],
            source_ids=enabled_sources,
        )
        _resolve_advanced_available_talent_trees(
            session,
            [class_dict],
            source_ids=enabled_sources,
        )
    deferred_opts = get_character_builder_options(session, sections=["deferred"])

    return calculate_character_sheet(
        {"level": level, **extra_data},
        race_dict=race_dict,
        class_dict=class_dict,
        class_dicts=class_dicts,
        technicks_catalog=deferred_opts.get("technicks") or [],
    )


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

    raw_extra = data.get("data")
    extra_data = dict(raw_extra) if isinstance(raw_extra, dict) else {}

    race_id = _validate_race_id(session, data.get("race_id"))
    if race_id is None and extra_data.get("race_name"):
        matched_race = get_race_by_name(session, str(extra_data["race_name"]))
        if matched_race is not None:
            race_id = matched_race.id

    class_id = _validate_class_id(session, data.get("class_id"))
    if class_id is None and extra_data.get("class_name"):
        matched_class = get_class_by_name(
            session, str(extra_data["class_name"])
        )
        if matched_class is not None:
            class_id = matched_class.id

    level, class_id = _sync_multiclass_fields(
        session, extra_data, level=level, class_id=class_id
    )

    max_hp = data.get("max_hp")
    max_mp = data.get("max_mp")
    init_bonus = data.get("init_bonus")

    if _has_builder_payload(extra_data) or (
        (race_id is not None or class_id is not None)
        and (max_hp is None or max_mp is None or init_bonus is None)
    ):
        computed = _compute_sheet_for_character(
            session,
            level=level,
            race_id=race_id,
            class_id=class_id,
            extra_data=extra_data,
        )
        if max_hp is None:
            max_hp = computed["stats"]["max_hp"]
        if max_mp is None:
            max_mp = computed["stats"]["max_mp"]
        if init_bonus is None or not str(init_bonus).strip():
            init_bonus = computed["stats"]["init_die"]
        if _has_builder_payload(extra_data) and (
            "attributes" not in extra_data or "base_attributes" in extra_data
        ):
            extra_data["attributes"] = dict(computed["attributes"])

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
        data=extra_data,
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

    existing_extra = dict(target.data or {})
    existing_classes = existing_extra.get("classes")
    has_existing_classes = (
        isinstance(existing_classes, list) and len(existing_classes) > 0
    )
    scalar_level_requested = "level" in data and data["level"] is not None
    scalar_class_requested = "class_id" in data

    if (
        (scalar_level_requested or scalar_class_requested)
        and has_existing_classes
        and "data" not in data
    ):
        raise ValueError(
            "Cannot update 'level' or 'class_id' on a character with 'data.classes' "
            "without providing a matching 'data.classes' replacement."
        )

    if "name" in data:
        new_name = str(data["name"]).strip()
        if not new_name:
            raise ValueError("Character 'name' must not be empty.")
        target.name = new_name

    if scalar_level_requested:
        target.level = max(1, int(data["level"]))

    if "race_id" in data:
        target.race_id = _validate_race_id(session, data["race_id"])

    if scalar_class_requested:
        target.class_id = _validate_class_id(session, data["class_id"])

    if "data" in data:
        raw_extra = data["data"]
        target.data = dict(raw_extra) if isinstance(raw_extra, dict) else {}

    extra_data = dict(target.data or {})
    if "data" in data and isinstance(extra_data.get("classes"), list) and extra_data["classes"]:
        synced_level, synced_cid = _sync_multiclass_fields(
            session,
            extra_data,
            level=target.level,
            class_id=target.class_id,
        )
        target.level = synced_level
        target.class_id = synced_cid

    is_builder_update = _has_builder_payload(extra_data) and any(
        k in data for k in ("data", "level", "race_id", "class_id")
    )

    if is_builder_update:
        computed = _compute_sheet_for_character(
            session,
            level=target.level,
            race_id=target.race_id,
            class_id=target.class_id,
            extra_data=extra_data,
        )
        if data.get("max_hp") is None:
            target.max_hp = computed["stats"]["max_hp"]
        if data.get("max_mp") is None:
            target.max_mp = computed["stats"]["max_mp"]
        if data.get("init_bonus") is None:
            target.init_bonus = computed["stats"]["init_die"]
        if "attributes" not in extra_data or "base_attributes" in extra_data:
            extra_data["attributes"] = dict(computed["attributes"])
            target.data = extra_data

    if "max_hp" in data and (not is_builder_update or data["max_hp"] is not None):
        target.max_hp = (
            int(data["max_hp"]) if data["max_hp"] is not None else None
        )

    if "max_mp" in data and (not is_builder_update or data["max_mp"] is not None):
        target.max_mp = (
            int(data["max_mp"]) if data["max_mp"] is not None else None
        )

    if "init_bonus" in data and (
        not is_builder_update or data["init_bonus"] is not None
    ):
        raw_init = data["init_bonus"]
        target.init_bonus = (
            str(raw_init).strip()
            if raw_init is not None and str(raw_init).strip()
            else None
        )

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


def _viewer_can_see_campaign(
    camp: Any,
    resolved_viewer_id: UUID | None,
) -> bool:
    if camp is None:
        return False
    if camp.public:
        return True
    if resolved_viewer_id is None:
        return False
    if camp.creator_id == resolved_viewer_id:
        return True
    return any(
        cc.user_id == resolved_viewer_id for cc in camp.campaign_characters
    )


def character_to_dict(
    character: Character,
    *,
    viewer_user_id: UUID | str | None = None,
) -> dict[str, Any]:
    """Serialize a :class:`Character` model into a dictionary."""

    race_dict = (
        race_to_dict(character.race) if character.race is not None else None
    )
    class_dict = (
        class_to_rule_dict(character.base_class)
        if character.base_class is not None
        else None
    )
    def _safe_int(value: Any, fallback: int) -> int:
        if value is None or isinstance(value, bool):
            return fallback
        try:
            return int(value)
        except (TypeError, ValueError):
            return fallback

    raw_data = dict(character.data) if character.data else {}
    char_session = object_session(character)
    class_dicts = _resolve_class_dicts_from_data(
        char_session, raw_data, class_dict
    )
    if char_session is not None:
        enabled_sources = _extract_enabled_source_uuids(raw_data)
        _merge_supplemental_talent_trees(
            char_session,
            class_dicts,
            source_ids=enabled_sources,
        )
        _resolve_advanced_available_talent_trees(
            char_session,
            class_dicts,
            source_ids=enabled_sources,
        )
        if class_dict is not None and class_dict not in class_dicts:
            _merge_supplemental_talent_trees(
                char_session,
                [class_dict],
                source_ids=enabled_sources,
            )
            _resolve_advanced_available_talent_trees(
                char_session,
                [class_dict],
                source_ids=enabled_sources,
            )
    try:
        computed = calculate_character_sheet(
            {"level": character.level, **raw_data},
            race_dict=race_dict,
            class_dict=class_dict,
            class_dicts=class_dicts,
        )
    except (TypeError, ValueError):
        computed = calculate_character_sheet(
            {"level": character.level},
            race_dict=race_dict,
            class_dict=class_dict,
            class_dicts=class_dicts,
        )

    has_builder_payload = _has_builder_payload(raw_data)
    if not has_builder_payload:
        play_map = (
            raw_data.get("play_state")
            if isinstance(raw_data.get("play_state"), dict)
            else {}
        )
        equipage_hp_bonus = sum(
            int(e.get("value") or 0)
            for e in computed.get("effects") or []
            if e.get("active")
            and e.get("source_type") == "equipage"
            and e.get("target") == "hp"
        )
        equipage_mp_bonus = sum(
            int(e.get("value") or 0)
            for e in computed.get("effects") or []
            if e.get("active")
            and e.get("source_type") == "equipage"
            and e.get("target") == "mp"
        )
        if character.max_hp is not None:
            adj_max_hp = max(1, character.max_hp + equipage_hp_bonus)
            computed["stats"]["max_hp"] = adj_max_hp
            computed["stats"]["second_wind_heal"] = max(1, adj_max_hp // 4)
            raw_hp_curr = play_map.get("hp_current", raw_data.get("hp_current"))
            hp_curr = min(adj_max_hp, max(0, _safe_int(raw_hp_curr, adj_max_hp)))
            computed["stats"]["hp_current"] = hp_curr
            computed["play_state"]["hp_current"] = hp_curr
        if character.max_mp is not None:
            adj_max_mp = max(0, character.max_mp + equipage_mp_bonus)
            computed["stats"]["max_mp"] = adj_max_mp
            raw_mp_curr = play_map.get("mp_current", raw_data.get("mp_current"))
            mp_curr = min(adj_max_mp, max(0, _safe_int(raw_mp_curr, adj_max_mp)))
            computed["stats"]["mp_current"] = mp_curr
            computed["play_state"]["mp_current"] = mp_curr
        if character.init_bonus:
            computed["stats"]["init_die"] = character.init_bonus

    resolved_viewer_id: UUID | None = None
    if viewer_user_id is not None:
        try:
            resolved_viewer_id = _resolve_uuid(viewer_user_id)
        except ValueError:
            resolved_viewer_id = None

    is_owner = (
        resolved_viewer_id is not None
        and character.user_id == resolved_viewer_id
    )
    campaigns = [
        {
            "campaign_id": str(link.campaign_id),
            "name": link.campaign.name if link.campaign is not None else None,
            "active": bool(link.active),
        }
        for link in character.campaign_links
        if is_owner
        or _viewer_can_see_campaign(link.campaign, resolved_viewer_id)
    ]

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
        "max_hp": (
            character.max_hp
            if character.max_hp is not None
            else computed["stats"]["max_hp"]
        ),
        "max_mp": (
            character.max_mp
            if character.max_mp is not None
            else computed["stats"]["max_mp"]
        ),
        "init_bonus": (
            computed["stats"]["init_die"]
            if has_builder_payload
            else (
                character.init_bonus
                if character.init_bonus is not None
                else computed["stats"]["init_die"]
            )
        ),
        "data": raw_data,
        "computed": computed,
        "campaigns": campaigns,
        "created_at": (
            character.created_at.isoformat() if character.created_at else None
        ),
        "updated_at": (
            character.updated_at.isoformat() if character.updated_at else None
        ),
    }


def get_character_builder_options(
    session: Session,
    *,
    source_ids: Sequence[UUID] | None = None,
    sections: Sequence[str] | None = None,
    use_cache: bool = True,
) -> dict[str, Any]:
    """Return requested catalog sections of races, classes, skills, technicks, spells, performances, and equipage."""

    requested_sections = resolve_character_builder_sections(sections)
    requested_set = set(requested_sections)

    def _empty_payload() -> dict[str, Any]:
        return {
            sec: (
                build_canonical_skills_catalog([]) if sec == "skills" else []
            )
            for sec in requested_sections
        }

    effective_source_ids: tuple[UUID, ...] | None = None
    if source_ids is not None:
        if len(source_ids) == 0:
            return _empty_payload()
        requested_uuid_set = {_resolve_uuid(sid) for sid in source_ids}
        existing_book_ids = set(session.scalars(select(Book.uuid)).all())
        effective_source_ids = tuple(
            sorted(existing_book_ids.intersection(requested_uuid_set))
        )
        if not effective_source_ids:
            return _empty_payload()

    bind = session.get_bind()
    cache_key: tuple[int, tuple[UUID, ...] | None, tuple[str, ...]] | None = None
    if use_cache and bind is not None:
        cache_key = (id(bind), effective_source_ids, requested_sections)
        now = time.monotonic()
        with _OPTIONS_CACHE_LOCK:
            _prune_expired_options_cache_locked(now)
            cached = _OPTIONS_CACHE.get(cache_key)
            if cached is not None:
                _OPTIONS_CACHE.move_to_end(cache_key)
                return copy.deepcopy(cached[1])

    def _scope(stmt: Any, model: Any) -> Any:
        if effective_source_ids is not None:
            return stmt.where(model.source_id.in_(effective_source_ids))
        return stmt

    payload: dict[str, Any] = {}

    if "races" in requested_set:
        race_rows = list(
            session.scalars(
                _scope(
                    select(Race).options(
                        selectinload(Race.traits),
                        selectinload(Race.technicks),
                    ),
                    Race,
                ).order_by(Race.id.asc())
            ).all()
        )
        races_payload: list[dict[str, Any]] = []
        for r in race_rows:
            r_dict = race_to_dict(r)
            races_payload.append(
                {
                    "id": r.id,
                    "source_id": str(r.source_id),
                    **r_dict,
                    "rules": parse_race_rules(r_dict),
                }
            )
        payload["races"] = races_payload

    if "classes" in requested_set:
        class_rows = list(
            session.scalars(
                _scope(
                    select(BaseClass).options(
                        selectinload(BaseClass.level_perks),
                        selectinload(BaseClass.class_skills).joinedload(
                            ClassSkill.skill
                        ),
                        selectinload(BaseClass.class_technicks).joinedload(
                            ClassTechnick.technick
                        ),
                        selectinload(BaseClass.talent_trees).selectinload(
                            ClassTalentTree.talents
                        ),
                    ),
                    BaseClass,
                ).order_by(BaseClass.id.asc())
            ).all()
        )
        # Keep base classes ahead of advanced classes for predictable default selection
        class_rows.sort(
            key=lambda c: (
                1 if (c.class_tier or "base") == "advanced" else 0,
                c.id,
            )
        )
        raw_class_dicts: list[tuple[BaseClass, dict[str, Any]]] = [
            (
                c,
                {
                    **class_to_dict(c),
                    "class_tier": c.class_tier or "base",
                },
            )
            for c in class_rows
        ]
        _merge_supplemental_talent_trees(
            session,
            [cd for _, cd in raw_class_dicts],
            source_ids=effective_source_ids,
        )
        _resolve_advanced_available_talent_trees(
            session,
            [cd for _, cd in raw_class_dicts],
            source_ids=effective_source_ids,
        )
        classes_payload: list[dict[str, Any]] = []
        for c, c_dict in raw_class_dicts:
            classes_payload.append(
                {
                    "id": c.id,
                    "source_id": str(c.source_id),
                    **c_dict,
                    "rules": parse_class_rules(c_dict),
                }
            )
        payload["classes"] = classes_payload

    if "skills" in requested_set:
        skill_rows = list(
            session.scalars(
                _scope(
                    select(Skill).options(
                        selectinload(Skill.actions),
                        selectinload(Skill.class_skills).joinedload(
                            ClassSkill.base_class
                        ),
                    ),
                    Skill,
                ).order_by(Skill.name.asc())
            ).all()
        )
        db_skills_dicts = [
            {
                "id": sk.id,
                "source_id": str(sk.source_id),
                "name": sk.name,
                "attribute": sk.attribute,
                "trained_only": bool(sk.trained_only),
                "armour_check_penalty": bool(sk.armour_check_penalty),
                "classes": [
                    link.base_class.name
                    for link in sk.class_skills
                    if link.base_class is not None
                ],
                "description": sk.description,
                "actions": [
                    {
                        "name": a.name,
                        "trained_only": bool(a.trained_only),
                        "description": a.description or "",
                    }
                    for a in sk.actions
                ],
                "additional": sk.additional or "",
                "time": sk.time or "",
                "retry": sk.retry or "",
            }
            for sk in skill_rows
            if sk.attribute and str(sk.attribute).strip()
        ]
        payload["skills"] = build_canonical_skills_catalog(db_skills_dicts)

    if "technicks" in requested_set:
        technick_rows = list(
            session.scalars(
                _scope(select(Technick), Technick).order_by(Technick.name.asc())
            ).all()
        )
        payload["technicks"] = [
            {
                "id": t.id,
                "source_id": str(t.source_id),
                **technick_to_dict(t),
            }
            for t in technick_rows
            if not t.name.endswith("*")
            and t.description
            and str(t.description).strip()
        ]

    if "magick" in requested_set:
        magick_rows = list(
            session.scalars(
                _scope(
                    select(Magick).options(
                        joinedload(Magick.school),
                        selectinload(Magick.dc_effects),
                    ),
                    Magick,
                ).order_by(Magick.name.asc())
            ).all()
        )
        payload["magick"] = [
            {
                "id": m.id,
                "source_id": str(m.source_id),
                **magick_to_dict(m),
            }
            for m in magick_rows
            if m.school_id is not None
            or (m.description and str(m.description).strip())
            or (m.time and str(m.time).strip())
            or (m.target and str(m.target).strip())
            or (m.check and str(m.check).strip())
            or (m.special and str(m.special).strip())
            or bool(m.dc_effects)
        ]

    if "performances" in requested_set:
        performance_rows = list(
            session.scalars(
                _scope(
                    select(Performance).options(
                        selectinload(Performance.dc_effects)
                    ),
                    Performance,
                ).order_by(Performance.name.asc())
            ).all()
        )
        payload["performances"] = [
            {
                "id": p.id,
                "source_id": str(p.source_id),
                **performance_to_dict(p),
            }
            for p in performance_rows
            if (p.description and str(p.description).strip())
            or (p.check and str(p.check).strip())
            or (p.special and str(p.special).strip())
            or bool(p.dc_effects)
        ]

    if "equipage" in requested_set:
        equipage_rows = list(
            session.scalars(
                _scope(
                    select(Equipage).options(
                        selectinload(Equipage.magick_links).joinedload(
                            MagickEquipage.magick
                        )
                    ),
                    Equipage,
                ).order_by(Equipage.category.asc(), Equipage.name.asc())
            ).all()
        )
        equipage_payload: list[dict[str, Any]] = []
        for e in equipage_rows:
            e_dict = equipage_to_dict(e)
            equipage_payload.append(
                {
                    "id": e.id,
                    "source_id": str(e.source_id),
                    "cost_value": parse_cost_value(e.cost),
                    **e_dict,
                }
            )
        payload["equipage"] = equipage_payload

    if "aeons" in requested_set:
        aeon_rows = list(
            session.scalars(
                _scope(
                    select(Aeon).options(selectinload(Aeon.abilities)),
                    Aeon,
                ).order_by(Aeon.category.asc(), Aeon.name.asc())
            ).all()
        )
        payload["aeons"] = [
            {
                "id": a.id,
                "source_id": str(a.source_id),
                **aeon_to_dict(a),
            }
            for a in aeon_rows
        ]

    if cache_key is not None:
        now = time.monotonic()
        with _OPTIONS_CACHE_LOCK:
            _prune_expired_options_cache_locked(now)
            _OPTIONS_CACHE[cache_key] = (now, copy.deepcopy(payload))
            _OPTIONS_CACHE.move_to_end(cache_key)
            while len(_OPTIONS_CACHE) > _OPTIONS_CACHE_MAX_ENTRIES:
                _OPTIONS_CACHE.popitem(last=False)

    return payload


__all__ = [
    "CHARACTER_BUILDER_CORE_SECTIONS",
    "CHARACTER_BUILDER_DEFERRED_SECTIONS",
    "CHARACTER_BUILDER_OPTION_SECTIONS",
    "character_to_dict",
    "class_to_rule_dict",
    "clear_character_builder_options_cache",
    "create_character",
    "delete_character",
    "get_campaign_characters",
    "get_character_builder_options",
    "get_character_by_id",
    "get_user_characters",
    "resolve_character_builder_sections",
    "update_character",
    "user_can_edit_character",
    "user_can_view_character",
]
