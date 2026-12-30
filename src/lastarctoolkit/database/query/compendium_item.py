"""Single-entry Compendium detail, related items, and High Arcana compatibility queries."""

from __future__ import annotations

import re
from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from lastarctoolkit.database.models.book_models import (
    Aeon,
    BaseClass,
    Book,
    Equipage,
    EquipageCraftingMaterial,
    HighArcana,
    Magick,
    MagickSchool,
    Monster,
    MonsterLoot,
    Performance,
    Race,
    Skill,
    SupplementalTalentTree,
    Technick,
)
from lastarctoolkit.database.query.equipage import (
    extract_scroll_or_score_target,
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
_FOOTNOTE_STRIP_PATTERN = re.compile(r"[*†]+$")
_SKILL_SLUG_ALIASES: dict[str, str] = {
    "light-wpn": "light-weapon",
}

_PREFIX_FALLBACK_TYPES = frozenset(
    {
        ElementType.skills,
        ElementType.technicks,
    }
)

_ELEMENT_MODEL_MAP: dict[ElementType, Any] = {
    ElementType.monsters: Monster,
    ElementType.races: Race,
    ElementType.classes: BaseClass,
    ElementType.talents: SupplementalTalentTree,
    ElementType.equipage: Equipage,
    ElementType.skills: Skill,
    ElementType.technicks: Technick,
    ElementType.magick: Magick,
    ElementType.magick_schools: MagickSchool,
    ElementType.high_arcana: HighArcana,
    ElementType.performances: Performance,
    ElementType.aeons: Aeon,
}


def slugify_entry_name(name: str) -> str:
    """Convert an entry name into a clean lowercase hyphenated URL slug."""

    normalized = _SLUG_STRIP_PATTERN.sub("-", name.strip().lower()).strip("-")
    return normalized or "item"


def _expand_slug_variants(element_type: ElementType, slug: str) -> list[str]:
    """Return ordered slug candidates covering spelling and abbreviation aliases."""

    variants: list[str] = []

    def _add(candidate: str) -> None:
        if candidate and candidate not in variants:
            variants.append(candidate)

    _add(slug)

    if element_type == ElementType.skills:
        alias = _SKILL_SLUG_ALIASES.get(slug)
        if alias:
            _add(alias)
        for short_prefix, canonical_prefix in _SKILL_SLUG_ALIASES.items():
            if slug.startswith(f"{short_prefix}-"):
                _add(f"{canonical_prefix}{slug[len(short_prefix):]}")

    if "armor" in slug:
        _add(re.sub(r"\barmor\b", "armour", slug))
    if "armour" in slug:
        _add(re.sub(r"\barmour\b", "armor", slug))

    return variants


def build_entry_slug_id(entry_id: int | None, name: str) -> str:
    """Build canonical ``{id}-{slug}`` URL segment when an ID is available."""

    slug = slugify_entry_name(name)
    return f"{entry_id}-{slug}" if entry_id is not None else slug


def _non_stub_predicate(element_type: ElementType) -> Any | None:
    """Return SQLAlchemy WHERE predicate excluding descriptionless reference stubs."""

    if element_type == ElementType.classes:
        return or_(
            func.trim(func.coalesce(BaseClass.description, "")) != "",
            func.trim(func.coalesce(BaseClass.hit_points, "")) != "",
            func.trim(func.coalesce(BaseClass.mana_points, "")) != "",
            func.trim(func.coalesce(BaseClass.defence_bonuses, "")) != "",
            func.trim(func.coalesce(BaseClass.initiative, "")) != "",
            func.trim(func.coalesce(BaseClass.starting_gold, "")) != "",
            BaseClass.level_perks.any(),
            BaseClass.talent_trees.any(),
        )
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


def _is_non_stub_record(
    session: Session,
    element_type: ElementType,
    record: Any,
) -> bool:
    """Return whether *record* satisfies the non-stub predicate for *element_type*."""

    predicate = _non_stub_predicate(element_type)
    if predicate is None:
        return True
    model = _ELEMENT_MODEL_MAP[element_type]
    found_id = session.scalar(
        select(model.id).where(model.id == record.id, predicate)
    )
    return found_id is not None


def _find_non_stub_match(
    session: Session,
    element_type: ElementType,
    name_candidates: list[str],
    target_slugs: list[str],
    *,
    source_id: UUID | None = None,
) -> Any | None:
    """Resolve a canonical non-stub record by exact name, exact slug, or prefix fallback."""

    model = _ELEMENT_MODEL_MAP[element_type]

    # 1. Case-insensitive exact name match on non-stub entries
    for candidate in name_candidates:
        stmt = _base_select_for_type(element_type, include_stubs=False).where(
            func.lower(model.name) == candidate.casefold()
        )
        if source_id is not None:
            stmt = stmt.where(model.source_id == source_id)
        matched = session.scalar(stmt.order_by(model.id.asc()))
        if matched is not None:
            return matched

    # 2. Exact slug match on non-stub entries (including spelling/alias variants)
    stmt = _base_select_for_type(element_type, include_stubs=False)
    if source_id is not None:
        stmt = stmt.where(model.source_id == source_id)
    rows = session.execute(
        stmt.with_only_columns(model.id, model.name).order_by(model.id.asc())
    ).all()

    slug_set = set(target_slugs)
    for row_id, row_name in rows:
        if slugify_entry_name(row_name) in slug_set:
            return session.get(model, row_id)

    # 3. Specialized / parameterized prefix fallback on non-stub entries
    # (e.g. "weapon-proficiency-knives-staves" -> "Weapon Proficiency",
    # "skill-focus-persuasion-spellcraft" -> "Skill Focus",
    # "lore-terrestrial" -> "Lore", "perform-instrument" -> "Perform").
    if element_type in _PREFIX_FALLBACK_TYPES:
        best_match: tuple[int, int] | None = None
        for row_id, row_name in rows:
            row_slug = slugify_entry_name(row_name)
            for target_slug in target_slugs:
                if target_slug.startswith(f"{row_slug}-"):
                    if best_match is None or len(row_slug) > best_match[0]:
                        best_match = (len(row_slug), row_id)
        if best_match is not None:
            return session.get(model, best_match[1])

    return None


def _build_name_and_slug_candidates(
    element_type: ElementType,
    raw_identifier: str,
) -> tuple[list[str], list[str]]:
    """Build candidate names and expanded slugs for a single identifier string."""

    raw_names = [raw_identifier]
    stripped_footnote = _FOOTNOTE_STRIP_PATTERN.sub("", raw_identifier).strip()
    if stripped_footnote and stripped_footnote not in raw_names:
        raw_names.append(stripped_footnote)
    base_slug = slugify_entry_name(stripped_footnote or raw_identifier)
    target_slugs = _expand_slug_variants(element_type, base_slug)
    return raw_names, target_slugs


def _find_record(
    session: Session,
    element_type: ElementType,
    identifier: str,
    *,
    source_id: UUID | None = None,
) -> Any | None:
    """Resolve a single record by integer id, ``{id}-{slug}``, exact name, or slug.

    Non-stub canonical entries (including prefix fallbacks for specialized
    references such as ``Weapon Proficiency (knives, staves)`` or
    ``Lore (terrestrial)``) are always preferred over descriptionless FK stubs.
    """

    model = _ELEMENT_MODEL_MAP[element_type]
    cleaned = identifier.strip()
    if not cleaned:
        return None

    # 1. Try integer ID or "{id}-{slug}" prefix. Only short-circuit when the
    # identifier is numeric-only or the slug matches the fetched record's name,
    # so names starting with digits (e.g. "1-Handed", "2-Handed") do not hijack
    # unrelated records with ID 1 or 2.
    id_match = _ID_SLUG_PATTERN.match(cleaned)
    fallback_slug: str | None = None
    stub_by_id: Any | None = None
    if id_match:
        record_id = int(id_match.group("id"))
        id_slug = id_match.group("slug")
        record = session.get(model, record_id)
        if record is not None and (
            id_slug is None
            or slugify_entry_name(record.name) == slugify_entry_name(id_slug)
        ):
            if _is_non_stub_record(session, element_type, record):
                return record
            # If the ID pointed at a descriptionless FK stub, attempt to resolve
            # its canonical non-stub record before falling back to the stub.
            stub_by_id = record
            cleaned = record.name
        elif id_slug:
            fallback_slug = id_slug

    # 2. Prepare ordered candidate groups: always try the full cleaned
    # identifier first (preserving prefixes like "1-handed" / "2-handed")
    # before falling back to a stripped "{id}-{slug}" suffix.
    candidate_groups = [_build_name_and_slug_candidates(element_type, cleaned)]
    if fallback_slug and fallback_slug != cleaned:
        candidate_groups.append(
            _build_name_and_slug_candidates(element_type, fallback_slug)
        )

    # 3. Prefer non-stub matches (scoped to source_id first, then across all sources)
    effective_source_id = (
        source_id
        if source_id is not None
        else (getattr(stub_by_id, "source_id", None) if stub_by_id is not None else None)
    )
    for raw_names, target_slugs in candidate_groups:
        if effective_source_id is not None:
            matched = _find_non_stub_match(
                session,
                element_type,
                raw_names,
                target_slugs,
                source_id=effective_source_id,
            )
            if matched is not None:
                return matched

        matched = _find_non_stub_match(
            session,
            element_type,
            raw_names,
            target_slugs,
            source_id=None,
        )
        if matched is not None:
            return matched

    # 4. Last resort: return an exact stub match only when no canonical non-stub exists
    if stub_by_id is not None:
        return stub_by_id

    stmt = _base_select_for_type(element_type, include_stubs=True)
    if source_id is not None:
        stmt = stmt.where(model.source_id == source_id)
    rows = session.execute(
        stmt.with_only_columns(model.id, model.name).order_by(model.id.asc())
    ).all()
    for _raw_names, target_slugs in candidate_groups:
        slug_set = set(target_slugs)
        for row_id, row_name in rows:
            if slugify_entry_name(row_name) in slug_set:
                return session.get(model, row_id)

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

    if element_type == ElementType.classes:
        stmt = base_stmt
        record_tier = getattr(record, "class_tier", None) or "base"
        stmt = stmt.where(BaseClass.class_tier == record_tier)
        items = list(
            session.scalars(
                stmt.order_by(func.lower(BaseClass.name).asc()).limit(limit)
            ).all()
        )
        if len(items) < 3:
            existing_ids = {c.id for c in items}
            fallback_stmt = base_stmt
            if existing_ids:
                fallback_stmt = fallback_stmt.where(BaseClass.id.notin_(existing_ids))
            items.extend(
                session.scalars(
                    fallback_stmt.order_by(func.lower(BaseClass.name).asc()).limit(
                        limit - len(items)
                    )
                ).all()
            )
        return [
            {
                "id": c.id,
                "name": c.name,
                "slug": build_entry_slug_id(c.id, c.name),
                "subtitle": " · ".join(
                    p
                    for p in (
                        "Advanced Class"
                        if (getattr(c, "class_tier", None) or "base") == "advanced"
                        else "Base Class",
                        f"HP {c.hit_points}" if c.hit_points else None,
                    )
                    if p
                ),
            }
            for c in items
        ]

    if element_type == ElementType.talents:
        stmt = base_stmt.options(selectinload(SupplementalTalentTree.talents))
        if getattr(record, "target_class_name", None):
            same_class = list(
                session.scalars(
                    stmt.where(
                        func.lower(SupplementalTalentTree.target_class_name)
                        == record.target_class_name.casefold()
                    )
                    .order_by(func.lower(SupplementalTalentTree.name).asc())
                    .limit(limit)
                ).all()
            )
        else:
            same_class = []
        items = list(same_class)
        if len(items) < limit:
            existing_ids = {t.id for t in items}
            fallback_stmt = stmt
            if existing_ids:
                fallback_stmt = fallback_stmt.where(
                    SupplementalTalentTree.id.notin_(existing_ids)
                )
            items.extend(
                session.scalars(
                    fallback_stmt.order_by(
                        func.lower(SupplementalTalentTree.target_class_name).asc(),
                        func.lower(SupplementalTalentTree.name).asc(),
                    ).limit(limit - len(items))
                ).all()
            )
        return [
            {
                "id": t.id,
                "name": t.name,
                "slug": build_entry_slug_id(t.id, t.name),
                "subtitle": " · ".join(
                    p
                    for p in (
                        t.target_class_name,
                        f"{len(t.talents)} talents" if t.talents else None,
                    )
                    if p
                ),
            }
            for t in items
        ]

    if element_type == ElementType.aeons:
        stmt = base_stmt
        if getattr(record, "category", None):
            stmt = stmt.where(Aeon.category == record.category)
        items = list(
            session.scalars(
                stmt.order_by(func.lower(Aeon.name).asc()).limit(limit)
            ).all()
        )
        if len(items) < 3:
            existing_ids = {a.id for a in items}
            fallback_stmt = base_stmt
            if existing_ids:
                fallback_stmt = fallback_stmt.where(Aeon.id.notin_(existing_ids))
            items.extend(
                session.scalars(
                    fallback_stmt.order_by(func.lower(Aeon.name).asc()).limit(
                        limit - len(items)
                    )
                ).all()
            )
        return [
            {
                "id": a.id,
                "name": a.name,
                "slug": build_entry_slug_id(a.id, a.name),
                "subtitle": " · ".join(
                    p
                    for p in (
                        a.affinity
                        or (
                            "Special Summon"
                            if a.category == "special_summon"
                            else "Primal"
                        ),
                        a.title,
                    )
                    if p
                ),
            }
            for a in items
        ]

    # Generic related entries for races, skills, technicks, performances, high_arcana
    rows = session.execute(
        base_stmt.with_only_columns(model.id, model.name)
        .order_by(func.lower(model.name).asc())
        .limit(limit)
    ).all()
    return [_summarize_nav_entry(row_id, row_name) for row_id, row_name in rows]


def _get_supplemental_talent_trees_for_class_detail(
    session: Session,
    class_name: str,
) -> list[dict[str, Any]]:
    """Return supplemental talent trees targeting *class_name* with source book metadata."""

    cleaned = class_name.strip()
    if not cleaned:
        return []
    trees = list(
        session.scalars(
            select(SupplementalTalentTree)
            .options(
                selectinload(SupplementalTalentTree.talents),
                joinedload(SupplementalTalentTree.source),
            )
            .where(
                func.lower(SupplementalTalentTree.target_class_name)
                == cleaned.casefold()
            )
            .order_by(
                SupplementalTalentTree.sort_order.asc(),
                SupplementalTalentTree.id.asc(),
            )
        ).all()
    )
    return [
        {
            "id": tree.id,
            "name": tree.name,
            "slug": build_entry_slug_id(tree.id, tree.name),
            "target_class": tree.target_class_name,
            "target_class_tier": tree.target_class_tier or "base",
            "description": tree.description or "",
            "talents": [
                {
                    "name": t.name,
                    "description": t.description or "",
                    "prerequisites": list(t.prerequisites or []),
                }
                for t in tree.talents
            ],
            "source": (
                {"uuid": str(tree.source.uuid), "name": tree.source.name}
                if tree.source is not None
                else None
            ),
        }
        for tree in trees
    ]


def _build_equipage_cross_links(
    session: Session,
    item: Equipage,
    serialized: dict[str, Any],
) -> tuple[dict[str, Any] | None, list[dict[str, Any]], list[dict[str, Any]]]:
    """Build forward ``crafting_recipe`` and reverse ``used_to_craft`` & ``dropped_by_monsters``."""

    # 1. Forward crafting materials (eager-loaded)
    mat_rows = list(
        session.scalars(
            select(EquipageCraftingMaterial)
            .options(joinedload(EquipageCraftingMaterial.material_equipage))
            .where(EquipageCraftingMaterial.equipage_id == item.id)
            .order_by(
                EquipageCraftingMaterial.sort_order.asc(),
                EquipageCraftingMaterial.id.asc(),
            )
        ).all()
    )
    crafting_recipe: dict[str, Any] | None = None
    if mat_rows:
        skill: str | None = None
        dc: int | None = None
        materials_out: list[dict[str, Any]] = []
        for mat in mat_rows:
            if skill is None and mat.craft_skill:
                skill = mat.craft_skill
            if dc is None and mat.craft_dc is not None:
                dc = mat.craft_dc
            entry: dict[str, Any] = {
                "name": mat.material_name,
                "quantity": mat.quantity,
            }
            if mat.craft_skill is not None:
                entry["craft_skill"] = mat.craft_skill
            if mat.craft_dc is not None:
                entry["craft_dc"] = mat.craft_dc
            if (
                mat.material_equipage_id is not None
                and mat.material_equipage is not None
            ):
                eq = mat.material_equipage
                entry["equipage_id"] = eq.id
                entry["equipage_name"] = eq.name
                entry["equipage_slug"] = build_entry_slug_id(eq.id, eq.name)
                entry["equipage_category"] = eq.category
                entry["equipage_source_id"] = str(eq.source_id)
            materials_out.append(entry)
        serialized["crafting_materials"] = materials_out
        crafting_recipe = {
            "raw": item.crafting or "",
            "skill": skill,
            "dc": dc,
            "materials": materials_out,
        }

    # 2. Reverse: Equipage items that consume this item as a crafting material
    used_rows = list(
        session.scalars(
            select(EquipageCraftingMaterial)
            .join(Equipage, EquipageCraftingMaterial.equipage_id == Equipage.id)
            .options(joinedload(EquipageCraftingMaterial.equipage))
            .where(EquipageCraftingMaterial.material_equipage_id == item.id)
            .order_by(
                func.lower(Equipage.category).asc(),
                func.lower(Equipage.name).asc(),
                Equipage.id.asc(),
            )
        ).all()
    )
    used_to_craft: list[dict[str, Any]] = []
    seen_crafted: set[int] = set()
    for link in used_rows:
        eq = link.equipage
        if eq is None or eq.id in seen_crafted:
            continue
        seen_crafted.add(eq.id)
        entry = {
            "id": eq.id,
            "name": eq.name,
            "slug": build_entry_slug_id(eq.id, eq.name),
            "category": eq.category,
            "cost": eq.cost or "",
            "availability": eq.availability or "",
            "quantity": link.quantity,
            "craft_skill": link.craft_skill,
            "craft_dc": link.craft_dc,
            "source_id": str(eq.source_id),
        }
        used_to_craft.append(entry)

    # 3. Reverse: Monsters that equip, drop (loot), or yield (steal) this item
    loot_rows = list(
        session.scalars(
            select(MonsterLoot)
            .join(Monster, MonsterLoot.monster_id == Monster.id)
            .options(joinedload(MonsterLoot.monster))
            .where(MonsterLoot.equipage_id == item.id)
            .order_by(
                func.lower(Monster.name).asc(),
                MonsterLoot.drop_type.asc(),
                MonsterLoot.sort_order.asc(),
            )
        ).all()
    )
    dropped_by_monsters: list[dict[str, Any]] = []
    seen_drops: set[tuple[int, str, str | None, str | None]] = set()
    for loot in loot_rows:
        monster = loot.monster
        if monster is None:
            continue
        dedupe_key = (monster.id, loot.drop_type, loot.drop_rate, loot.quantity)
        if dedupe_key in seen_drops:
            continue
        seen_drops.add(dedupe_key)
        drop_entry: dict[str, Any] = {
            "id": monster.id,
            "name": monster.name,
            "slug": build_entry_slug_id(monster.id, monster.name),
            "cr": monster.challenge_rating or "",
            "level": monster.level or "",
            "monster_type": monster.monster_type or "",
            "drop_type": loot.drop_type,
            "source_id": str(monster.source_id),
        }
        if loot.drop_rate is not None:
            drop_entry["drop_rate"] = loot.drop_rate
        if loot.quantity is not None:
            drop_entry["quantity"] = loot.quantity
        if loot.notes is not None:
            drop_entry["notes"] = loot.notes
        dropped_by_monsters.append(drop_entry)

    return crafting_recipe, used_to_craft, dropped_by_monsters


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

    if resolved_type == ElementType.monsters:
        # Eager-load loot_entries -> equipage to avoid N+1 during serialization
        session.scalars(
            select(Monster)
            .options(selectinload(Monster.loot_entries).joinedload(MonsterLoot.equipage))
            .where(Monster.id == record.id)
        ).first()
    elif resolved_type == ElementType.aeons:
        session.scalars(
            select(Aeon)
            .options(selectinload(Aeon.abilities))
            .where(Aeon.id == record.id)
        ).first()
    elif resolved_type == ElementType.talents:
        session.scalars(
            select(SupplementalTalentTree)
            .options(selectinload(SupplementalTalentTree.talents))
            .where(SupplementalTalentTree.id == record.id)
        ).first()

    spec = get_element_query_spec(resolved_type)
    serialized = dict(spec.serializer(record))
    serialized["id"] = record.id
    serialized["source_id"] = str(record.source_id)
    serialized["slug"] = build_entry_slug_id(record.id, record.name)

    if resolved_type == ElementType.classes:
        serialized["class_tier"] = getattr(record, "class_tier", None) or "base"
    elif resolved_type == ElementType.monsters:
        items_map = serialized.get("items")
        if isinstance(items_map, dict):
            for entries in items_map.values():
                if not isinstance(entries, list):
                    continue
                for entry in entries:
                    if (
                        isinstance(entry, dict)
                        and entry.get("equipage_id") is not None
                        and entry.get("equipage_name")
                    ):
                        entry["equipage_slug"] = build_entry_slug_id(
                            int(entry["equipage_id"]),
                            str(entry["equipage_name"]),
                        )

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

    if resolved_type == ElementType.classes:
        payload["supplemental_talent_trees"] = (
            _get_supplemental_talent_trees_for_class_detail(session, record.name)
        )

    elif resolved_type == ElementType.talents:
        matched_class = _find_record(
            session,
            ElementType.classes,
            record.target_class_name,
        )
        if matched_class is not None:
            payload["target_class_entry"] = {
                "id": matched_class.id,
                "name": matched_class.name,
                "slug": build_entry_slug_id(matched_class.id, matched_class.name),
                "class_tier": getattr(matched_class, "class_tier", None) or "base",
                "source_id": str(matched_class.source_id),
            }

    elif resolved_type == ElementType.magick:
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

    elif resolved_type == ElementType.equipage:
        crafting_recipe, used_to_craft, dropped_by_monsters = (
            _build_equipage_cross_links(session, record, serialized)
        )
        if crafting_recipe is not None:
            payload["crafting_recipe"] = crafting_recipe
        if used_to_craft:
            payload["used_to_craft"] = used_to_craft
        if dropped_by_monsters:
            payload["dropped_by_monsters"] = dropped_by_monsters

        target = extract_scroll_or_score_target(
            record.name,
            record.category,
            effect=serialized.get("effect")
            if isinstance(serialized.get("effect"), str)
            else None,
            description=record.description,
            magicks=serialized.get("magicks"),
            performances=serialized.get("performances"),
        )
        if target is not None:
            target_type, target_name = target
            if target_type == "magick":
                matched_spell = _find_record(
                    session,
                    ElementType.magick,
                    target_name,
                    source_id=record.source_id,
                )
                if matched_spell is not None:
                    serialized["magicks"] = [matched_spell.name]
                    payload["linked_entry"] = {
                        "type": ElementType.magick.value,
                        "id": matched_spell.id,
                        "name": matched_spell.name,
                        "slug": build_entry_slug_id(
                            matched_spell.id, matched_spell.name
                        ),
                        "school": (
                            matched_spell.school.name
                            if matched_spell.school is not None
                            else ""
                        ),
                        "mp_cost": int(matched_spell.mp_cost or 0),
                    }
            elif target_type == "performances":
                matched_perf = _find_record(
                    session,
                    ElementType.performances,
                    target_name,
                    source_id=record.source_id,
                )
                if matched_perf is not None:
                    serialized["performances"] = [matched_perf.name]
                    payload["linked_entry"] = {
                        "type": ElementType.performances.value,
                        "id": matched_perf.id,
                        "name": matched_perf.name,
                        "slug": build_entry_slug_id(
                            matched_perf.id, matched_perf.name
                        ),
                        "check": matched_perf.check or "",
                    }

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
