"""Create and read queries for BaseClass entities."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lastarctoolkit.database.models import (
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
from lastarctoolkit.database.query.monster import _get_or_create_book


def _resolve_skill(
    session: Session,
    book: Book,
    name: str,
    cache: dict[str, Skill] | None = None,
) -> Skill:
    key = name.casefold()
    if cache is not None and key in cache:
        return cache[key]

    skill = session.scalar(
        select(Skill).where(
            Skill.source_id == book.uuid,
            func.lower(Skill.name) == key,
        )
    )
    if skill is None:
        skill = Skill(source=book, name=name)
        session.add(skill)
        session.flush()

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

    technick = session.scalar(
        select(Technick).where(
            Technick.source_id == book.uuid,
            func.lower(Technick.name) == key,
        )
    )
    if technick is None:
        technick = Technick(source=book, name=name)
        session.add(technick)
        session.flush()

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

    book = _get_or_create_book(session, source)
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

    base_class.description = str(data.get("description") or "").strip()
    base_class.hit_points = str(data.get("hit_points") or "").strip()
    base_class.mana_points = str(data.get("mana_points") or "").strip()
    base_class.defence_bonuses = str(data.get("defence_bonuses") or "").strip()
    base_class.initiative = str(data.get("initiative") or "").strip()
    base_class.starting_gold = str(data.get("starting_gold") or "").strip()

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
                    description=str(talent_entry.get("description") or "").strip(),
                    prerequisites=prereqs,
                    sort_order=int(talent_entry.get("sort_order", talent_order)),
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

    book = _get_or_create_book(session, source)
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

    stmt = select(BaseClass).where(BaseClass.name == name)
    if source_id is not None:
        stmt = stmt.where(BaseClass.source_id == source_id)
    return session.scalar(stmt)


def get_classes(
    session: Session,
    source_id: UUID | None = None,
) -> list[BaseClass]:
    """Return all :class:`BaseClass` records (optionally filtered by *source_id*)."""

    stmt = select(BaseClass).order_by(BaseClass.id)
    if source_id is not None:
        stmt = stmt.where(BaseClass.source_id == source_id)
    return list(session.scalars(stmt).all())


__all__ = [
    "create_class",
    "create_classes",
    "get_class_by_id",
    "get_class_by_name",
    "get_classes",
]
