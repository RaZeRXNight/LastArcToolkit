"""Single-entry Compendium detail, related items, and High Arcana compatibility queries."""

from __future__ import annotations

import re
from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from lastarctoolkit.database.models.book_models import (
    BaseClass,
    Book,
    Equipage,
    HighArcana,
    Magick,
    MagickSchool,
    Monster,
    Performance,
    Race,
    Skill,
    Technick,
)
from lastarctoolkit.shared.constants import ElementType
from lastarctoolkit.shared.database_query import (
    get_element_query_spec,
    resolve_element_type,
    resolve_uuid,
)
from lastarctoolkit.shared.high_arcana_logic import (
    evaluate_high_arcana_compatibility,
    evaluate_high_arcana_spells,
    evaluate_spell_high_arcana,
)

_ID_SLUG_PATTERN = re.compile(r"^(?P<id>\d+)(?:-(?P<slug>.+))?$")
_SLUG_STRIP_PATTERN = re.compile(r"[^a-z0-9]+")

_ELEMENT_MODEL_MAP: dict[ElementType, Any] = {
    ElementType.monsters: Monster,
    ElementType.races: Race,
    ElementType.classes: BaseClass,
    ElementType.equipage: Equipage,
    ElementType.skills: Skill,
    ElementType.technicks: Technick,
    ElementType.magick: Magick,
    ElementType.magick_schools: MagickSchool,
    ElementType.high_arcana: HighArcana,
    ElementType.performances: Performance,
}


def slugify_entry_name(name: str) -> str:
    """Convert an entry name into a clean lowercase hyphenated URL slug."""

    normalized = _SLUG_STRIP_PATTERN.sub("-", name.strip().lower()).strip("-")
    return normalized or "item"


def build_entry_slug_id(entry_id: int | None, name: str) -> str:
    """Build canonical ``{id}-{slug}`` URL segment when an ID is available."""

    slug = slugify_entry_name(name)
    return f"{entry_id}-{slug}" if entry_id is not None else slug


def _non_stub_predicate(element_type: ElementType) -> Any | None:
    """Return SQLAlchemy WHERE predicate excluding descriptionless reference stubs."""

    if element_type == ElementType.magick:
        return or_(
            func.trim(func.coalesce(Magick.description, "")) != "",
            func.trim(func.coalesce(Magick.time, "")) != "",
            func.trim(func.coalesce(Magick.target, "")) != "",
            func.trim(func.coalesce(Magick.check, "")) != "",
            func.trim(func.coalesce(Magick.special, "")) != "",
            Magick.dc_effects.any(),
        )
    if element_type == ElementType.magick_schools:
        return func.trim(func.coalesce(MagickSchool.description, "")) != ""
    if element_type == ElementType.high_arcana:
        return func.trim(func.coalesce(HighArcana.description, "")) != ""
    if element_type == ElementType.performances:
        return or_(
            func.trim(func.coalesce(Performance.description, "")) != "",
            func.trim(func.coalesce(Performance.check, "")) != "",
            func.trim(func.coalesce(Performance.special, "")) != "",
            Performance.dc_effects.any(),
        )
    if element_type == ElementType.skills:
        return or_(
            func.trim(func.coalesce(Skill.attribute, "")) != "",
            func.trim(func.coalesce(Skill.description, "")) != "",
            func.trim(func.coalesce(Skill.additional, "")) != "",
            func.trim(func.coalesce(Skill.time, "")) != "",
            func.trim(func.coalesce(Skill.retry, "")) != "",
            Skill.actions.any(),
        )
    if element_type == ElementType.technicks:
        return or_(
            func.trim(func.coalesce(Technick.description, "")) != "",
            func.trim(func.coalesce(Technick.special, "")) != "",
        )
    return None


def _base_select_for_type(element_type: ElementType, *, include_stubs: bool = False) -> Any:
    model = _ELEMENT_MODEL_MAP[element_type]
    stmt = select(model)
    if not include_stubs:
        predicate = _non_stub_predicate(element_type)
        if predicate is not None:
            stmt = stmt.where(predicate)
    return stmt


def _find_record(
    session: Session,
    element_type: ElementType,
    identifier: str,
    *,
    source_id: UUID | None = None,
) -> Any | None:
    """Resolve a single record by integer id, ``{id}-{slug}``, exact name, or slug."""

    model = _ELEMENT_MODEL_MAP[element_type]
    cleaned = identifier.strip()
    if not cleaned:
        return None

    # 1. Try integer ID or "{id}-{slug}" prefix
    id_match = _ID_SLUG_PATTERN.match(cleaned)
    fallback_slug: str | None = None
    if id_match:
        record_id = int(id_match.group("id"))
        record = session.get(model, record_id)
        if record is not None:
            return record
        fallback_slug = id_match.group("slug")

    # 2. Try case-insensitive exact name match (preferring non-stub entries)
    name_candidates = [cleaned]
    if fallback_slug:
        name_candidates.append(fallback_slug)

    for candidate in name_candidates:
        stmt = _base_select_for_type(element_type, include_stubs=False).where(
            func.lower(model.name) == candidate.casefold()
        )
        if source_id is not None:
            stmt = stmt.where(model.source_id == source_id)
        matched = session.scalar(stmt.order_by(model.id.asc()))
        if matched is not None:
            return matched

    # 3. Try slug match across category entries (non-stubs first, then all)
    target_slug = slugify_entry_name(fallback_slug or cleaned)
    for include_stubs in (False, True):
        stmt = _base_select_for_type(element_type, include_stubs=include_stubs)
        if source_id is not None:
            stmt = stmt.where(model.source_id == source_id)
        rows = session.execute(
            stmt.with_only_columns(model.id, model.name).order_by(model.id.asc())
        ).all()
        for row_id, row_name in rows:
            if slugify_entry_name(row_name) == target_slug:
                return session.get(model, row_id)

    # 4. Fallback for specialized skills/technicks (e.g. "lore-arcana" -> "Lore",
    # "perform-sing" -> "Perform", "weapon-focus-longsword" -> "Weapon Focus").
    if element_type in (ElementType.skills, ElementType.technicks):
        stmt = _base_select_for_type(element_type, include_stubs=False)
        if source_id is not None:
            stmt = stmt.where(model.source_id == source_id)
        rows = session.execute(
            stmt.with_only_columns(model.id, model.name).order_by(model.id.asc())
        ).all()
        best_match: tuple[int, int] | None = None
        for row_id, row_name in rows:
            row_slug = slugify_entry_name(row_name)
            if target_slug.startswith(f"{row_slug}-"):
                if best_match is None or len(row_slug) > best_match[0]:
                    best_match = (len(row_slug), row_id)
        if best_match is not None:
            return session.get(model, best_match[1])

    return None


def _summarize_nav_entry(row_id: int, row_name: str, subtitle: str | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "id": row_id,
        "name": row_name,
        "slug": build_entry_slug_id(row_id, row_name),
    }
    if subtitle:
        payload["subtitle"] = subtitle
    return payload


def _get_adjacent_entries(
    session: Session,
    element_type: ElementType,
    record: Any,
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Return alphabetical ``(previous, next)`` neighbors in the same category & source."""

    model = _ELEMENT_MODEL_MAP[element_type]
    stmt = _base_select_for_type(element_type, include_stubs=False)
    if getattr(record, "source_id", None) is not None:
        stmt = stmt.where(model.source_id == record.source_id)

    # For equipage, navigate adjacent entries within the same category when available
    if element_type == ElementType.equipage and getattr(record, "category", None):
        stmt = stmt.where(Equipage.category == record.category)

    rows = session.execute(
        stmt.with_only_columns(model.id, model.name).order_by(
            func.lower(model.name).asc(), model.id.asc()
        )
    ).all()

    for idx, (row_id, _row_name) in enumerate(rows):
        if row_id == record.id:
            prev_item = (
                _summarize_nav_entry(rows[idx - 1][0], rows[idx - 1][1])
                if idx > 0
                else None
            )
            next_item = (
                _summarize_nav_entry(rows[idx + 1][0], rows[idx + 1][1])
                if idx + 1 < len(rows)
                else None
            )
            return prev_item, next_item

    return None, None


def _get_related_entries(
    session: Session,
    element_type: ElementType,
    record: Any,
    limit: int = 6,
) -> list[dict[str, Any]]:
    """Return up to *limit* contextual related entries in the same category."""

    model = _ELEMENT_MODEL_MAP[element_type]
    base_stmt = _base_select_for_type(element_type, include_stubs=False).where(
        model.id != record.id
    )
    if getattr(record, "source_id", None) is not None:
        base_stmt = base_stmt.where(model.source_id == record.source_id)

    if element_type == ElementType.equipage:
        stmt = base_stmt
        if getattr(record, "category", None):
            stmt = stmt.where(Equipage.category == record.category)
        items = list(
            session.scalars(
                stmt.order_by(func.lower(Equipage.name).asc()).limit(limit)
            ).all()
        )
        related: list[dict[str, Any]] = []
        for eq in items:
            extra = eq.properties if isinstance(eq.properties, dict) else {}
            damage = extra.get("damage")
            size = extra.get("size")
            parts = [
                str(p)
                for p in (
                    damage,
                    size,
                    f"{eq.cost} gil" if eq.cost else None,
                    eq.availability,
                )
                if p
            ]
            related.append(
                {
                    "id": eq.id,
                    "name": eq.name,
                    "slug": build_entry_slug_id(eq.id, eq.name),
                    "category": eq.category,
                    "subtitle": " · ".join(parts[:2]) if parts else eq.category,
                }
            )
        return related

    if element_type == ElementType.monsters:
        stmt = base_stmt
        if getattr(record, "monster_type", None):
            stmt = stmt.where(func.lower(Monster.monster_type) == record.monster_type.casefold())
        items = list(
            session.scalars(
                stmt.order_by(func.lower(Monster.name).asc()).limit(limit)
            ).all()
        )
        if len(items) < 3:
            existing_ids = {m.id for m in items}
            fallback_stmt = base_stmt
            if existing_ids:
                fallback_stmt = fallback_stmt.where(Monster.id.notin_(existing_ids))
            fallback = list(
                session.scalars(
                    fallback_stmt.order_by(func.lower(Monster.name).asc()).limit(
                        limit - len(items)
                    )
                ).all()
            )
            items.extend(fallback)
        return [
            {
                "id": m.id,
                "name": m.name,
                "slug": build_entry_slug_id(m.id, m.name),
                "subtitle": " · ".join(
                    p
                    for p in (
                        f"CR {m.challenge_rating}" if m.challenge_rating else None,
                        f"Lv {m.level}" if m.level else None,
                        " ".join(x for x in (m.size, m.monster_type) if x) or None,
                    )
                    if p
                ),
            }
            for m in items
        ]

    # Generic related entries for classes, races, skills, technicks, performances, high_arcana
    rows = session.execute(
        base_stmt.with_only_columns(model.id, model.name)
        .order_by(func.lower(model.name).asc())
        .limit(limit)
    ).all()
    return [_summarize_nav_entry(row_id, row_name) for row_id, row_name in rows]


def _get_magick_siblings(
    session: Session,
    spell: Magick,
) -> list[dict[str, Any]]:
    """Return all non-stub spells sharing *spell*'s magick school for the codex rail."""

    stmt = (
        _base_select_for_type(ElementType.magick, include_stubs=False)
        .options(joinedload(Magick.school))
        .where(Magick.source_id == spell.source_id)
    )
    if spell.school_id is not None:
        stmt = stmt.where(Magick.school_id == spell.school_id)

    spells = list(
        session.scalars(
            stmt.order_by(Magick.mp_cost.asc(), func.lower(Magick.name).asc())
        ).all()
    )
    return [
        {
            "id": s.id,
            "name": s.name,
            "slug": build_entry_slug_id(s.id, s.name),
            "mp_cost": int(s.mp_cost or 0),
            "school": s.school.name if s.school is not None else "",
        }
        for s in spells
    ]


def _load_high_arcana_for_source(
    session: Session,
    source_id: UUID | None = None,
) -> list[HighArcana]:
    stmt = _base_select_for_type(ElementType.high_arcana, include_stubs=False)
    if source_id is not None:
        scoped = list(
            session.scalars(
                stmt.where(HighArcana.source_id == source_id).order_by(
                    func.lower(HighArcana.name).asc()
                )
            ).all()
        )
        if scoped:
            return scoped
    return list(
        session.scalars(stmt.order_by(func.lower(HighArcana.name).asc())).all()
    )


def _load_spells_for_source(
    session: Session,
    source_id: UUID | None = None,
) -> list[Magick]:
    stmt = (
        _base_select_for_type(ElementType.magick, include_stubs=False)
        .outerjoin(MagickSchool, Magick.school_id == MagickSchool.id)
        .options(joinedload(Magick.school), selectinload(Magick.dc_effects))
    )
    if source_id is not None:
        scoped = list(
            session.scalars(
                stmt.where(Magick.source_id == source_id).order_by(
                    func.lower(func.coalesce(MagickSchool.name, "")).asc(),
                    Magick.mp_cost.asc(),
                    func.lower(Magick.name).asc(),
                )
            ).all()
        )
        if scoped:
            return scoped
    return list(
        session.scalars(
            stmt.order_by(
                func.lower(func.coalesce(MagickSchool.name, "")).asc(),
                Magick.mp_cost.asc(),
                func.lower(Magick.name).asc(),
            )
        ).all()
    )


def get_compendium_item_detail(
    session: Session,
    element_type: ElementType | str,
    identifier: str,
    *,
    source_id: UUID | str | None = None,
) -> dict[str, Any] | None:
    """Fetch a single Compendium item with navigation, related entries, and High Arcana data."""

    resolved_type = resolve_element_type(element_type)
    resolved_source_id = resolve_uuid(source_id) if source_id is not None else None
    record = _find_record(
        session,
        resolved_type,
        identifier,
        source_id=resolved_source_id,
    )
    if record is None:
        return None

    spec = get_element_query_spec(resolved_type)
    serialized = dict(spec.serializer(record))
    serialized["id"] = record.id
    serialized["source_id"] = str(record.source_id)
    serialized["slug"] = build_entry_slug_id(record.id, record.name)

    book = session.get(Book, record.source_id)
    source_payload = (
        {"uuid": str(book.uuid), "name": book.name} if book is not None else None
    )

    prev_entry, next_entry = _get_adjacent_entries(session, resolved_type, record)
    related_entries = _get_related_entries(session, resolved_type, record)

    payload: dict[str, Any] = {
        "type": resolved_type.value,
        "item": serialized,
        "source": source_payload,
        "previous": prev_entry,
        "next": next_entry,
        "related": related_entries,
    }

    if resolved_type == ElementType.magick:
        payload["siblings"] = _get_magick_siblings(session, record)
        high_arcana_rows = _load_high_arcana_for_source(session, record.source_id)
        evaluated = evaluate_spell_high_arcana(serialized, high_arcana_rows)
        for entry in evaluated:
            entry["slug"] = build_entry_slug_id(entry.get("id"), entry["name"])
        payload["compatible_high_arcana"] = evaluated

    elif resolved_type == ElementType.high_arcana:
        spell_rows = _load_spells_for_source(session, record.source_id)
        compatible_spells = evaluate_high_arcana_spells(
            serialized,
            spell_rows,
            only_compatible=True,
        )
        for entry in compatible_spells:
            entry["slug"] = build_entry_slug_id(entry.get("id"), entry["name"])
        payload["compatible_spells"] = compatible_spells

    return payload


def get_high_arcana_compatibility_payload(
    session: Session,
    *,
    spell_id: int | None = None,
    high_arcana_id: int | None = None,
    source_id: UUID | str | None = None,
) -> dict[str, Any]:
    """Compute High Arcana <-> Spell compatibility for API consumers."""

    if spell_id is None and high_arcana_id is None:
        raise ValueError("Provide at least one of 'spell_id' or 'high_arcana_id'.")

    resolved_source_id = resolve_uuid(source_id) if source_id is not None else None

    if spell_id is not None and high_arcana_id is not None:
        spell = session.get(Magick, spell_id)
        if spell is None:
            raise LookupError(f"Spell {spell_id} not found.")
        arcana = session.get(HighArcana, high_arcana_id)
        if arcana is None:
            raise LookupError(f"High Arcana {high_arcana_id} not found.")
        verdict = evaluate_high_arcana_compatibility(spell, arcana)
        return {
            "spell": {
                "id": spell.id,
                "name": spell.name,
                "slug": build_entry_slug_id(spell.id, spell.name),
                "school": spell.school.name if spell.school else "",
                "mp_cost": int(spell.mp_cost or 0),
            },
            "high_arcana": {
                "id": arcana.id,
                "name": arcana.name,
                "slug": build_entry_slug_id(arcana.id, arcana.name),
                "description": arcana.description or "",
            },
            **verdict.to_dict(),
        }

    if spell_id is not None:
        spell = session.get(Magick, spell_id)
        if spell is None:
            raise LookupError(f"Spell {spell_id} not found.")
        arcanas = _load_high_arcana_for_source(
            session, resolved_source_id or spell.source_id
        )
        evaluated = evaluate_spell_high_arcana(spell, arcanas)
        for entry in evaluated:
            entry["slug"] = build_entry_slug_id(entry.get("id"), entry["name"])
        return {
            "spell": {
                "id": spell.id,
                "name": spell.name,
                "slug": build_entry_slug_id(spell.id, spell.name),
                "school": spell.school.name if spell.school else "",
                "mp_cost": int(spell.mp_cost or 0),
            },
            "compatible_count": sum(1 for e in evaluated if e["compatible"]),
            "results": evaluated,
        }

    assert high_arcana_id is not None
    arcana = session.get(HighArcana, high_arcana_id)
    if arcana is None:
        raise LookupError(f"High Arcana {high_arcana_id} not found.")
    spells = _load_spells_for_source(
        session, resolved_source_id or arcana.source_id
    )
    compatible_spells = evaluate_high_arcana_spells(
        arcana, spells, only_compatible=True
    )
    for entry in compatible_spells:
        entry["slug"] = build_entry_slug_id(entry.get("id"), entry["name"])
    return {
        "high_arcana": {
            "id": arcana.id,
            "name": arcana.name,
            "slug": build_entry_slug_id(arcana.id, arcana.name),
            "description": arcana.description or "",
        },
        "compatible_count": len(compatible_spells),
        "results": compatible_spells,
    }


__all__ = [
    "build_entry_slug_id",
    "get_compendium_item_detail",
    "get_high_arcana_compatibility_payload",
    "slugify_entry_name",
]
