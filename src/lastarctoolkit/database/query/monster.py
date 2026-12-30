"""Create and read queries for Monster entities."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
import re
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from lastarctoolkit.database.models.book_models import (
    Ability,
    Behavior,
    Book,
    Equipage,
    Magick,
    Monster,
    MonsterLoot,
    MonsterSkill,
    Performance,
    Technick,
)
from lastarctoolkit.database.query.book import get_or_create_book
from lastarctoolkit.database.query.magick import (
    create_magick,
    get_magick_by_name,
)
from lastarctoolkit.database.query.performance import (
    create_performance,
    get_performance_by_name,
)
from lastarctoolkit.database.query.skill import create_skill, get_skill_by_name
from lastarctoolkit.database.query.technick import (
    create_technick,
    get_technick_by_name,
)
from lastarctoolkit.shared.database_query import apply_query_options

_KNOWN_DEFENCE_KEYS = frozenset(
    {"ref", "fort", "will", "dr", "immunity", "immunities", "weakness", "weaknesses"}
)
_KNOWN_OFFENCE_KEYS = frozenset(
    {"attacks", "space", "reach", "spells", "performances"}
)
_CURRENCY_LOOT_PATTERN = re.compile(
    r"^\d{1,3}(?:[,.]\d{3})*\s*(?:gp|gil)$|^\d+\s*(?:gp|gil)$",
    re.IGNORECASE,
)
_LOOT_SKIP_LINK_NAMES = frozenset({"none", "nothing"})
_LOOT_NAME_TYPO_ALIASES: dict[str, str] = {
    "poisoner's stilletto": "poisoner's stiletto",
    "thieve's gloves": "thieves' gloves",
    "aviator goggles": "aviator's goggles",
    "sages surplice": "sage's surplice",
}


def _normalize_loot_exact_key(name: str) -> str:
    cleaned = (
        name.replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\xa0", " ")
        .strip()
    )
    cleaned = re.sub(r"[*†]+$", "", cleaned).strip()
    cleaned = re.sub(r"\s+", " ", cleaned).casefold()
    return _LOOT_NAME_TYPO_ALIASES.get(cleaned, cleaned)


def _normalize_loot_fuzzy_key(name: str) -> str:
    exact = _normalize_loot_exact_key(name)
    # Fold apostrophes, hyphens, and punctuation so "Mega Ether" matches
    # "Mega-Ether", "Double-Edge" matches "Double Edge", and "Thieves Gloves"
    # matches "Thieves' Gloves".
    folded = re.sub(r"['’-]+", " ", exact)
    folded = re.sub(r"[^a-z0-9\s]", "", folded)
    return re.sub(r"\s+", " ", folded).strip()


class _EquipageLookup:
    """In-memory index for fast Equipage resolution during monster loot import."""

    def __init__(self, rows: Sequence[tuple[int, UUID, str]]) -> None:
        self.by_source_exact: dict[tuple[UUID, str], int] = {}
        self.any_exact: dict[str, int] = {}
        self.by_source_fuzzy: dict[tuple[UUID, str], int] = {}
        self.any_fuzzy: dict[str, int] = {}

        for eq_id, source_id, eq_name in rows:
            name_variants = [eq_name]
            # Equipage tables (especially Resources & Potions) often list items in
            # inverted alphabetical order (e.g. "Crystal, Fire", "Bone, Cursed",
            # "Mane, Beast") while monster loot uses natural order ("Fire Crystal",
            # "Cursed Bone", "Beast Mane"). Index both forms.
            if "," in eq_name:
                left, _, right = eq_name.partition(",")
                if left.strip() and right.strip() and "," not in right:
                    name_variants.append(f"{right.strip()} {left.strip()}")

            # Ammunition / bundle items include pack sizes like "Wooden Arrows (10)"
            # or "Crossbow Bolts (10)" while monster loot lists "Wooden Arrows".
            stripped_pack = re.sub(r"\s*\(\d+\)\s*$", "", eq_name).strip()
            if stripped_pack and stripped_pack != eq_name:
                name_variants.append(stripped_pack)

            for variant in name_variants:
                exact = _normalize_loot_exact_key(variant)
                fuzzy = _normalize_loot_fuzzy_key(variant)
                self.by_source_exact.setdefault((source_id, exact), eq_id)
                self.any_exact.setdefault(exact, eq_id)
                if fuzzy:
                    self.by_source_fuzzy.setdefault((source_id, fuzzy), eq_id)
                    self.any_fuzzy.setdefault(fuzzy, eq_id)

    def resolve(self, raw_name: str, source_id: UUID) -> int | None:
        cleaned = raw_name.strip()
        if (
            not cleaned
            or cleaned.casefold() in _LOOT_SKIP_LINK_NAMES
            or _CURRENCY_LOOT_PATTERN.fullmatch(cleaned)
        ):
            return None

        candidates = [cleaned]
        # Handle simple pluralised names (e.g. "2 Mythril Blades" -> "Mythril Blade",
        # "Beast Scales" -> "Beast Scale") without clobbering real plurals first.
        if cleaned.endswith("s") and not cleaned.endswith("ss") and len(cleaned) > 3:
            candidates.append(cleaned[:-1])

        for candidate in candidates:
            exact = _normalize_loot_exact_key(candidate)
            hit = self.by_source_exact.get((source_id, exact))
            if hit is not None:
                return hit
            hit = self.any_exact.get(exact)
            if hit is not None:
                return hit

        for candidate in candidates:
            fuzzy = _normalize_loot_fuzzy_key(candidate)
            if not fuzzy:
                continue
            hit = self.by_source_fuzzy.get((source_id, fuzzy))
            if hit is not None:
                return hit
            hit = self.any_fuzzy.get(fuzzy)
            if hit is not None:
                return hit

        return None


def _build_equipage_lookup(session: Session) -> _EquipageLookup:
    rows = session.execute(
        select(Equipage.id, Equipage.source_id, Equipage.name).order_by(
            Equipage.id.asc()
        )
    ).all()
    return _EquipageLookup([(int(r[0]), r[1], str(r[2])) for r in rows])


def link_monster_loot_to_equipage(session: Session) -> int:
    """Resolve unlinked :class:`MonsterLoot` rows against all canonical :class:`Equipage` items.

    Returns the number of newly linked rows. Useful after importing a second
    source book so cross-book drops link regardless of import order.
    """

    lookup = _build_equipage_lookup(session)
    unlinked = session.execute(
        select(MonsterLoot, Monster.source_id)
        .join(Monster, MonsterLoot.monster_id == Monster.id)
        .where(MonsterLoot.equipage_id.is_(None))
    ).all()

    linked_count = 0
    for loot_row, monster_source_id in unlinked:
        matched_id = lookup.resolve(loot_row.raw_name, monster_source_id)
        if matched_id is not None:
            loot_row.equipage_id = matched_id
            linked_count += 1
    if linked_count:
        session.flush()
    return linked_count


def _get_or_create_ability(
    session: Session,
    book: Book,
    name: str,
    description: str,
    cache: dict[str, Ability] | None = None,
) -> Ability:
    key = name.casefold()
    if cache is not None and key in cache:
        return cache[key]

    ability = session.scalar(
        select(Ability).where(
            Ability.source_id == book.uuid,
            func.lower(Ability.name) == key,
        )
    )
    if ability is None:
        ability = Ability(source=book, name=name, description=description)
        session.add(ability)
        session.flush()
    elif description and not ability.description:
        ability.description = description

    if cache is not None:
        cache[key] = ability
    return ability


def _get_or_create_behavior(
    session: Session,
    book: Book,
    name: str,
    description: str = "",
    cache: dict[str, Behavior] | None = None,
) -> Behavior:
    key = name.casefold()
    if cache is not None and key in cache:
        return cache[key]

    behavior = session.scalar(
        select(Behavior).where(
            Behavior.source_id == book.uuid,
            func.lower(Behavior.name) == key,
        )
    )
    if behavior is None:
        behavior = Behavior(source=book, name=name, description=description)
        session.add(behavior)
        session.flush()

    if cache is not None:
        cache[key] = behavior
    return behavior


def create_monster(
    session: Session,
    source: Book | UUID | str,
    data: dict[str, Any],
    *,
    _caches: dict[str, dict[str, Any]] | None = None,
) -> Monster:
    """Create or update a :class:`Monster` record from a parsed monster dict."""

    book = get_or_create_book(session, source)
    name = str(data.get("name", "")).strip()
    if not name:
        raise ValueError("Monster data must include a non-empty 'name'.")

    header: dict[str, Any] = dict(data.get("header") or {})
    defence: dict[str, Any] = dict(data.get("defence") or {})
    offence: dict[str, Any] = dict(data.get("offence") or {})
    statistics: dict[str, Any] = dict(data.get("statistics") or {})
    raw_abilities: list[dict[str, Any]] = list(data.get("abilities") or [])

    defence_extra = {
        k: v for k, v in defence.items() if k.lower() not in _KNOWN_DEFENCE_KEYS
    }
    if "languages" in header:
        defence_extra.setdefault("languages", header["languages"])
    raw_talents = statistics.get("talents")
    if raw_talents:
        defence_extra.setdefault("talents", list(raw_talents))
    raw_class_features = statistics.get("class_features")
    if raw_class_features:
        defence_extra.setdefault("class_features", list(raw_class_features))

    offence_extra = {
        k: v for k, v in offence.items() if k.lower() not in _KNOWN_OFFENCE_KEYS
    }

    immunities = defence.get("immunities") or defence.get("immunity")
    weaknesses = defence.get("weaknesses") or defence.get("weakness")

    monster = session.scalar(
        select(Monster).where(
            Monster.source_id == book.uuid,
            func.lower(Monster.name) == name.casefold(),
        )
    )
    if monster is None:
        monster = Monster(source=book, name=name)
        session.add(monster)
    else:
        monster.name = name

    monster.challenge_rating = header.get("cr", data.get("cr"))
    monster.experience = header.get("xp", data.get("xp"))
    monster.hit_points = header.get("hp", data.get("hp"))
    monster.magic_points = header.get("mp", data.get("mp"))
    monster.initiative = header.get("init", data.get("init"))
    monster.speed = header.get("speed", data.get("speed"))
    monster.senses = header.get("senses", data.get("senses"))
    monster.alignment = header.get("alignment", data.get("alignment"))
    monster.size = header.get("size", data.get("size"))
    monster.monster_type = header.get("type", data.get("type"))
    monster.level = header.get("level", data.get("level"))
    monster.description = header.get("description", data.get("description"))

    monster.reflex = defence.get("ref", data.get("ref"))
    monster.fortitude = defence.get("fort", data.get("fort"))
    monster.will = defence.get("will", data.get("will"))
    monster.damage_reduction = defence.get("dr", data.get("dr"))
    monster.immunities = list(immunities) if immunities is not None else None
    monster.weaknesses = list(weaknesses) if weaknesses is not None else None
    monster.defence_data = defence_extra or None

    attacks = offence.get("attacks", data.get("attacks"))
    monster.attacks = list(attacks) if attacks is not None else None
    monster.space = offence.get("space", data.get("space"))
    monster.reach = offence.get("reach", data.get("reach"))
    monster.offence_data = offence_extra or None

    attributes = statistics.get("attributes", data.get("attributes"))
    monster.attributes = dict(attributes) if attributes is not None else None

    ability_cache = _caches.get("abilities") if _caches else None
    behavior_cache = _caches.get("behaviors") if _caches else None
    technick_cache = _caches.get("technicks") if _caches else None
    skill_cache = _caches.get("skills") if _caches else None
    magick_cache = _caches.get("magicks") if _caches else None
    performance_cache = _caches.get("performances") if _caches else None

    behavior_value = header.get("behavior")
    behaviors: list[Behavior] = []
    seen_behaviors: set[str] = set()
    if isinstance(behavior_value, str) and behavior_value.strip():
        for part in behavior_value.split(","):
            b_name = part.strip()
            if not b_name or b_name.casefold() in seen_behaviors:
                continue
            seen_behaviors.add(b_name.casefold())
            behaviors.append(
                _get_or_create_behavior(
                    session, book, b_name, cache=behavior_cache
                )
            )
    monster.behaviors = behaviors

    abilities: list[Ability] = []
    seen_abilities: set[str] = set()
    for entry in raw_abilities:
        if not isinstance(entry, dict):
            continue
        a_name = str(entry.get("name", "")).strip()
        a_desc = str(entry.get("description", "")).strip()
        if not a_name or a_name.casefold() in seen_abilities:
            continue
        seen_abilities.add(a_name.casefold())
        abilities.append(
            _get_or_create_ability(
                session, book, a_name, a_desc, cache=ability_cache
            )
        )
    monster.abilities = abilities

    technicks: list[Technick] = []
    seen_technicks: set[str] = set()
    for t_entry in statistics.get("technicks") or []:
        t_name = (
            str(t_entry.get("name", "")).strip()
            if isinstance(t_entry, dict)
            else str(t_entry).strip()
        )
        if not t_name or t_name.casefold() in seen_technicks:
            continue
        seen_technicks.add(t_name.casefold())
        t_key = t_name.casefold()
        technick = (
            technick_cache.get(t_key) if technick_cache is not None else None
        )
        if technick is None:
            technick = get_technick_by_name(
                session, t_name, source_id=book.uuid
            ) or create_technick(session, book, {"name": t_name})
            if technick_cache is not None:
                technick_cache[t_key] = technick
        technicks.append(technick)
    monster.technicks = technicks

    has_magicks_key = (
        "spells" in offence
        or "magicks" in statistics
        or "spells" in statistics
        or "magicks" in data
        or "spells" in data
    )
    raw_magicks = (
        offence.get("spells")
        or statistics.get("magicks")
        or statistics.get("spells")
        or data.get("magicks")
        or data.get("spells")
        or []
    )
    if has_magicks_key:
        magicks: list[Magick] = []
        seen_magicks: set[str] = set()
        for m_entry in raw_magicks:
            m_name = (
                str(m_entry.get("name", "")).strip()
                if isinstance(m_entry, dict)
                else str(m_entry).strip()
            )
            if not m_name or m_name.casefold() in seen_magicks:
                continue
            seen_magicks.add(m_name.casefold())
            m_key = m_name.casefold()
            magick = (
                magick_cache.get(m_key) if magick_cache is not None else None
            )
            if magick is None:
                magick = get_magick_by_name(
                    session, m_name, source_id=book.uuid
                ) or create_magick(session, book, {"name": m_name})
                if magick_cache is not None:
                    magick_cache[m_key] = magick
            magicks.append(magick)
        monster.magicks = magicks

    has_performances_key = (
        "performances" in offence
        or "performances" in statistics
        or "performances" in data
    )
    raw_performances = (
        offence.get("performances")
        or statistics.get("performances")
        or data.get("performances")
        or []
    )
    if has_performances_key:
        performances: list[Performance] = []
        seen_performances: set[str] = set()
        for p_entry in raw_performances:
            p_name = (
                str(p_entry.get("name", "")).strip()
                if isinstance(p_entry, dict)
                else str(p_entry).strip()
            )
            if not p_name or p_name.casefold() in seen_performances:
                continue
            seen_performances.add(p_name.casefold())
            p_key = p_name.casefold()
            performance = (
                performance_cache.get(p_key)
                if performance_cache is not None
                else None
            )
            if performance is None:
                performance = get_performance_by_name(
                    session, p_name, source_id=book.uuid
                ) or create_performance(session, book, {"name": p_name})
                if performance_cache is not None:
                    performance_cache[p_key] = performance
            performances.append(performance)
        monster.performances = performances

    raw_skills = statistics.get("skills") or {}
    monster.skill_links.clear()
    session.flush()
    if isinstance(raw_skills, dict):
        seen_skills: set[str] = set()
        for s_name, modifier in raw_skills.items():
            clean_name = str(s_name).strip()
            if not clean_name or clean_name.casefold() in seen_skills:
                continue
            seen_skills.add(clean_name.casefold())
            s_key = clean_name.casefold()
            skill = skill_cache.get(s_key) if skill_cache is not None else None
            if skill is None:
                skill = get_skill_by_name(
                    session, clean_name, source_id=book.uuid
                ) or create_skill(session, book, {"name": clean_name})
                if skill_cache is not None:
                    skill_cache[s_key] = skill
            monster.skill_links.append(
                MonsterSkill(
                    source=book,
                    skill=skill,
                    modifier=str(modifier).strip(),
                )
            )

    session.flush()

    if "items" in data:
        raw_items = data.get("items")
        monster.loot_entries.clear()
        session.flush()
        if isinstance(raw_items, dict):
            equipage_lookup: _EquipageLookup | None = (
                _caches.get("_equipage_lookup") if _caches is not None else None
            )
            if equipage_lookup is None:
                equipage_lookup = _build_equipage_lookup(session)
                if _caches is not None:
                    _caches["_equipage_lookup"] = equipage_lookup

            sort_idx = 0
            for drop_type in ("equipped", "loot", "steal"):
                bucket_entries = raw_items.get(drop_type) or []
                for entry in bucket_entries:
                    if isinstance(entry, dict):
                        item_name = str(
                            entry.get("name") or entry.get("raw_name") or ""
                        ).strip()
                        qty = entry.get("quantity")
                        drop_rate = entry.get("drop_rate")
                        notes = entry.get("notes")
                    else:
                        item_name = str(entry).strip()
                        qty = None
                        drop_rate = None
                        notes = None
                    if not item_name:
                        continue
                    matched_eq_id = equipage_lookup.resolve(
                        item_name, book.uuid
                    )
                    monster.loot_entries.append(
                        MonsterLoot(
                            drop_type=drop_type,
                            raw_name=item_name,
                            quantity=str(qty).strip() if qty is not None else None,
                            drop_rate=(
                                str(drop_rate).strip()
                                if drop_rate is not None
                                else None
                            ),
                            notes=(
                                str(notes).strip() if notes is not None else None
                            ),
                            equipage_id=matched_eq_id,
                            sort_order=sort_idx,
                        )
                    )
                    sort_idx += 1
        session.flush()

    return monster


def create_monsters(
    session: Session,
    source: Book | UUID | str,
    monsters_data: Iterable[dict[str, Any]],
) -> list[Monster]:
    """Persist an iterable of parsed monster dicts for *source*."""

    book = get_or_create_book(session, source)
    caches: dict[str, Any] = {
        "abilities": {},
        "behaviors": {},
        "technicks": {},
        "skills": {},
        "magicks": {},
        "performances": {},
        "_equipage_lookup": _build_equipage_lookup(session),
    }
    created: list[Monster] = []
    for item in monsters_data:
        if not isinstance(item, dict) or not str(item.get("name", "")).strip():
            continue
        created.append(create_monster(session, book, item, _caches=caches))
    return created


def get_monster_by_id(session: Session, monster_id: int) -> Monster | None:
    """Return the :class:`Monster` with primary key *monster_id*, or ``None``."""

    return session.get(Monster, monster_id)


def get_monster_by_name(
    session: Session,
    name: str,
    source_id: UUID | None = None,
) -> Monster | None:
    """Return the :class:`Monster` matching *name* (optionally scoped to *source_id*)."""

    stmt = select(Monster).where(func.lower(Monster.name) == name.casefold())
    if source_id is not None:
        stmt = stmt.where(Monster.source_id == source_id)
    return session.scalar(stmt.order_by(Monster.id.asc()))


_MONSTER_SORT_COLUMNS: dict[str, Any] = {
    "id": Monster.id,
    "name": Monster.name,
    "cr": Monster.challenge_rating,
    "xp": Monster.experience,
    "hp": Monster.hit_points,
    "mp": Monster.magic_points,
    "level": Monster.level,
    "size": Monster.size,
    "type": Monster.monster_type,
    "alignment": Monster.alignment,
}


def get_monsters(
    session: Session,
    source_id: UUID | Sequence[UUID] | None = None,
    *,
    query: str | None = None,
    name: str | None = None,
    cr: str | None = None,
    monster_type: str | None = None,
    size: str | None = None,
    alignment: str | None = None,
    level: str | None = None,
    sort_by: str = "id",
    sort_order: str = "asc",
    limit: int | None = None,
    offset: int | None = None,
) -> list[Monster]:
    """Return :class:`Monster` records matching the supplied filters."""

    stmt = apply_query_options(
        select(Monster).options(
            selectinload(Monster.behaviors),
            selectinload(Monster.abilities),
            selectinload(Monster.technicks),
            selectinload(Monster.magicks),
            selectinload(Monster.performances),
            selectinload(Monster.skill_links).joinedload(MonsterSkill.skill),
            selectinload(Monster.loot_entries).joinedload(MonsterLoot.equipage),
        ),
        Monster,
        source_id=source_id,
        query=query,
        search_columns=(
            Monster.name,
            Monster.monster_type,
            Monster.description,
        ),
        ilike_filters=(
            (Monster.name, name),
            (Monster.monster_type, monster_type),
            (Monster.alignment, alignment),
        ),
        exact_filters=(
            (Monster.challenge_rating, cr),
            (Monster.size, size),
            (Monster.level, level),
        ),
        sort_columns=_MONSTER_SORT_COLUMNS,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )
    return list(session.scalars(stmt).all())


def monster_to_dict(monster: Monster) -> dict[str, Any]:
    """Serialize a :class:`Monster` model into the parser dictionary schema."""

    header: dict[str, Any] = {}
    for key, value in (
        ("cr", monster.challenge_rating),
        ("xp", monster.experience),
        ("hp", monster.hit_points),
        ("mp", monster.magic_points),
        ("init", monster.initiative),
        ("speed", monster.speed),
        ("senses", monster.senses),
        ("alignment", monster.alignment),
        ("size", monster.size),
        ("type", monster.monster_type),
        ("level", monster.level),
    ):
        if value is not None:
            header[key] = value

    if monster.behaviors:
        header["behavior"] = ", ".join(b.name for b in monster.behaviors)

    defence_extra = dict(monster.defence_data or {})
    if "languages" in defence_extra:
        header["languages"] = defence_extra.pop("languages")

    if monster.description is not None:
        header["description"] = monster.description

    defence: dict[str, Any] = {}
    for key, value in (
        ("ref", monster.reflex),
        ("fort", monster.fortitude),
        ("will", monster.will),
        ("dr", monster.damage_reduction),
    ):
        if value is not None:
            defence[key] = value

    if monster.immunities is not None:
        defence["immunity"] = list(monster.immunities)
    if monster.weaknesses is not None:
        defence["weakness"] = list(monster.weaknesses)

    raw_talents = defence_extra.pop("talents", None)
    raw_class_features = defence_extra.pop("class_features", None)
    defence.update(defence_extra)

    offence: dict[str, Any] = {
        "attacks": list(monster.attacks) if monster.attacks is not None else [],
    }
    if monster.space is not None:
        offence["space"] = monster.space
    if monster.reach is not None:
        offence["reach"] = monster.reach
    if monster.magicks:
        offence["spells"] = [m.name for m in monster.magicks]
    if monster.performances:
        offence["performances"] = [p.name for p in monster.performances]
    if monster.offence_data:
        offence.update(monster.offence_data)

    statistics: dict[str, Any] = {}
    if monster.attributes is not None:
        statistics["attributes"] = dict(monster.attributes)
    if raw_class_features is not None:
        statistics["class_features"] = list(raw_class_features)
    if raw_talents is not None:
        statistics["talents"] = list(raw_talents)
    if monster.technicks:
        statistics["technicks"] = [t.name for t in monster.technicks]
    if monster.skill_links:
        statistics["skills"] = {
            link.skill.name: link.modifier for link in monster.skill_links
        }

    abilities = [
        {"name": a.name, "description": a.description} for a in monster.abilities
    ]

    result: dict[str, Any] = {
        "name": monster.name,
        "header": header,
        "defence": defence,
        "offence": offence,
        "statistics": statistics,
        "abilities": abilities,
    }

    if monster.loot_entries:
        items_payload: dict[str, list[dict[str, Any]]] = {}
        for loot in monster.loot_entries:
            item_dict: dict[str, Any] = {"name": loot.raw_name}
            if loot.quantity is not None:
                item_dict["quantity"] = loot.quantity
            if loot.drop_rate is not None:
                item_dict["drop_rate"] = loot.drop_rate
            if loot.notes is not None:
                item_dict["notes"] = loot.notes
            if loot.equipage_id is not None and loot.equipage is not None:
                item_dict["equipage_id"] = loot.equipage_id
                item_dict["equipage_name"] = loot.equipage.name
                item_dict["equipage_category"] = loot.equipage.category
                item_dict["equipage_source_id"] = str(loot.equipage.source_id)
            items_payload.setdefault(loot.drop_type, []).append(item_dict)
        if items_payload:
            result["items"] = items_payload

    return result


__all__ = [
    "create_monster",
    "create_monsters",
    "get_monster_by_id",
    "get_monster_by_name",
    "get_monsters",
    "link_monster_loot_to_equipage",
    "monster_to_dict",
]
