"""Create and read queries for BaseClass entities."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from lastarctoolkit.database.models.book_models import (
    BaseClass,
    Book,
    ClassLevelPerk,
    ClassSkill,
    ClassTalent,
    ClassTalentTree,
    ClassTechnick,
    Skill,
    Technick,
)
from lastarctoolkit.database.query.book import get_or_create_book
from lastarctoolkit.database.query.skill import create_skill, get_skill_by_name
from lastarctoolkit.database.query.technick import (
    create_technick,
    get_technick_by_name,
)
from lastarctoolkit.shared.database_query import apply_query_options


def _resolve_skill(
    session: Session,
    book: Book,
    name: str,
    cache: dict[str, Skill] | None = None,
) -> Skill:
    key = name.casefold()
    if cache is not None and key in cache:
        return cache[key]
    skill = get_skill_by_name(
        session, name, source_id=book.uuid
    ) or create_skill(session, book, {"name": name})
    if cache is not None:
        cache[key] = skill
    return skill


def _resolve_technick(
    session: Session,
    book: Book,
    name: str,
    cache: dict[str, Technick] | None = None,
) -> Technick:
    key = name.casefold()
    if cache is not None and key in cache:
        return cache[key]
    technick = get_technick_by_name(
        session, name, source_id=book.uuid
    ) or create_technick(session, book, {"name": name})
    if cache is not None:
        cache[key] = technick
    return technick


def create_class(
    session: Session,
    source: Book | UUID | str,
    data: dict[str, Any],
    *,
    _caches: dict[str, dict[str, Any]] | None = None,
) -> BaseClass:
    """Create or update a :class:`BaseClass` record from a parsed class dict."""

    book = get_or_create_book(session, source)
    name = str(data.get("name", "")).strip()
    if not name:
        raise ValueError("Class data must include a non-empty 'name'.")

    base_class = session.scalar(
        select(BaseClass).where(
            BaseClass.source_id == book.uuid,
            func.lower(BaseClass.name) == name.casefold(),
        )
    )
    if base_class is None:
        base_class = BaseClass(source=book, name=name)
        session.add(base_class)
    else:
        base_class.name = name

    raw_tier = str(data.get("class_tier") or "base").strip().lower()
    base_class.class_tier = raw_tier if raw_tier in {"base", "advanced"} else "base"
    base_class.description = str(data.get("description") or "").strip()
    base_class.hit_points = str(data.get("hit_points") or "").strip()
    base_class.mana_points = str(data.get("mana_points") or "").strip()
    base_class.defence_bonuses = str(data.get("defence_bonuses") or "").strip()
    base_class.initiative = str(data.get("initiative") or "").strip()
    base_class.starting_gold = str(data.get("starting_gold") or "").strip()

    raw_requirements = data.get("requirements")
    base_class.requirements = (
        dict(raw_requirements) if isinstance(raw_requirements, dict) else None
    )
    raw_class_features = data.get("class_features") or []
    base_class.class_features = [
        {
            "name": str(feat.get("name") or "").strip(),
            "description": str(feat.get("description") or "").strip(),
        }
        for feat in raw_class_features
        if isinstance(feat, dict) and str(feat.get("name") or "").strip()
    ]
    raw_avail_trees = data.get("available_talent_trees") or []
    base_class.available_talent_trees = [
        str(tree_name).strip()
        for tree_name in raw_avail_trees
        if str(tree_name).strip()
    ]
    raw_extras = data.get("extra_sections") or []
    base_class.extra_sections = [
        {
            "title": str(sec.get("title") or "").strip(),
            "content": str(sec.get("content") or "").strip(),
        }
        for sec in raw_extras
        if isinstance(sec, dict) and str(sec.get("title") or "").strip()
    ]

    base_class.level_perks.clear()
    base_class.class_skills.clear()
    base_class.talent_trees.clear()
    base_class.class_technicks.clear()
    session.flush()

    progression = data.get("progression") or data.get("level_perks") or []
    seen_levels: set[int] = set()
    for entry in progression:
        if not isinstance(entry, dict) or "level" not in entry:
            continue
        level = int(entry["level"])
        if level in seen_levels:
            continue
        seen_levels.add(level)
        features = [
            str(feature).strip()
            for feature in (entry.get("features") or [])
            if str(feature).strip()
        ]
        base_class.level_perks.append(
            ClassLevelPerk(level=level, features=features)
        )

    skill_cache = _caches.get("skills") if _caches else None
    raw_class_skills = data.get("class_skills") or {}
    trained_rule = ""
    skill_list: list[Any] = []
    if isinstance(raw_class_skills, dict):
        trained_rule = str(raw_class_skills.get("trained") or "").strip()
        skill_list = list(raw_class_skills.get("skills") or [])
    elif isinstance(raw_class_skills, list):
        skill_list = list(raw_class_skills)

    seen_skills: set[str] = set()
    for s_entry in skill_list:
        if isinstance(s_entry, dict):
            s_name = str(s_entry.get("name", "")).strip()
            s_trained = str(s_entry.get("trained", trained_rule)).strip()
        else:
            s_name = str(s_entry).strip()
            s_trained = trained_rule
        if not s_name or s_name.casefold() in seen_skills:
            continue
        seen_skills.add(s_name.casefold())
        skill = _resolve_skill(session, book, s_name, cache=skill_cache)
        base_class.class_skills.append(
            ClassSkill(skill=skill, trained=s_trained)
        )

    seen_trees: set[str] = set()
    for tree_order, tree_entry in enumerate(data.get("talent_trees") or []):
        if not isinstance(tree_entry, dict):
            continue
        tree_name = str(tree_entry.get("name", "")).strip()
        if not tree_name or tree_name.casefold() in seen_trees:
            continue
        seen_trees.add(tree_name.casefold())

        talents: list[ClassTalent] = []
        seen_talents: set[str] = set()
        for talent_order, talent_entry in enumerate(
            tree_entry.get("talents") or []
        ):
            if not isinstance(talent_entry, dict):
                continue
            talent_name = str(talent_entry.get("name", "")).strip()
            if not talent_name or talent_name.casefold() in seen_talents:
                continue
            seen_talents.add(talent_name.casefold())
            prereqs = [
                str(p).strip()
                for p in (talent_entry.get("prerequisites") or [])
                if str(p).strip()
            ]
            talents.append(
                ClassTalent(
                    name=talent_name,
                    description=str(
                        talent_entry.get("description") or ""
                    ).strip(),
                    prerequisites=prereqs,
                    sort_order=int(
                        talent_entry.get("sort_order", talent_order)
                    ),
                )
            )

        base_class.talent_trees.append(
            ClassTalentTree(
                name=tree_name,
                description=str(tree_entry.get("description") or "").strip(),
                sort_order=int(tree_entry.get("sort_order", tree_order)),
                talents=talents,
            )
        )

    technick_cache = _caches.get("technicks") if _caches else None
    seen_grants: set[tuple[str, str]] = set()
    for grant_type, key in (
        ("starting", "starting_technicks"),
        ("bonus", "bonus_technicks"),
    ):
        for order, t_entry in enumerate(data.get(key) or []):
            t_name = (
                str(t_entry.get("name", "")).strip()
                if isinstance(t_entry, dict)
                else str(t_entry).strip()
            )
            grant_key = (t_name.casefold(), grant_type)
            if not t_name or grant_key in seen_grants:
                continue
            seen_grants.add(grant_key)
            technick = _resolve_technick(
                session, book, t_name, cache=technick_cache
            )
            base_class.class_technicks.append(
                ClassTechnick(
                    technick=technick,
                    grant_type=grant_type,
                    sort_order=order,
                )
            )

    session.flush()
    return base_class


def create_classes(
    session: Session,
    source: Book | UUID | str,
    classes_data: Iterable[dict[str, Any]],
) -> list[BaseClass]:
    """Persist an iterable of parsed base-class dicts for *source*."""

    book = get_or_create_book(session, source)
    caches: dict[str, dict[str, Any]] = {"skills": {}, "technicks": {}}
    created: list[BaseClass] = []
    for item in classes_data:
        if not isinstance(item, dict) or not str(item.get("name", "")).strip():
            continue
        created.append(create_class(session, book, item, _caches=caches))
    return created


def get_class_by_id(session: Session, class_id: int) -> BaseClass | None:
    """Return the :class:`BaseClass` with primary key *class_id*, or ``None``."""

    return session.get(BaseClass, class_id)


def get_class_by_name(
    session: Session,
    name: str,
    source_id: UUID | None = None,
) -> BaseClass | None:
    """Return the :class:`BaseClass` matching *name* (optionally scoped to *source_id*)."""

    stmt = select(BaseClass).where(func.lower(BaseClass.name) == name.casefold())
    if source_id is not None:
        stmt = stmt.where(BaseClass.source_id == source_id)
    return session.scalar(stmt.order_by(BaseClass.id.asc()))


_CLASS_SORT_COLUMNS: dict[str, Any] = {
    "id": BaseClass.id,
    "name": BaseClass.name,
    "class_tier": BaseClass.class_tier,
    "hit_points": BaseClass.hit_points,
    "mana_points": BaseClass.mana_points,
    "initiative": BaseClass.initiative,
}


def get_classes(
    session: Session,
    source_id: UUID | Sequence[UUID] | None = None,
    *,
    query: str | None = None,
    name: str | None = None,
    class_tier: str | None = None,
    hit_points: str | None = None,
    mana_points: str | None = None,
    sort_by: str = "id",
    sort_order: str = "asc",
    limit: int | None = None,
    offset: int | None = None,
) -> list[BaseClass]:
    """Return :class:`BaseClass` records matching the supplied filters."""

    stmt = apply_query_options(
        select(BaseClass).options(
            selectinload(BaseClass.level_perks),
            selectinload(BaseClass.class_skills).joinedload(ClassSkill.skill),
            selectinload(BaseClass.class_technicks).joinedload(
                ClassTechnick.technick
            ),
            selectinload(BaseClass.talent_trees).selectinload(
                ClassTalentTree.talents
            ),
        ),
        BaseClass,
        source_id=source_id,
        query=query,
        search_columns=(
            BaseClass.name,
            BaseClass.description,
        ),
        ilike_filters=(
            (BaseClass.name, name),
            (BaseClass.hit_points, hit_points),
            (BaseClass.mana_points, mana_points),
        ),
        exact_filters=((BaseClass.class_tier, class_tier),),
        sort_columns=_CLASS_SORT_COLUMNS,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )
    return list(session.scalars(stmt).all())


def class_to_dict(base_class: BaseClass) -> dict[str, Any]:
    """Serialize a :class:`BaseClass` model into the parser dictionary schema."""

    trained = ""
    for link in base_class.class_skills:
        if link.trained:
            trained = link.trained
            break

    skills = [link.skill.name for link in base_class.class_skills if link.skill]
    starting_technicks = [
        link.technick.name
        for link in base_class.class_technicks
        if link.grant_type == "starting" and link.technick
    ]
    bonus_technicks = [
        link.technick.name
        for link in base_class.class_technicks
        if link.grant_type == "bonus" and link.technick
    ]

    payload: dict[str, Any] = {
        "name": base_class.name,
        "description": base_class.description or "",
        "progression": [
            {"level": perk.level, "features": list(perk.features or [])}
            for perk in base_class.level_perks
        ],
        "class_skills": {
            "trained": trained,
            "skills": skills,
        },
        "hit_points": base_class.hit_points or "",
        "mana_points": base_class.mana_points or "",
        "defence_bonuses": base_class.defence_bonuses or "",
        "initiative": base_class.initiative or "",
        "starting_technicks": starting_technicks,
        "talent_trees": [
            {
                "name": tree.name,
                "description": tree.description or "",
                "talents": [
                    {
                        "name": talent.name,
                        "description": talent.description or "",
                        "prerequisites": list(talent.prerequisites or []),
                    }
                    for talent in tree.talents
                ],
            }
            for tree in base_class.talent_trees
        ],
        "bonus_technicks": bonus_technicks,
        "starting_gold": base_class.starting_gold or "",
    }

    class_tier = getattr(base_class, "class_tier", None) or "base"
    if (
        class_tier != "base"
        or base_class.requirements
        or base_class.class_features
        or base_class.available_talent_trees
        or base_class.extra_sections
    ):
        payload["class_tier"] = class_tier
        payload["requirements"] = (
            dict(base_class.requirements)
            if isinstance(base_class.requirements, dict)
            else None
        )
        payload["class_features"] = list(base_class.class_features or [])
        payload["available_talent_trees"] = list(
            base_class.available_talent_trees or []
        )
        payload["extra_sections"] = list(base_class.extra_sections or [])

    return payload


__all__ = [
    "class_to_dict",
    "create_class",
    "create_classes",
    "get_class_by_id",
    "get_class_by_name",
    "get_classes",
]
