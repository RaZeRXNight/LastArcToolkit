"""Regression tests for PR #30 Major backend/database/parser issues (#6-#10)."""

from __future__ import annotations

from collections import OrderedDict
from itertools import combinations
from uuid import uuid4

from fastapi.testclient import TestClient

from lastarctoolkit.dataExtractors import pdfParserV1
from lastarctoolkit.database import (
    configure_database,
    get_session,
    init_db,
    populate_database,
    reset_database,
)
from lastarctoolkit.database.query import character as character_query
from lastarctoolkit.database.query.character import (
    _OPTIONS_CACHE,
    _OPTIONS_CACHE_MAX_ENTRIES,
    _OPTIONS_CACHE_TTL_SECONDS,
    clear_character_builder_options_cache,
    get_character_builder_options,
)
from lastarctoolkit.database.query.class_ import get_class_by_name
from lastarctoolkit.database.query.compendium_item import get_compendium_item_detail
from lastarctoolkit.database.query.equipage import get_equipage_by_name
from lastarctoolkit.shared.character_logic import (
    calculate_character_sheet,
    get_weapon_attack_summary,
)
from lastarctoolkit.web.backend.apis import characters as characters_api
from lastarctoolkit.web.backend.app import create_app


# ---------------------------------------------------------------------------
# Major #6: Bounded LRU/TTL _OPTIONS_CACHE, source_ids canonicalization,
#           reset_database() cache invalidation, and class_to_rule_dict export
# ---------------------------------------------------------------------------


def test_options_cache_canonicalizes_random_source_ids_and_prevents_unbounded_growth() -> None:
    configure_database("sqlite://")
    init_db()
    clear_character_builder_options_cache()

    book = populate_database(
        {
            "races": [{"name": "Human", "metadata": {}, "traits": []}],
        },
        source_name="Core Rulebook",
    )

    with get_session() as session:
        for _ in range(100):
            res = get_character_builder_options(
                session, source_ids=[book.uuid, uuid4()], sections=["races"]
            )
            assert [r["name"] for r in res["races"]] == ["Human"]

        for _ in range(20):
            res = get_character_builder_options(
                session, source_ids=[uuid4()], sections=["races"]
            )
            assert res["races"] == []

    # Valid book + random UUIDs canonicalize to a single cache entry;
    # random-only UUIDs return empty without inserting cache entries.
    assert isinstance(_OPTIONS_CACHE, OrderedDict)
    assert len(_OPTIONS_CACHE) == 1


def test_options_cache_enforces_lru_cap_and_prunes_expired_entries() -> None:
    configure_database("sqlite://")
    init_db()
    clear_character_builder_options_cache()

    books = [
        populate_database(
            {"races": [{"name": f"Race {idx}", "metadata": {}, "traits": []}]},
            source_name=f"Book {idx}",
        )
        for idx in range(7)
    ]
    book_uuids = [b.uuid for b in books]

    # Generate > 64 valid distinct source subsets (7 books -> 127 non-empty subsets)
    subsets: list[tuple] = []
    for size in range(1, len(book_uuids) + 1):
        for combo in combinations(book_uuids, size):
            subsets.append(combo)
            if len(subsets) >= _OPTIONS_CACHE_MAX_ENTRIES + 10:
                break
        if len(subsets) >= _OPTIONS_CACHE_MAX_ENTRIES + 10:
            break

    with get_session() as session:
        for subset in subsets[:_OPTIONS_CACHE_MAX_ENTRIES]:
            get_character_builder_options(
                session, source_ids=subset, sections=["races"]
            )
        assert len(_OPTIONS_CACHE) == _OPTIONS_CACHE_MAX_ENTRIES

        # Access the oldest cached key to promote it to MRU before adding a new key
        oldest_key = next(iter(_OPTIONS_CACHE.keys()))
        second_oldest_key = list(_OPTIONS_CACHE.keys())[1]
        get_character_builder_options(
            session, source_ids=oldest_key[1], sections=["races"]
        )
        assert next(reversed(_OPTIONS_CACHE.keys())) == oldest_key

        # Inserting new subsets must cap size at _OPTIONS_CACHE_MAX_ENTRIES and evict LRU
        get_character_builder_options(
            session, source_ids=subsets[_OPTIONS_CACHE_MAX_ENTRIES], sections=["races"]
        )
        assert len(_OPTIONS_CACHE) == _OPTIONS_CACHE_MAX_ENTRIES
        assert oldest_key in _OPTIONS_CACHE
        assert second_oldest_key not in _OPTIONS_CACHE

        for subset in subsets[_OPTIONS_CACHE_MAX_ENTRIES + 1 :]:
            get_character_builder_options(
                session, source_ids=subset, sections=["races"]
            )
        assert len(_OPTIONS_CACHE) == _OPTIONS_CACHE_MAX_ENTRIES

        # Backdate every entry past TTL; a single lookup must prune all expired entries
        for key, (ts, payload) in list(_OPTIONS_CACHE.items()):
            _OPTIONS_CACHE[key] = (ts - (_OPTIONS_CACHE_TTL_SECONDS + 10.0), payload)

        get_character_builder_options(
            session, source_ids=subsets[0], sections=["races"]
        )
        assert len(_OPTIONS_CACHE) == 1


def test_reset_database_clears_character_builder_options_cache() -> None:
    configure_database("sqlite://")
    init_db()
    clear_character_builder_options_cache()

    populate_database(
        {"races": [{"name": "Human", "metadata": {}, "traits": []}]},
        source_name="Core Rulebook",
    )

    with get_session() as session:
        before_direct = get_character_builder_options(session, sections=["core"])
        assert [r["name"] for r in before_direct["races"]] == ["Human"]
    assert len(_OPTIONS_CACHE) >= 1

    client = TestClient(create_app(debug=False))
    before = client.get("/v1/api/characters/options", params={"sections": "core"})
    assert before.status_code == 200
    assert [r["name"] for r in before.json()["races"]] == ["Human"]

    reset_database()
    assert len(_OPTIONS_CACHE) == 0

    after = client.get("/v1/api/characters/options", params={"sections": "core"})
    assert after.status_code == 200
    assert after.json()["races"] == []


def test_class_to_rule_dict_is_exported_in_character_query_all() -> None:
    assert "class_to_rule_dict" in character_query.__all__


# ---------------------------------------------------------------------------
# Major #7: calculate_character_endpoint uses class_to_rule_dict for class_name
# ---------------------------------------------------------------------------


def test_calculate_character_endpoint_dedupes_class_id_and_class_name() -> None:
    configure_database("sqlite://")
    init_db()
    clear_character_builder_options_cache()

    populate_database(
        {
            "classes": [
                {
                    "name": "Warrior",
                    "description": "Frontline martial specialist.",
                    "hit_points": "30 + Vit mod at 1st level; 10 + Vit mod per level",
                    "mana_points": "0",
                    "defence_bonuses": "+2 Fort, +1 Ref",
                    "initiative": "d8",
                    "starting_gold": "500",
                    "class_skills": ["Athletics", "Endurance"],
                    "starting_technicks": ["Armour Proficiency (Light)"],
                    "bonus_technicks": ["Power Attack", "Weapon Focus"],
                    "progression": [
                        {"level": 1, "features": ["Talent"]},
                        {"level": 2, "features": ["Bonus Technick"]},
                    ],
                    "talent_trees": [],
                }
            ]
        },
        source_name="Core Rulebook",
    )

    with get_session() as session:
        warrior = get_class_by_name(session, "Warrior")
        assert warrior is not None
        warrior_id = warrior.id

    client = TestClient(create_app(debug=False))

    mixed_resp = client.post(
        "/v1/api/characters/calculate",
        json={
            "classes": [
                {"class_id": warrior_id, "level": 1},
                {"class_name": "Warrior", "level": 1},
            ]
        },
    )
    assert mixed_resp.status_code == 200
    mixed = mixed_resp.json()

    single_resp = client.post(
        "/v1/api/characters/calculate",
        json={"classes": [{"class_id": warrior_id, "level": 2}]},
    )
    assert single_resp.status_code == 200
    single = single_resp.json()

    # Duplicate Warrior entries must merge into a single level-2 Warrior class
    assert len(mixed["classes"]) == 1
    assert mixed["classes"][0]["class_id"] == warrior_id
    assert mixed["classes"][0]["class_name"] == "Warrior"
    assert mixed["classes"][0]["level"] == 2
    assert mixed["talents"]["slots_total"] == 1
    assert mixed["technicks"]["class_bonus_slots_total"] == 1
    assert mixed["talents"]["slots_total"] == single["talents"]["slots_total"]
    assert (
        mixed["technicks"]["class_bonus_slots_total"]
        == single["technicks"]["class_bonus_slots_total"]
    )

    # class_name-only entry should also carry ORM class_id via class_to_rule_dict
    by_name_resp = client.post(
        "/v1/api/characters/calculate",
        json={"classes": [{"class_name": "Warrior", "level": 2}]},
    )
    assert by_name_resp.status_code == 200
    by_name = by_name_resp.json()
    assert len(by_name["classes"]) == 1
    assert by_name["classes"][0]["class_id"] == warrior_id
    assert by_name["talents"]["slots_total"] == 1
    assert by_name["technicks"]["class_bonus_slots_total"] == 1

    # Unused class_to_dict import should no longer be present in characters API module
    assert not hasattr(characters_api, "class_to_dict")


# ---------------------------------------------------------------------------
# Major #8: Backend "whips" parity in character_logic.py and effects_engine.py
# ---------------------------------------------------------------------------


def test_equipped_whip_is_recognized_as_weapon_and_blocks_brawler_unarmed_bonus() -> None:
    base_payload = {
        "level": 1,
        "attribute_method": "manual",
        "base_attributes": {
            "str": 14,
            "vit": 12,
            "agi": 14,
            "int": 10,
            "mnd": 10,
            "chr": 10,
        },
        "character_technicks": ["Brawler I"],
    }

    unarmed_sheet = calculate_character_sheet(base_payload)
    whip_sheet = calculate_character_sheet(
        {
            **base_payload,
            "equipment": [
                {
                    "id": 101,
                    "name": "Queen's Whip",
                    "category": "Whips",
                    "size": "Medium",
                    "damage": "2d6",
                    "cost": "400",
                    "availability": "Common",
                    "quantity": 1,
                    "equipped": True,
                }
            ],
        }
    )

    assert [w["name"] for w in whip_sheet["equipment"]["equipped_weapons"]] == [
        "Queen's Whip"
    ]
    # Unarmed with Brawler I gets +1 Ref (10 + 1 level + 2 Agi + 1 Brawler = 14);
    # wielding a whip is NOT unarmed so Reflex must remain 13.
    assert unarmed_sheet["stats"]["defences"]["ref"] == 14
    assert whip_sheet["stats"]["defences"]["ref"] == 13
    assert any(
        eff.get("active") and "unarmed" in str(eff.get("label") or "").lower()
        for eff in unarmed_sheet["effects"]
    )
    assert not any(
        eff.get("active") and "unarmed" in str(eff.get("label") or "").lower()
        for eff in whip_sheet["effects"]
    )


def test_equipped_whip_bonuses_are_weapon_scoped_and_do_not_leak_to_paired_weapon() -> None:
    queens_whip = {
        "id": 201,
        "name": "Queen's Whip",
        "category": "Whips",
        "size": "Medium",
        "damage": "2d6",
        "effect": "+2 bonus to melee attack rolls and +2 bonus to melee damage rolls.",
        "cost": "1000",
        "availability": "Uncommon",
        "quantity": 1,
        "equipped": True,
    }
    iron_sword = {
        "id": 202,
        "name": "Iron Sword",
        "category": "Swords",
        "size": "Medium",
        "damage": "2d6",
        "cost": "150",
        "availability": "Common",
        "quantity": 1,
        "equipped": True,
    }

    sheet = calculate_character_sheet(
        {
            "level": 1,
            "attribute_method": "manual",
            "base_attributes": {
                "str": 14,
                "vit": 10,
                "agi": 10,
                "int": 10,
                "mnd": 10,
                "chr": 10,
            },
            "allow_uncommon_gear": True,
            "equipment": [queens_whip, iron_sword],
        }
    )

    whip_effects = [
        eff
        for eff in sheet["effects"]
        if eff["source_type"] == "equipage" and eff["source_name"] == "Queen's Whip"
    ]
    assert len(whip_effects) >= 2
    assert all(eff["weapon_scoped"] is True for eff in whip_effects)

    whip_summary = get_weapon_attack_summary(queens_whip, sheet)
    sword_summary = get_weapon_attack_summary(iron_sword, sheet)

    # Str 14 (+2 mod), level 1, untrained (0):
    # Iron Sword gets +2 attack / +2 damage (no leak from Queen's Whip).
    # Queen's Whip gets +4 attack / +4 damage (+2 Str + 2 weapon bonus).
    assert sword_summary["attack_mod"] == 2
    assert sword_summary["damage_mod"] == 2
    assert sword_summary["effect_attack_bonus"] == 0
    assert sword_summary["effect_damage_bonus"] == 0
    assert whip_summary["attack_mod"] == 4
    assert whip_summary["damage_mod"] == 4
    assert whip_summary["effect_attack_bonus"] == 2
    assert whip_summary["effect_damage_bonus"] == 2


# ---------------------------------------------------------------------------
# Major #9: _PREFIX_FALLBACK_TYPES restricted to skills and technicks
# ---------------------------------------------------------------------------


def test_compendium_item_disables_prefix_fallback_for_non_parameterized_types() -> None:
    configure_database("sqlite://")
    init_db()
    book = populate_database(
        {
            "skills": [
                {
                    "name": "Acrobatics",
                    "attribute": "Agi",
                    "trained_only": False,
                    "armour_check_penalty": True,
                    "classes": [],
                    "description": "Balance and tumble.",
                    "actions": [],
                    "additional": "",
                    "time": "",
                    "retry": "",
                },
                {
                    "name": "1-Handed",
                    "attribute": "Str",
                    "trained_only": False,
                    "armour_check_penalty": False,
                    "classes": [],
                    "description": "Fight with one-handed weapons.",
                    "actions": [],
                    "additional": "",
                    "time": "",
                    "retry": "",
                },
                {
                    "name": "Lore",
                    "attribute": "Int",
                    "trained_only": True,
                    "armour_check_penalty": False,
                    "classes": [],
                    "description": "Recall specialized knowledge.",
                    "actions": [],
                    "additional": "",
                    "time": "",
                    "retry": "",
                },
            ],
            "technicks": [
                {
                    "name": "Weapon Proficiency",
                    "description": "Wield a weapon group without penalty.",
                    "prerequisites": [],
                    "special": "",
                }
            ],
            "magick": {
                "schools": [
                    {"name": "Black Magick", "description": "Elemental destruction."}
                ],
                "spells": [
                    {
                        "name": "Fire",
                        "school": "Black Magick",
                        "mp_cost": 4,
                        "description": "Launch a basic gout of flame.",
                        "time": "Primary Action",
                        "target": "One creature",
                    }
                ],
                "high_arcana": [
                    {
                        "name": "Extend",
                        "description": "Double a spell's duration.",
                    }
                ],
            },
            "performances": [
                {
                    "name": "March",
                    "description": "Bolster allies' movement.",
                    "check": "Make a Perform check.",
                    "dc_effects": [],
                    "special": "",
                }
            ],
            "equipage": [
                {
                    "name": "Fire Bolt",
                    "category": "Black Magick Scrolls",
                    "cost": "250",
                    "effect": "Learn Fire Bolt.",
                    "description": "Learn Fire Bolt.",
                    "availability": "Common",
                }
            ],
        },
        source_name="Core Rulebook",
    )

    client = TestClient(create_app(debug=False))

    # Missing entries in magick/performances/high_arcana/magick_schools must 404
    assert client.get("/v1/api/compendium/magick/fire-storm").status_code == 404
    assert (
        client.get("/v1/api/compendium/performances/march-of-the-valkyries").status_code
        == 404
    )
    assert client.get("/v1/api/compendium/high_arcana/extend-reality").status_code == 404
    assert (
        client.get("/v1/api/compendium/magick_schools/black-magick-forbidden").status_code
        == 404
    )

    # Exact entries still resolve cleanly
    assert client.get("/v1/api/compendium/magick/fire").json()["item"]["name"] == "Fire"
    assert (
        client.get("/v1/api/compendium/performances/march").json()["item"]["name"]
        == "March"
    )
    assert (
        client.get("/v1/api/compendium/high_arcana/extend").json()["item"]["name"]
        == "Extend"
    )
    assert (
        client.get("/v1/api/compendium/magick_schools/black-magick").json()["item"][
            "name"
        ]
        == "Black Magick"
    )

    # Scroll referencing missing spell "Fire Bolt" must NOT falsely link to "Fire"
    with get_session() as session:
        scroll = get_equipage_by_name(
            session, "Fire Bolt", source_id=book.uuid, category="Black Magick Scrolls"
        )
        assert scroll is not None
        scroll_detail = get_compendium_item_detail(session, "equipage", str(scroll.id))
        assert scroll_detail is not None
        assert "linked_entry" not in scroll_detail

        # Parameterized skills & technicks STILL use prefix fallback
        lore_detail = get_compendium_item_detail(session, "skills", "lore-terrestrial")
        assert lore_detail is not None
        assert lore_detail["item"]["name"] == "Lore"

        wp_detail = get_compendium_item_detail(
            session, "technicks", "weapon-proficiency-knives-staves"
        )
        assert wp_detail is not None
        assert wp_detail["item"]["name"] == "Weapon Proficiency"

        # Critical #1 fix preserved: "1-Handed" resolves to 1-Handed, not skill id=1 ("Acrobatics")
        one_handed = get_compendium_item_detail(session, "skills", "1-Handed")
        assert one_handed is not None
        assert one_handed["item"]["name"] == "1-Handed"


# ---------------------------------------------------------------------------
# Major #10: PDF chapter key pattern alignment and _find_sections dedup
# ---------------------------------------------------------------------------


class _SyntheticPage:
    def __init__(self, text: str) -> None:
        self._text = text

    def get_text(self) -> str:
        return self._text


class _SyntheticDocument:
    def __init__(
        self,
        pages: list[_SyntheticPage],
        toc: list[list[object]],
        name: str = "synthetic.pdf",
    ) -> None:
        self._pages = pages
        self._toc = toc
        self.name = name

    def __iter__(self):
        return iter(self._pages)

    def get_toc(self) -> list[list[object]]:
        return list(self._toc)

    def pages(self, start: int, end: int) -> list[_SyntheticPage]:
        return self._pages[start:end]


def test_ch_dot_and_ch_toc_bookmarks_prevent_duplicate_chapter_extraction() -> None:
    for toc_label in ("Ch. 2: Races", "Ch 2: Races"):
        parser = pdfParserV1.__new__(pdfParserV1)
        parser.doc = _SyntheticDocument(
            [
                _SyntheticPage("Cover"),
                _SyntheticPage(
                    "CHAPTER 2: RACES\n"
                    "Human Racial Traits\n"
                    "Attribute Caps: Str 20\n"
                    "Adaptable: Humans learn quickly."
                ),
                _SyntheticPage("CHAPTER 3: BASE CLASSES\nThe Bard"),
            ],
            toc=[
                [1, toc_label, 2],
                [1, "Ch. 3: Base Classes", 3],
            ],
        )

        section_map = parser.createSectionHashMap()
        assert "chapter 2: races" not in section_map
        assert parser._find_sections(section_map, "races") == [(1, 2)]
        assert [r["name"] for r in parser.parseRaces()] == ["Human"]


def test_unprefixed_toc_with_chapter_headings_deduplicates_ranges() -> None:
    parser = pdfParserV1.__new__(pdfParserV1)
    parser.doc = _SyntheticDocument(
        [
            _SyntheticPage("Cover"),
            _SyntheticPage(
                "CHAPTER 2: RACES\n"
                "Human Racial Traits\n"
                "Attribute Caps: Str 20\n"
                "Adaptable: Humans learn quickly."
            ),
            _SyntheticPage(
                "CHAPTER 3: BASE CLASSES\n"
                "The Bard\nLevel\nClass Features\n1\nTalent\n"
                "Starting Gold\nA bard begins with 750 gold pieces."
            ),
        ],
        toc=[
            [1, "Races", 2],
            [1, "Base Classes", 3],
        ],
    )

    section_map = parser.createSectionHashMap()
    assert parser._find_sections(section_map, "races") == [(1, 2)]
    assert [r["name"] for r in parser.parseRaces()] == ["Human"]
    assert parser._find_sections(section_map, "base classes") == [(2, 3)]
    assert [c["name"] for c in parser.parseClasses()] == ["Bard"]


def test_find_sections_deduplicates_overlapping_ranges_but_keeps_distinct_chapters() -> None:
    parser = pdfParserV1.__new__(pdfParserV1)
    parser.doc = _SyntheticDocument(
        [
            _SyntheticPage("Cover"),
            _SyntheticPage(
                "CHAPTER 2: RACES\n"
                "Human Racial Traits\n"
                "Attribute Caps: Str 20\n"
                "Adaptable: Humans learn quickly."
            ),
            _SyntheticPage("Appendix Index"),
        ],
        toc=[
            [1, "Races", 2],
            [1, "Appendix", 3],
        ],
    )

    # TOC yields ("races", (1, 2)); scanner lacks an Appendix CHAPTER opener so it
    # yields ("chapter 2: races", (1, 3)). Overlap must not cause duplicate extraction.
    section_map = parser.createSectionHashMap()
    assert parser._find_sections(section_map, "races") == [(1, 2)]
    assert [r["name"] for r in parser.parseRaces()] == ["Human"]

    # Distinct adjacent chapters must both be preserved (e.g. NPC Codex + Bestiary)
    monster_map = {
        "chapter 8: npc codex": (4, 5),
        "chapter 9: bestiary": (5, 6),
    }
    assert parser._find_sections(
        monster_map, "allies and adversaries", "npc codex", "bestiary"
    ) == [(4, 5), (5, 6)]
