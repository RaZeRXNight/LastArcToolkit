"""Create and read queries for standalone supplemental talent trees."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from lastarctoolkit.database.models.book_models import (
    Book,
    SupplementalTalent,
    SupplementalTalentTree,
)
from lastarctoolkit.database.query.book import get_or_create_book
from lastarctoolkit.shared.database_query import apply_query_options, resolve_uuid

_ALLOWED_TIERS = frozenset({"base", "advanced", "general"})


def create_supplemental_talent_tree(
    session: Session,
    source: Book | UUID | str,
    data: dict[str, Any],
    *,
    sort_order: int = 0,
) -> SupplementalTalentTree:
    """Create or update a :class:`SupplementalTalentTree` from a parsed dict."""

    book = get_or_create_book(session, source)
    name = str(data.get("name") or "").strip()
    if not name:
        raise ValueError("Supplemental talent tree must include a non-empty 'name'.")

    target_class = str(
        data.get("target_class") or data.get("target_class_name") or ""
    ).strip()
    if not target_class:
        raise ValueError(
            "Supplemental talent tree must include a non-empty 'target_class'."
        )

    raw_tier = str(data.get("target_class_tier") or "base").strip().lower()
    target_tier = raw_tier if raw_tier in _ALLOWED_TIERS else "base"

    tree = session.scalar(
        select(SupplementalTalentTree).where(
            SupplementalTalentTree.source_id == book.uuid,
            func.lower(SupplementalTalentTree.target_class_name)
            == target_class.casefold(),
            func.lower(SupplementalTalentTree.name) == name.casefold(),
        )
    )
    if tree is None:
        tree = SupplementalTalentTree(
            source=book,
            name=name,
            target_class_name=target_class,
        )
        session.add(tree)
    else:
        tree.name = name
        tree.target_class_name = target_class

    tree.target_class_tier = target_tier
    tree.description = str(data.get("description") or "").strip()
    tree.sort_order = int(data.get("sort_order", sort_order))

    tree.talents.clear()
    session.flush()

    seen_talents: set[str] = set()
    for talent_order, talent_entry in enumerate(data.get("talents") or []):
        if not isinstance(talent_entry, dict):
            continue
        t_name = str(talent_entry.get("name") or "").strip()
        if not t_name or t_name.casefold() in seen_talents:
            continue
        seen_talents.add(t_name.casefold())
        prereqs = [
            str(p).strip()
            for p in (talent_entry.get("prerequisites") or [])
            if str(p).strip()
        ]
        tree.talents.append(
            SupplementalTalent(
                name=t_name,
                description=str(talent_entry.get("description") or "").strip(),
                prerequisites=prereqs,
                sort_order=int(talent_entry.get("sort_order", talent_order)),
            )
        )

    session.flush()
    return tree


def create_supplemental_talents(
    session: Session,
    source: Book | UUID | str,
    trees_data: Iterable[dict[str, Any]],
) -> list[SupplementalTalentTree]:
    """Persist an iterable of parsed supplemental talent tree dicts for *source*."""

    book = get_or_create_book(session, source)
    created: list[SupplementalTalentTree] = []
    for idx, item in enumerate(trees_data):
        if not isinstance(item, dict) or not str(item.get("name") or "").strip():
            continue
        created.append(
            create_supplemental_talent_tree(
                session, book, item, sort_order=idx
            )
        )
    return created


def get_supplemental_talent_tree_by_id(
    session: Session, tree_id: int
) -> SupplementalTalentTree | None:
    """Return the :class:`SupplementalTalentTree` with primary key *tree_id*, or ``None``."""

    return session.scalar(
        select(SupplementalTalentTree)
        .options(selectinload(SupplementalTalentTree.talents))
        .where(SupplementalTalentTree.id == tree_id)
    )


def get_supplemental_talent_tree_by_name(
    session: Session,
    name: str,
    source_id: UUID | None = None,
    target_class: str | None = None,
) -> SupplementalTalentTree | None:
    """Return the :class:`SupplementalTalentTree` matching *name*."""

    stmt = (
        select(SupplementalTalentTree)
        .options(selectinload(SupplementalTalentTree.talents))
        .where(func.lower(SupplementalTalentTree.name) == name.casefold())
    )
    if source_id is not None:
        stmt = stmt.where(SupplementalTalentTree.source_id == source_id)
    if target_class is not None:
        stmt = stmt.where(
            func.lower(SupplementalTalentTree.target_class_name)
            == target_class.casefold()
        )
    return session.scalar(stmt.order_by(SupplementalTalentTree.id.asc()))


def get_supplemental_talent_trees_for_class(
    session: Session,
    target_class_name: str,
    source_id: UUID | Sequence[UUID] | None = None,
) -> list[SupplementalTalentTree]:
    """Return all supplemental talent trees targeting *target_class_name* across active books."""

    cleaned = target_class_name.strip()
    if not cleaned:
        return []
    stmt = (
        select(SupplementalTalentTree)
        .options(selectinload(SupplementalTalentTree.talents))
        .where(
            func.lower(SupplementalTalentTree.target_class_name)
            == cleaned.casefold()
        )
    )
    if source_id is not None:
        if isinstance(source_id, (UUID, str)):
            stmt = stmt.where(
                SupplementalTalentTree.source_id == resolve_uuid(source_id)
            )
        else:
            uids = tuple(dict.fromkeys(resolve_uuid(sid) for sid in source_id))
            if not uids:
                return []
            stmt = stmt.where(SupplementalTalentTree.source_id.in_(uids))
    stmt = stmt.order_by(
        SupplementalTalentTree.sort_order.asc(), SupplementalTalentTree.id.asc()
    )
    return list(session.scalars(stmt).all())


_SUPPLEMENTAL_TALENT_SORT_COLUMNS: dict[str, Any] = {
    "id": SupplementalTalentTree.id,
    "name": SupplementalTalentTree.name,
    "target_class": SupplementalTalentTree.target_class_name,
    "target_class_tier": SupplementalTalentTree.target_class_tier,
}


def get_supplemental_talents(
    session: Session,
    source_id: UUID | Sequence[UUID] | None = None,
    *,
    query: str | None = None,
    name: str | None = None,
    target_class: str | None = None,
    target_class_tier: str | None = None,
    sort_by: str = "id",
    sort_order: str = "asc",
    limit: int | None = None,
    offset: int | None = None,
) -> list[SupplementalTalentTree]:
    """Return :class:`SupplementalTalentTree` records matching the supplied filters."""

    stmt = apply_query_options(
        select(SupplementalTalentTree).options(
            selectinload(SupplementalTalentTree.talents)
        ),
        SupplementalTalentTree,
        source_id=source_id,
        query=query,
        search_columns=(
            SupplementalTalentTree.name,
            SupplementalTalentTree.target_class_name,
            SupplementalTalentTree.description,
        ),
        ilike_filters=(
            (SupplementalTalentTree.name, name),
            (SupplementalTalentTree.target_class_name, target_class),
        ),
        exact_filters=(
            (SupplementalTalentTree.target_class_tier, target_class_tier),
        ),
        sort_columns=_SUPPLEMENTAL_TALENT_SORT_COLUMNS,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )
    return list(session.scalars(stmt).all())


def supplemental_talent_tree_to_dict(
    tree: SupplementalTalentTree,
) -> dict[str, Any]:
    """Serialize a :class:`SupplementalTalentTree` into the parser dictionary schema."""

    return {
        "name": tree.name,
        "target_class": tree.target_class_name,
        "target_class_tier": tree.target_class_tier or "base",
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


__all__ = [
    "create_supplemental_talent_tree",
    "create_supplemental_talents",
    "get_supplemental_talent_tree_by_id",
    "get_supplemental_talent_tree_by_name",
    "get_supplemental_talent_trees_for_class",
    "get_supplemental_talents",
    "supplemental_talent_tree_to_dict",
]
