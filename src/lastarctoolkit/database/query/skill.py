"""Create and read queries for Skill entities."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lastarctoolkit.database.models import (
    BaseClass,
    Book,
    ClassSkill,
    Skill,
    SkillAction,
)
from lastarctoolkit.database.query.monster import _get_or_create_book


def _get_or_create_base_class(
    session: Session,
    book: Book,
    name: str,
    cache: dict[str, BaseClass] | None = None,
) -> BaseClass:
    key = name.casefold()
    if cache is not None and key in cache:
        return cache[key]

    base_class = session.scalar(
        select(BaseClass).where(
            BaseClass.source_id == book.uuid,
            func.lower(BaseClass.name) == key,
        )
    )
    if base_class is None:
        base_class = BaseClass(source=book, name=name)
        session.add(base_class)
        session.flush()

    if cache is not None:
        cache[key] = base_class
    return base_class


def create_skill(
    session: Session,
    source: Book | UUID | str,
    data: dict[str, Any],
    *,
    _caches: dict[str, dict[str, Any]] | None = None,
) -> Skill:
    """Create or update a :class:`Skill` record from a parsed skill dict."""

    book = _get_or_create_book(session, source)
    name = str(data.get("name", "")).strip()
    if not name:
        raise ValueError("Skill data must include a non-empty 'name'.")

    skill = session.scalar(
        select(Skill).where(
            Skill.source_id == book.uuid,
            func.lower(Skill.name) == name.casefold(),
        )
    )
    if skill is None:
        skill = Skill(source=book, name=name)
        session.add(skill)
    else:
        skill.name = name

    skill.attribute = str(data.get("attribute") or "").strip()
    skill.trained_only = bool(data.get("trained_only", False))
    skill.armour_check_penalty = bool(data.get("armour_check_penalty", False))
    skill.description = str(data.get("description") or "").strip()
    skill.additional = str(data.get("additional") or "").strip()
    skill.time = str(data.get("time") or "").strip()
    skill.retry = str(data.get("retry") or "").strip()

    skill.actions.clear()
    session.flush()

    for sort_order, entry in enumerate(data.get("actions") or []):
        if not isinstance(entry, dict):
            continue
        action_name = str(entry.get("name", "")).strip()
        if not action_name:
            continue
        skill.actions.append(
            SkillAction(
                name=action_name,
                trained_only=bool(entry.get("trained_only", False)),
                description=str(entry.get("description", "")).strip(),
                sort_order=int(entry.get("sort_order", sort_order)),
            )
        )

    class_cache = _caches.get("classes") if _caches else None
    raw_classes = data.get("classes") or []
    if raw_classes:
        session.flush()
        existing_links = {
            link.class_id: link for link in skill.class_skills
        }
        seen_classes: set[str] = set()
        for c_entry in raw_classes:
            c_name = (
                str(c_entry.get("name", "")).strip()
                if isinstance(c_entry, dict)
                else str(c_entry).strip()
            )
            if not c_name or c_name.casefold() in seen_classes:
                continue
            seen_classes.add(c_name.casefold())
            base_class = _get_or_create_base_class(
                session, book, c_name, cache=class_cache
            )
            if base_class.id not in existing_links:
                skill.class_skills.append(
                    ClassSkill(base_class=base_class, skill=skill, trained="")
                )

    session.flush()
    return skill


def create_skills(
    session: Session,
    source: Book | UUID | str,
    skills_data: Iterable[dict[str, Any]],
) -> list[Skill]:
    """Persist an iterable of parsed skill dicts for *source*."""

    book = _get_or_create_book(session, source)
    caches: dict[str, dict[str, Any]] = {"classes": {}}
    created: list[Skill] = []
    for item in skills_data:
        if not isinstance(item, dict) or not str(item.get("name", "")).strip():
            continue
        created.append(create_skill(session, book, item, _caches=caches))
    return created


def get_skill_by_id(session: Session, skill_id: int) -> Skill | None:
    """Return the :class:`Skill` with primary key *skill_id*, or ``None``."""

    return session.get(Skill, skill_id)


def get_skill_by_name(
    session: Session,
    name: str,
    source_id: UUID | None = None,
) -> Skill | None:
    """Return the :class:`Skill` matching *name* (optionally scoped to *source_id*)."""

    stmt = select(Skill).where(Skill.name == name)
    if source_id is not None:
        stmt = stmt.where(Skill.source_id == source_id)
    return session.scalar(stmt)


def get_skills(
    session: Session,
    source_id: UUID | None = None,
) -> list[Skill]:
    """Return all :class:`Skill` records (optionally filtered by *source_id*)."""

    stmt = select(Skill).order_by(Skill.id)
    if source_id is not None:
        stmt = stmt.where(Skill.source_id == source_id)
    return list(session.scalars(stmt).all())


__all__ = [
    "create_skill",
    "create_skills",
    "get_skill_by_id",
    "get_skill_by_name",
    "get_skills",
]
