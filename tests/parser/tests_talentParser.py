"""Tests for supplemental talent tree parsing, persistence, CLI, and API."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient
from typer.testing import CliRunner

from lastarctoolkit.cli import app as cli_app
from lastarctoolkit.dataExtractors.parsers.talentParser import talentParser
from lastarctoolkit.database import (
    configure_database,
    get_session,
    init_db,
    populate_database,
)
from lastarctoolkit.database.query import (
    get_classes,
    get_supplemental_talent_trees_for_class,
    get_supplemental_talents,
    supplemental_talent_tree_to_dict,
)
from lastarctoolkit.web.backend.app import create_app


_SAMPLE_AG_BASE_TALENTS = """
BASE CLASSES
Some of the base classes from the Rules Cyclopedia have received new talent trees.
New Mage Talents
The following talent tree is intended for use by
the Mage class.
Stargazer Talent Tree
Students of the celestial sphere who harness the
alignment of heavenly bodies.
\t◆Antapex: Higher-level targets only receive a +2 bonus to Fort Defence.
\t◆Synchronicity: Share buffs with compatible star signs.
Prerequisites: Synastry
12
New Rogue Talents
The following talent tree is intended for use by the
Rogue class.
Spy Talent Tree
Masters of subtlety, slipping unseen through crowds.
\t◆Facade: Reduce disguise penalties from -5 to -2.
\t◆Incognito: Spend a minor action to gain total concealment.
Prerequisites: Facade
New Bonus Technicks
In addition to new talent trees, all of the classes have had their bonus technick lists expanded.
Bard
Cooperative, Dynamism
13
"""

_SAMPLE_AG_ADV_TALENTS = """
ADVANCED CLASSES
14
New Dragoon Talents
The following talent tree is intended for use by the
Dragoon advanced class.
Holy Dragoon Talent Tree
Gallant knights of the Ecclesian Order.
\t◆Drakengard I: Rush to the aid of an ally within 4 squares.
Prerequisites: Shield Ally, Shield Proficiency
\t◆Respair: Your faith carries you through the darkest of times.
Prerequisites: Arcane Study, Knight’s Orison, Trained
in Spellcraft
\t◆Safeguard: Cover your ally's retreat.
Prerequisites: Drakengard\xa0I, Shield\xa0Ally,
Shield Proficiency
Adv. Classes
(Asatar Art)
17
New Advanced Classes
Aeronaut
Elite airship pilots.
"""


def test_talent_parser_extracts_base_and_advanced_supplemental_trees() -> None:
    """Supplemental trees parse cleanly, strip furniture, and stop at bonus technicks / new classes."""

    base_trees = talentParser(_SAMPLE_AG_BASE_TALENTS, default_class_tier="base").parse()
    assert [t["name"] for t in base_trees] == ["Stargazer", "Spy"]
    assert base_trees[0]["target_class"] == "Mage"
    assert base_trees[0]["target_class_tier"] == "base"
    assert [tal["name"] for tal in base_trees[0]["talents"]] == [
        "Antapex",
        "Synchronicity",
    ]
    assert base_trees[0]["talents"][1]["prerequisites"] == ["Synastry"]
    assert base_trees[1]["target_class"] == "Rogue"
    assert base_trees[1]["talents"][1]["prerequisites"] == ["Facade"]

    adv_trees = talentParser(_SAMPLE_AG_ADV_TALENTS, default_class_tier="advanced").parse()
    assert len(adv_trees) == 1
    holy_dragoon = adv_trees[0]
    assert holy_dragoon["name"] == "Holy Dragoon"
    assert holy_dragoon["target_class"] == "Dragoon"
    assert holy_dragoon["target_class_tier"] == "advanced"
    assert [tal["name"] for tal in holy_dragoon["talents"]] == [
        "Drakengard I",
        "Respair",
        "Safeguard",
    ]
    assert holy_dragoon["talents"][1]["prerequisites"] == [
        "Arcane Study",
        "Knight’s Orison",
        "Trained in Spellcraft",
    ]
    assert holy_dragoon["talents"][2]["prerequisites"] == [
        "Drakengard I",
        "Shield Ally",
        "Shield Proficiency",
    ]
    assert "Adv. Classes" not in holy_dragoon["talents"][2]["description"]
    assert "(Asatar Art)" not in holy_dragoon["talents"][2]["description"]


def test_talent_parser_returns_empty_for_core_class_trees() -> None:
    """Standard class-embedded talent trees without 'New <Class> Talents' are ignored."""

    core_text = """
The Bard
Level
Class Features
1
Talent
Academic Talent Tree
Learned scholars.
◆Educated: Roll Lore untrained.
"""
    assert talentParser(core_text).parse() == []


def test_supplemental_talents_db_cli_and_api_round_trip() -> None:
    """Supplemental talent trees persist without creating stub BaseClass rows and query via CLI/API."""

    test_engine = configure_database("sqlite://")
    init_db(test_engine)

    parsed_trees = [
        *talentParser(_SAMPLE_AG_BASE_TALENTS, default_class_tier="base").parse(),
        *talentParser(_SAMPLE_AG_ADV_TALENTS, default_class_tier="advanced").parse(),
    ]
    book = populate_database(
        {"supplemental_talents": parsed_trees},
        source_name="Atlas and Gazetteer",
    )

    with get_session() as session:
        # Must NOT pollute base_classes with stub rows
        assert get_classes(session, source_id=book.uuid) == []

        all_trees = get_supplemental_talents(session, source_id=book.uuid)
        assert [t.name for t in all_trees] == ["Stargazer", "Spy", "Holy Dragoon"]
        assert supplemental_talent_tree_to_dict(all_trees[0]) == parsed_trees[0]

        mage_trees = get_supplemental_talent_trees_for_class(
            session, "mage", source_id=book.uuid
        )
        assert [t.name for t in mage_trees] == ["Stargazer"]
        holy_id = all_trees[2].id

    # CLI query
    runner = CliRunner()
    cli_res = runner.invoke(
        cli_app,
        [
            "query",
            "talents",
            "--target-class",
            "Dragoon",
            "--target-class-tier",
            "advanced",
            "--json",
        ],
    )
    assert cli_res.exit_code == 0, cli_res.output
    cli_payload = json.loads(cli_res.output)
    assert [t["name"] for t in cli_payload] == ["Holy Dragoon"]

    # FastAPI query + detail endpoints
    client = TestClient(create_app())
    api_list = client.get(
        "/v1/api/query",
        params={"type": "talents", "target_class_tier": "base", "sort_by": "name"},
    )
    assert api_list.status_code == 200
    body = api_list.json()
    assert body["type"] == "talents"
    assert [item["name"] for item in body["results"]] == ["Spy", "Stargazer"]

    api_detail = client.get(f"/v1/api/compendium/talents/{holy_id}")
    assert api_detail.status_code == 200
    detail = api_detail.json()
    assert detail["type"] == "talents"
    assert detail["item"]["name"] == "Holy Dragoon"
    assert detail["item"]["target_class"] == "Dragoon"
    assert len(detail["item"]["talents"]) == 3
