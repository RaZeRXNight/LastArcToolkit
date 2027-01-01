"""Create and read queries for Equipage entities."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
import re
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from lastarctoolkit.database.models.book_models import (
    Book,
    Equipage,
    EquipageCraftingMaterial,
    Magick,
    MagickEquipage,
)
from lastarctoolkit.database.query.book import get_or_create_book
from lastarctoolkit.database.query.magick import (
    create_magick,
    get_magick_by_name,
)
from lastarctoolkit.shared.database_query import apply_query_options
from lastarctoolkit.shared.parser import parse_crafting_recipe

_COMMON_EQUIPAGE_KEYS = frozenset(
    {
        "name",
        "category",
        "cost",
        "availability",
        "description",
        "crafting",
        "cursed_item",
        "bulk",
        "properties",
        "magicks",
        "magick_links",
        "performances",
        "crafting_materials",
    }
)

_MATERIAL_TYPO_ALIASES: dict[str, str] = {
    "fae wood": "faewood",
    "corrupted fae wood": "corrupted faewood",
    "flame crystal": "fire crystal",
    "venomous fang": "poison fang",
}


def _normalize_material_key(name: str) -> str:
    cleaned = (
        name.replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\xa0", " ")
        .strip()
    )
    cleaned = re.sub(r"\s+", " ", cleaned).casefold()
    return _MATERIAL_TYPO_ALIASES.get(cleaned, cleaned)


def _normalize_material_fuzzy_key(name: str) -> str:
    exact = _normalize_material_key(name)
    folded = re.sub(r"['’-]+", " ", exact)
    folded = re.sub(r"[^a-z0-9\s]", "", folded)
    return re.sub(r"\s+", " ", folded).strip()


def _material_name_variants(eq_name: str) -> list[str]:
    """Generate natural-order, inverted-comma, and pack-stripped lookup variants."""

    variants = [eq_name]
    if "," in eq_name:
        left, _, right = eq_name.partition(",")
        if left.strip() and right.strip() and "," not in right:
            variants.append(f"{right.strip()} {left.strip()}")
    stripped_pack = re.sub(r"\s*\(\d+\)\s*$", "", eq_name).strip()
    if stripped_pack and stripped_pack != eq_name:
        variants.append(stripped_pack)
    return variants


def link_equipage_crafting_materials(session: Session) -> int:
    """Resolve ``material_equipage_id`` on :class:`EquipageCraftingMaterial` rows.

    Prioritises ``Resources`` category items in the same source book, then
    ``Resources`` across all books, then any matching Equipage item in the same
    book or across books. Safe to re-run after importing additional books.
    """

    rows = session.execute(
        select(
            Equipage.id,
            Equipage.source_id,
            Equipage.category,
            Equipage.name,
        ).order_by(Equipage.id.asc())
    ).all()

    # Build tiered lookup tables: resources first, then general equipage.
    res_source_exact: dict[tuple[UUID, str], int] = {}
    res_any_exact: dict[str, int] = {}
    any_source_exact: dict[tuple[UUID, str], int] = {}
    any_exact: dict[str, int] = {}
    res_source_fuzzy: dict[tuple[UUID, str], int] = {}
    res_any_fuzzy: dict[str, int] = {}
    any_source_fuzzy: dict[tuple[UUID, str], int] = {}
    any_fuzzy: dict[str, int] = {}

    for eq_id, src_id, cat, eq_name in rows:
        is_resource = (cat or "").strip().casefold() == "resources"
        for variant in _material_name_variants(str(eq_name)):
            exact = _normalize_material_key(variant)
            fuzzy = _normalize_material_fuzzy_key(variant)
            # Also fold spaces out so "Fae Wood" matches "Faewood" and vice versa.
            compact = exact.replace(" ", "")
            for key in (exact, compact):
                if not key:
                    continue
                if is_resource:
                    res_source_exact.setdefault((src_id, key), int(eq_id))
                    res_any_exact.setdefault(key, int(eq_id))
                any_source_exact.setdefault((src_id, key), int(eq_id))
                any_exact.setdefault(key, int(eq_id))
            if fuzzy:
                if is_resource:
                    res_source_fuzzy.setdefault((src_id, fuzzy), int(eq_id))
                    res_any_fuzzy.setdefault(fuzzy, int(eq_id))
                any_source_fuzzy.setdefault((src_id, fuzzy), int(eq_id))
                any_fuzzy.setdefault(fuzzy, int(eq_id))

    def _resolve(mat_name: str, src_id: UUID) -> int | None:
        cleaned = mat_name.strip()
        if not cleaned:
            return None
        candidates = [cleaned]
        if cleaned.endswith("s") and not cleaned.endswith("ss") and len(cleaned) > 3:
            candidates.append(cleaned[:-1])

        for cand in candidates:
            exact = _normalize_material_key(cand)
            compact = exact.replace(" ", "")
            for key in (exact, compact):
                for table in (
                    res_source_exact.get((src_id, key)),
                    res_any_exact.get(key),
                    any_source_exact.get((src_id, key)),
                    any_exact.get(key),
                ):
                    if table is not None:
                        return table

        for cand in candidates:
            fuzzy = _normalize_material_fuzzy_key(cand)
            if not fuzzy:
                continue
            for table in (
                res_source_fuzzy.get((src_id, fuzzy)),
                res_any_fuzzy.get(fuzzy),
                any_source_fuzzy.get((src_id, fuzzy)),
                any_fuzzy.get(fuzzy),
            ):
                if table is not None:
                    return table
        return None

    unlinked = session.execute(
        select(EquipageCraftingMaterial, Equipage.source_id)
        .join(Equipage, EquipageCraftingMaterial.equipage_id == Equipage.id)
        .where(EquipageCraftingMaterial.material_equipage_id.is_(None))
    ).all()

    linked_count = 0
    for mat_row, eq_source_id in unlinked:
        matched_id = _resolve(mat_row.material_name, eq_source_id)
        if matched_id is not None and matched_id != mat_row.equipage_id:
            mat_row.material_equipage_id = matched_id
            linked_count += 1

    if linked_count:
        session.flush()
    return linked_count

_LEARN_EFFECT_PATTERN = re.compile(r"^\s*learn\s+([^.\n]+?)\.?\s*$", re.IGNORECASE)
_SCROLL_PREFIX_PATTERN = re.compile(r"^(?:magick\s+|spell\s+)?scroll\s+of\s+", re.IGNORECASE)
_SCROLL_SUFFIX_PATTERN = re.compile(r"\s+(?:magick\s+|spell\s+)?scroll$", re.IGNORECASE)
_SCORE_PREFIX_PATTERN = re.compile(r"^(?:orchestral\s+)?score\s+of\s+", re.IGNORECASE)
_SCORE_SUFFIX_PATTERN = re.compile(r"\s+(?:orchestral\s+)?score$", re.IGNORECASE)


def is_magick_scroll_category(category: str | None) -> bool:
    """Return ``True`` when *category* represents a Magick / Spell Scroll table."""

    normalized = (category or "").strip().casefold()
    if not normalized:
        return False
    return (
        normalized.endswith("magick scrolls")
        or normalized.endswith("magick scroll")
        or normalized in {"spell scrolls", "spell scroll"}
    )


def is_orchestral_score_category(category: str | None) -> bool:
    """Return ``True`` when *category* represents the Orchestral Scores table."""

    normalized = (category or "").strip().casefold()
    return normalized in {"orchestral scores", "orchestral score"}


def extract_scroll_or_score_target(
    name: str,
    category: str | None,
    *,
    effect: str | None = None,
    description: str | None = None,
    magicks: Sequence[str] | None = None,
    performances: Sequence[str] | None = None,
) -> tuple[str, str] | None:
    """Resolve ``('magick' | 'performances', target_name)`` for scroll/score equipage."""

    if is_magick_scroll_category(category):
        if magicks:
            for m_name in magicks:
                cleaned = str(m_name).strip()
                if cleaned:
                    return ("magick", cleaned)
        for text in (effect, description):
            if text:
                match = _LEARN_EFFECT_PATTERN.match(text)
                if match and match.group(1).strip():
                    return ("magick", match.group(1).strip())
        cleaned_name = _SCROLL_SUFFIX_PATTERN.sub(
            "", _SCROLL_PREFIX_PATTERN.sub("", (name or "").strip())
        ).strip()
        return ("magick", cleaned_name) if cleaned_name else None

    if is_orchestral_score_category(category):
        if performances:
            for p_name in performances:
                cleaned = str(p_name).strip()
                if cleaned:
                    return ("performances", cleaned)
        for text in (effect, description):
            if text:
                match = _LEARN_EFFECT_PATTERN.match(text)
                if match and match.group(1).strip():
                    return ("performances", match.group(1).strip())
        cleaned_name = _SCORE_SUFFIX_PATTERN.sub(
            "", _SCORE_PREFIX_PATTERN.sub("", (name or "").strip())
        ).strip()
        return ("performances", cleaned_name) if cleaned_name else None

    return None


def _resolve_magick(
    session: Session,
    book: Book,
    name: str,
    cache: dict[str, Magick] | None = None,
) -> Magick:
    key = name.casefold()
    if cache is not None and key in cache:
        return cache[key]
    magick = get_magick_by_name(session, name, source_id=book.uuid) or create_magick(
        session, book, {"name": name}
    )
    if cache is not None:
        cache[key] = magick
    return magick


def create_equipage_item(
    session: Session,
    source: Book | UUID | str,
    data: dict[str, Any],
    *,
    default_category: str = "General Equipment",
    _magick_cache: dict[str, Magick] | None = None,
) -> Equipage:
    """Create or update an :class:`Equipage` record from a parsed item dict."""

    book = get_or_create_book(session, source)
    name = str(data.get("name", "")).strip()
    if not name:
        raise ValueError("Equipage data must include a non-empty 'name'.")

    category = str(data.get("category") or default_category).strip()

    item = session.scalar(
        select(Equipage).where(
            Equipage.source_id == book.uuid,
            Equipage.category == category,
            func.lower(Equipage.name) == name.casefold(),
        )
    )
    if item is None:
        item = Equipage(source=book, name=name, category=category)
        session.add(item)
    else:
        item.name = name

    item.cost = str(data.get("cost") or "").strip()
    item.availability = (
        str(data["availability"]).strip()
        if data.get("availability") is not None
        else None
    )
    item.description = (
        str(data["description"]).strip()
        if data.get("description") is not None
        else None
    )
    item.crafting = (
        str(data["crafting"]).strip() if data.get(
            "crafting") is not None else None
    )
    item.cursed_item = (
        str(data["cursed_item"]).strip()
        if data.get("cursed_item") is not None
        else None
    )
    item.bulk = str(data["bulk"]).strip() if data.get(
        "bulk") is not None else None

    properties = dict(data.get("properties") or {})
    for key, value in data.items():
        if key not in _COMMON_EQUIPAGE_KEYS and value is not None:
            properties[key] = value
    item.properties = properties

    has_links_key = "magick_links" in data or "magicks" in data
    raw_links = data.get("magick_links") or data.get("magicks") or []
    if has_links_key:
        item.magick_links.clear()
        session.flush()
        seen_magicks: set[str] = set()
        for link_entry in raw_links:
            if isinstance(link_entry, dict):
                m_name = str(
                    link_entry.get("name") or link_entry.get("magick") or ""
                ).strip()
                rel_type = link_entry.get("relationship_type")
                rel_desc = link_entry.get("description")
            else:
                m_name = str(link_entry).strip()
                rel_type = None
                rel_desc = None
            if not m_name or m_name.casefold() in seen_magicks:
                continue
            seen_magicks.add(m_name.casefold())
            magick = _resolve_magick(
                session, book, m_name, cache=_magick_cache)
            item.magick_links.append(
                MagickEquipage(
                    magick=magick,
                    relationship_type=rel_type,
                    description=rel_desc,
                )
            )

    item.crafting_materials.clear()
    session.flush()
    recipe = parse_crafting_recipe(item.crafting)
    if recipe is not None:
        craft_skill = str(recipe.get("skill") or "").strip() or None
        raw_dc = recipe.get("dc")
        craft_dc = int(raw_dc) if isinstance(raw_dc, int) else None
        for idx, mat in enumerate(recipe.get("materials") or []):
            if not isinstance(mat, dict):
                continue
            mat_name = str(mat.get("name") or "").strip()
            if not mat_name:
                continue
            mat_qty = int(mat.get("quantity") or 1)
            item.crafting_materials.append(
                EquipageCraftingMaterial(
                    material_name=mat_name,
                    quantity=max(1, mat_qty),
                    craft_skill=craft_skill,
                    craft_dc=craft_dc,
                    sort_order=idx,
                )
            )

    session.flush()
    return item


def create_equipage(
    session: Session,
    source: Book | UUID | str,
    equipage_data: Iterable[dict[str, Any]] | dict[str, Iterable[dict[str, Any]]],
) -> list[Equipage]:
    """Persist parsed equipage records (a list of item dicts or a category-keyed dict)."""

    book = get_or_create_book(session, source)
    magick_cache: dict[str, Magick] = {}
    created: list[Equipage] = []

    if isinstance(equipage_data, dict):
        for category, items in equipage_data.items():
            if not isinstance(items, Iterable):
                continue
            for item in items:
                if not isinstance(item, dict) or not str(item.get("name", "")).strip():
                    continue
                created.append(
                    create_equipage_item(
                        session,
                        book,
                        item,
                        default_category=str(category),
                        _magick_cache=magick_cache,
                    )
                )
        return created

    for item in equipage_data:
        if not isinstance(item, dict) or not str(item.get("name", "")).strip():
            continue
        created.append(
            create_equipage_item(session, book, item,
                                 _magick_cache=magick_cache)
        )
    return created


def get_equipage_by_id(session: Session, equipage_id: int) -> Equipage | None:
    """Return the :class:`Equipage` with primary key *equipage_id*, or ``None``."""

    return session.get(Equipage, equipage_id)


def get_equipage_by_name(
    session: Session,
    name: str,
    source_id: UUID | None = None,
    category: str | None = None,
) -> Equipage | None:
    """Return the :class:`Equipage` matching *name* (optionally scoped to *source_id* and *category*)."""

    stmt = select(Equipage).where(func.lower(Equipage.name) == name.casefold())
    if source_id is not None:
        stmt = stmt.where(Equipage.source_id == source_id)
    if category is not None:
        stmt = stmt.where(Equipage.category == category)
    return session.scalar(stmt.order_by(Equipage.id.asc()))


_EQUIPAGE_SORT_COLUMNS: dict[str, Any] = {
    "id": Equipage.id,
    "name": Equipage.name,
    "category": Equipage.category,
    "cost": Equipage.cost,
    "availability": Equipage.availability,
    "bulk": Equipage.bulk,
}


def get_equipage(
    session: Session,
    source_id: UUID | Sequence[UUID] | None = None,
    category: str | None = None,
    *,
    query: str | None = None,
    name: str | None = None,
    availability: str | None = None,
    cost: str | None = None,
    bulk: str | None = None,
    sort_by: str = "id",
    sort_order: str = "asc",
    limit: int | None = None,
    offset: int | None = None,
) -> list[Equipage]:
    """Return :class:`Equipage` records matching the supplied filters."""

    stmt = apply_query_options(
        select(Equipage).options(
            selectinload(Equipage.magick_links).joinedload(
                MagickEquipage.magick
            ),
            selectinload(Equipage.crafting_materials).joinedload(
                EquipageCraftingMaterial.material_equipage
            ),
        ),
        Equipage,
        source_id=source_id,
        query=query,
        search_columns=(
            Equipage.name,
            Equipage.category,
            Equipage.description,
        ),
        ilike_filters=(
            (Equipage.name, name),
            (Equipage.category, category),
            (Equipage.bulk, bulk),
        ),
        exact_filters=(
            (Equipage.availability, availability),
            (Equipage.cost, cost),
        ),
        sort_columns=_EQUIPAGE_SORT_COLUMNS,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )
    return list(session.scalars(stmt).all())


def equipage_to_dict(item: Equipage) -> dict[str, Any]:
    """Serialize an :class:`Equipage` model into the parser dictionary schema."""

    result: dict[str, Any] = dict(item.properties) if item.properties else {}
    result["name"] = item.name
    result["category"] = item.category
    result["cost"] = item.cost or ""
    if item.availability is not None:
        result["availability"] = item.availability
    if item.description is not None:
        result["description"] = item.description
    if item.crafting is not None or "description" in result or "availability" in result:
        result["crafting"] = item.crafting
    if item.cursed_item is not None:
        result["cursed_item"] = item.cursed_item
    if item.bulk is not None:
        result["bulk"] = item.bulk
    if item.magick_links:
        result["magicks"] = [
            link.magick.name for link in item.magick_links if link.magick
        ]
    if item.crafting_materials:
        materials_payload: list[dict[str, Any]] = []
        for mat in item.crafting_materials:
            mat_dict: dict[str, Any] = {
                "name": mat.material_name,
                "quantity": mat.quantity,
            }
            if mat.craft_skill is not None:
                mat_dict["craft_skill"] = mat.craft_skill
            if mat.craft_dc is not None:
                mat_dict["craft_dc"] = mat.craft_dc
            if (
                mat.material_equipage_id is not None
                and mat.material_equipage is not None
            ):
                mat_dict["equipage_id"] = mat.material_equipage_id
                mat_dict["equipage_name"] = mat.material_equipage.name
                mat_dict["equipage_category"] = mat.material_equipage.category
                mat_dict["equipage_source_id"] = str(
                    mat.material_equipage.source_id
                )
            materials_payload.append(mat_dict)
        if materials_payload:
            result["crafting_materials"] = materials_payload
    target = extract_scroll_or_score_target(
        item.name,
        item.category,
        effect=result.get("effect") if isinstance(result.get("effect"), str) else None,
        description=item.description,
        magicks=result.get("magicks"),
    )
    if target is not None:
        target_type, target_name = target
        if target_type == "magick" and not result.get("magicks"):
            result["magicks"] = [target_name]
        elif target_type == "performances" and not result.get("performances"):
            result["performances"] = [target_name]
    return result


__all__ = [
    "create_equipage",
    "create_equipage_item",
    "equipage_to_dict",
    "extract_scroll_or_score_target",
    "get_equipage",
    "get_equipage_by_id",
    "get_equipage_by_name",
    "is_magick_scroll_category",
    "is_orchestral_score_category",
    "link_equipage_crafting_materials",
]
