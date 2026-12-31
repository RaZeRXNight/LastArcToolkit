"""Tests for Last Arc advanced-class extraction, persistence, and API queries."""

from __future__ import annotations

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import text

from lastarctoolkit.dataExtractors.parsers.advancedClassParser import (
    advancedClassParser,
)
from lastarctoolkit.database import (
    configure_database,
    get_session,
    init_db,
    populate_database,
)
from lastarctoolkit.database.query.character import get_character_builder_options
from lastarctoolkit.database.query.class_ import class_to_dict, get_classes
from lastarctoolkit.web.backend.app import create_app


ARCHMAGE_TEXT = """Masters of the arcane arts, archmages are the sole authority on magick.
Archmage
Requirements
To qualify to become an archmage, a character must fulfil
the following criteria.
Minimum Character Level: 7th
Trained Skills: Lore (arcane), Spellcraft
Technicks: Arcane Study, Combat Casting
Talents: Any two talents from the Arcanist talent tree,
Elementalist talent tree, or the Illusionist talent tree.
The Archmage
Level
Class Features
1
Defence Bonuses, Surecast, Talent
2
Arcane Acumen 1
3
Talent
4
Arcane Acumen 2
5
Talent
6
Arcane Acumen 3, High Arcana
7
High Arcana, Talent
8
Arcane Acumen 4, High Arcana
9
High Arcana, Talent
10
Arcane Acumen 5, High Arcana
Hit Points
Archmages gain HP equal to 5+Vit modifier at each level.
Mana Points
Archmages gain MP equal to 4+Mnd modifier at each level.
Defence Bonuses
At 1st level, archmages gain a +2 bonus to their Ref Defence and a +4 bonus to their Will Defence.
Class Features
The archmage gains the following class features as they level.
Surecast
Cast defensively as an all-out action with no penalty.
Arcane Acumen
Recover MP equal to half class level on elemental damage.
High Arcana
Learn a High Arcana at 6th level and every level thereafter.
Talents
Archmages may select talents from the Arcanist talent tree, Elementalist talent tree, Illusionist talent tree, as well as the following talent tree.
Thaumaturge Talent Tree
Apex arcanists of Val'daera.
◆ Addle: Failed spells lower target defences by 5 against your next spell.
◆ Dual Cast I: Cast two spells as an all-out action at -5.
◆ Dual Cast II: Reduces Dual Cast penalty to -2.
Prerequisites: Dual Cast I
"""


ATLAS_MULTIPAGE_TEXT = (
    """New Archmage Talents
Sorcerer Talent Tree
◆ Arcane Surge: Supplemental talent before New Advanced Classes.
20
Adv. Classes
\f
New Advanced Classes
Advanced Classes
Advanced Class
Description
Magnate
Powerful merchant lord.
22
\f
From the bustling bazaars come the Magnates.
Magnate
Requirements
To qualify to become a Magnate, a character must fulfill the following criteria.
Minimum Character Level: 7th
Trained Skills: Persuasion.
Technicks: Skill Focus (persuasion)
Talents: Skilled Negotiator, and at least one other talent from the Mediator Talent Tree.
Special: Must own a chartered trade house.
The Magnate
Level
Class Features
1
Death and Taxes 1, Defence Bonus, Salesman, Talent
2
Moneybags 2,000gp
3
Moneybags 3,000gp, Talent
4
Moneybags 4,000gp
5
Moneybags 5,000gp, Talent
6
Death and Taxes 2, Moneybags 6,000gp
7
Moneybags 7,000gp, Talent
8
Moneybags 8,000gp
31
Adv. Classes
\f
9
Moneybags 9,000gp, Talent
10
Moneybags
10,000gp
Hit Points
Magnates gain HP equal to 5+Vit modifier at each level.
Mana Points
Magnates gain MP equal to 2+Mnd modifier at each level.
Defences Bonuses
At 1st level, Magnates gain +4 Ref and +2 Will.
Class Features
The Magnate gains the following class features as they level.
Death and Taxes
Gain GP when foes fall.
Salesman
Haggle by 50%.
Moneybags
Gain 1,000 x class level GP each level.
Talents
Magnate may select talents from the Mediator talent tree, as well as the following talent tree.
Profiteer Talent Tree
Savvy merchants turning conflict into profit.
◆ Payoff: Spend gold to pacify foes.
◆ Pay to Win: Spend up to 1000gp to deal up to 10d6 damage.
Prerequisites: Payoff
(Magnate Art)
Mercenaries
Mercenaries require GP per day.
32
\f
Known the world over for their songs, troubadours inspire allies.
Troubador
Requirements
To qualify to become a troubadour, a character must fulfil the following criteria.
Minimum Character Level: 7th
Trained Skills: Perform (instrument)
Technicks: Armour, Proficiency (heavy), Bardic Study
Talents: Any one talent from the Minstrel talent tree.
The Troubador
Level
Class Features
1
Defence Bonuses, Talent, Virtuoso
2
Talent
Hit Points
Troubadours gain HP equal to 5+Vit modifier at each level.
Mana Points
Troubadours gain MP equal to 2+Mnd modifier at each level.
Defence Bonuses
At 1st level, troubadours gain +4 Ref and +2 Will.
Class Features
The troubadour gains the following class feature.
Virtuoso
Suffer only a single -5 penalty when performing defensively.
Talents
Troubadours can select talents from the Academic talent tree, Minstrel talent tree, and the following talent tree.
Balladeer Talent Tree
Accomplished musicians.
◆ Battle Voice: Ignore penalties once per encounter.
A Fall from Grace
Optional lore sidebar.
213
Adv. Classes
"""
)


def test_advanced_class_parser_extracts_full_record() -> None:
    classes = advancedClassParser(ARCHMAGE_TEXT).parse()

    assert len(classes) == 1
    archmage = classes[0]
    assert archmage["name"] == "Archmage"
    assert archmage["class_tier"] == "advanced"
    assert (
        archmage["description"]
        == "Masters of the arcane arts, archmages are the sole authority on magick."
    )
    assert archmage["requirements"] == {
        "min_level": 7,
        "trained_skills": ["Lore (arcane)", "Spellcraft"],
        "technicks": ["Arcane Study", "Combat Casting"],
        "talents": (
            "Any two talents from the Arcanist talent tree, "
            "Elementalist talent tree, or the Illusionist talent tree."
        ),
        "special": [],
        "raw": [
            "Minimum Character Level: 7th",
            "Trained Skills: Lore (arcane), Spellcraft",
            "Technicks: Arcane Study, Combat Casting",
            (
                "Talents: Any two talents from the Arcanist talent tree, "
                "Elementalist talent tree, or the Illusionist talent tree."
            ),
        ],
    }
    assert [row["level"] for row in archmage["progression"]] == list(range(1, 11))
    assert archmage["progression"][0]["features"] == [
        "Defence Bonuses",
        "Surecast",
        "Talent",
    ]
    assert archmage["hit_points"] == "Archmages gain HP equal to 5+Vit modifier at each level."
    assert archmage["mana_points"] == "Archmages gain MP equal to 4+Mnd modifier at each level."
    assert [f["name"] for f in archmage["class_features"]] == [
        "Surecast",
        "Arcane Acumen",
        "High Arcana",
    ]
    assert archmage["available_talent_trees"] == [
        "Arcanist",
        "Elementalist",
        "Illusionist",
    ]
    assert len(archmage["talent_trees"]) == 1
    assert archmage["talent_trees"][0]["name"] == "Thaumaturge"
    assert [t["name"] for t in archmage["talent_trees"][0]["talents"]] == [
        "Addle",
        "Dual Cast I",
        "Dual Cast II",
    ]
    assert archmage["talent_trees"][0]["talents"][2]["prerequisites"] == ["Dual Cast I"]


def test_advanced_class_parser_handles_multipage_atlas_layout_and_edge_cases() -> None:
    classes = advancedClassParser(ATLAS_MULTIPAGE_TEXT).parse()

    assert [c["name"] for c in classes] == ["Magnate", "Troubadour"]

    magnate = classes[0]
    assert [row["level"] for row in magnate["progression"]] == list(range(1, 11))
    assert magnate["progression"][1]["features"] == ["Moneybags 2,000gp"]
    assert magnate["progression"][9]["features"] == ["Moneybags 10,000gp"]
    assert magnate["defence_bonuses"] == "At 1st level, Magnates gain +4 Ref and +2 Will."
    assert magnate["requirements"]["special"] == [
        {"name": "Special", "description": "Must own a chartered trade house."}
    ]
    assert magnate["available_talent_trees"] == ["Mediator"]
    assert [t["name"] for t in magnate["talent_trees"][0]["talents"]] == [
        "Payoff",
        "Pay to Win",
    ]
    assert magnate["extra_sections"] == [
        {"title": "Mercenaries", "content": "Mercenaries require GP per day."}
    ]

    troubadour = classes[1]
    assert troubadour["requirements"]["technicks"] == [
        "Armour Proficiency (heavy)",
        "Bardic Study",
    ]
    assert troubadour["extra_sections"] == [
        {"title": "A Fall from Grace", "content": "Optional lore sidebar."}
    ]


def test_advanced_class_parser_requires_string() -> None:
    with pytest.raises(TypeError, match="text must be a string"):
        advancedClassParser(None)  # type: ignore[arg-type]


def test_advanced_classes_persist_filter_and_isolate_builder_starting_classes() -> None:
    configure_database("sqlite://")
    init_db(force=True)

    archmage = advancedClassParser(ARCHMAGE_TEXT).parse()[0]
    base_mage = {
        "name": "Mage",
        "description": "Arcane base class.",
        "progression": [{"level": 1, "features": ["Talent"]}],
        "class_skills": {"trained": "4+Int modifier", "skills": ["Spellcraft"]},
        "hit_points": "18+Vit",
        "mana_points": "12+Mnd",
        "defence_bonuses": "+2 Will",
        "initiative": "1d8",
        "starting_technicks": ["Arcane Study"],
        "talent_trees": [],
        "bonus_technicks": [],
        "starting_gold": "500 gold pieces.",
    }

    populate_database(
        {
            "classes": [base_mage],
            "advanced_classes": [archmage],
        },
        source_name="Rules Cyclopedia",
    )

    with get_session() as session:
        all_classes = get_classes(session)
        assert [c.name for c in all_classes] == ["Mage", "Archmage"]

        adv_only = get_classes(session, class_tier="advanced")
        assert [c.name for c in adv_only] == ["Archmage"]
        serialized_adv = class_to_dict(adv_only[0])
        assert serialized_adv["class_tier"] == "advanced"
        assert serialized_adv["requirements"]["min_level"] == 7
        assert [f["name"] for f in serialized_adv["class_features"]] == [
            "Surecast",
            "Arcane Acumen",
            "High Arcana",
        ]
        assert serialized_adv["available_talent_trees"] == [
            "Arcanist",
            "Elementalist",
            "Illusionist",
        ]

        base_only = get_classes(session, class_tier="base")
        assert [c.name for c in base_only] == ["Mage"]
        assert "class_tier" not in class_to_dict(base_only[0])

        # Character builder class options include both base and advanced classes (base first)
        opts = get_character_builder_options(session, sections=("classes",))
        assert [c["name"] for c in opts["classes"]] == ["Mage", "Archmage"]
        assert opts["classes"][0]["class_tier"] == "base"
        assert opts["classes"][1]["class_tier"] == "advanced"
        assert opts["classes"][1]["rules"]["max_level"] == 10

    app = create_app()
    client = TestClient(app)
    res = client.get("/v1/api/query", params={"type": "classes", "class_tier": "advanced"})
    assert res.status_code == 200
    payload = res.json()
    assert payload["count"] == 1
    assert payload["results"][0]["name"] == "Archmage"
    assert payload["results"][0]["class_tier"] == "advanced"


def test_schema_upgrade_adds_advanced_class_columns_to_legacy_table() -> None:
    eng = configure_database("sqlite://")
    with eng.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE base_classes (
                    id INTEGER PRIMARY KEY,
                    source_id VARCHAR(36) NOT NULL,
                    name VARCHAR(255) NOT NULL,
                    description TEXT,
                    hit_points TEXT,
                    mana_points TEXT,
                    defence_bonuses TEXT,
                    initiative TEXT,
                    starting_gold TEXT
                )
                """
            )
        )
    init_db(eng, force=True)
    with eng.connect() as conn:
        cols = {
            row[1]
            for row in conn.execute(text("PRAGMA table_info(base_classes)")).fetchall()
        }
    assert {
        "class_tier",
        "requirements",
        "class_features",
        "available_talent_trees",
        "extra_sections",
    }.issubset(cols)
