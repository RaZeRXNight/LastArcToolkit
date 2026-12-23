"""Create and read queries for Skill entities."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from lastarctoolkit.database.models.book_models import (
    Book,
    ClassSkill,
    Skill,
    SkillAction,
)
from lastarctoolkit.database.query.book import get_or_create_book
from lastarctoolkit.shared.database_query import apply_query_options


def create_skill(
    session: Session,
    source: Book | UUID | str,
    data: dict[str, Any],
    *,
    _caches: dict[str, dict[str, Any]] | None = None,
) -> Skill:
    """Create or update a :class:`Skill` record from a parsed skill dict."""

    book = get_or_create_book(session, source)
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
        from lastarctoolkit.database.query.class_ import (
            create_class,
            get_class_by_name,
        )

        session.flush()
        existing_links = {link.class_id: link for link in skill.class_skills}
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
            key = c_name.casefold()
            base_class = (
                class_cache.get(key) if class_cache is not None else None
            )
            if base_class is None:
                base_class = get_class_by_name(
                    session, c_name, source_id=book.uuid
                ) or create_class(session, book, {"name": c_name})
                if class_cache is not None:
                    class_cache[key] = base_class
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

    book = get_or_create_book(session, source)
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

    stmt = select(Skill).where(func.lower(Skill.name) == name.casefold())
    if source_id is not None:
        stmt = stmt.where(Skill.source_id == source_id)
    return session.scalar(stmt.order_by(Skill.id.asc()))


_SKILL_SORT_COLUMNS: dict[str, Any] = {
    "id": Skill.id,
    "name": Skill.name,
    "attribute": Skill.attribute,
    "trained_only": Skill.trained_only,
}


def get_skills(
    session: Session,
    source_id: UUID | Sequence[UUID] | None = None,
    *,
    query: str | None = None,
    name: str | None = None,
    attribute: str | None = None,
    trained_only: bool | None = None,
    armour_check_penalty: bool | None = None,
    sort_by: str = "id",
    sort_order: str = "asc",
    limit: int | None = None,
    offset: int | None = None,
    include_stubs: bool = False,
) -> list[Skill]:
    """Return :class:`Skill` records matching the supplied filters."""

    base_stmt = select(Skill).options(
        selectinload(Skill.actions),
        selectinload(Skill.class_skills).joinedload(ClassSkill.base_class),
    )
    if not include_stubs:
        base_stmt = base_stmt.where(
            or_(
                func.trim(func.coalesce(Skill.description, "")) != "",
                func.trim(func.coalesce(Skill.attribute, "")) != "",
                func.trim(func.coalesce(Skill.additional, "")) != "",
                func.trim(func.coalesce(Skill.time, "")) != "",
                func.trim(func.coalesce(Skill.retry, "")) != "",
                Skill.actions.any(),
            )
        )

    stmt = apply_query_options(
        base_stmt,
        Skill,
        source_id=source_id,
        query=query,
        search_columns=(
            Skill.name,
            Skill.attribute,
            Skill.description,
        ),
        ilike_filters=((Skill.name, name),),
        exact_filters=((Skill.attribute, attribute),),
        bool_filters=(
            (Skill.trained_only, trained_only),
            (Skill.armour_check_penalty, armour_check_penalty),
        ),
        sort_columns=_SKILL_SORT_COLUMNS,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )
    return list(session.scalars(stmt).all())


def skill_to_dict(skill: Skill) -> dict[str, Any]:
    """Serialize a :class:`Skill` model into the parser dictionary schema."""

    return {
        "name": skill.name,
        "attribute": skill.attribute or "",
        "trained_only": bool(skill.trained_only),
        "armour_check_penalty": bool(skill.armour_check_penalty),
        "classes": [
            link.base_class.name
            for link in skill.class_skills
            if link.base_class is not None
        ],
        "description": skill.description or "",
        "actions": [
            {
                "name": action.name,
                "trained_only": bool(action.trained_only),
                "description": action.description or "",
            }
            for action in skill.actions
        ],
        "additional": skill.additional or "",
        "time": skill.time or "",
        "retry": skill.retry or "",
    }


__all__ = [
    "create_skill",
    "create_skills",
    "get_skill_by_id",
    "get_skill_by_name",
    "get_skills",
    "skill_to_dict",
]
