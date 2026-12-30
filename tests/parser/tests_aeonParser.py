"""Tests for Aeon (Primal) & Special Summon parsing, DB, CLI, and API."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient
from typer.testing import CliRunner

from lastarctoolkit.cli import app as cli_app
from lastarctoolkit.dataExtractors.parsers.aeonParser import aeonParser
from lastarctoolkit.database import (
    configure_database,
    get_session,
    init_db,
    populate_database,
)
from lastarctoolkit.database.query import (
    aeon_to_dict,
    get_aeon_by_name,
    get_aeons,
)
from lastarctoolkit.web.backend.app import create_app


_SAMPLE_AEONS_TEXT = """
Primals
Primal
Description
Affinity
Sirius
Primal of fire and forge.
Fire
Idols
Idol
Aeon
Availability
Idol of Flames
Sirius
Uncommon
218\fSirius (The Raging Flame)
S
irius—primal of fire, forge, and war.
Speed
Sirius has a speed of 8 squares (hover).
Size
Sirius is large, occupying a 2x2 square area and has a reach of 2 squares.
220\fImmolator
Sirius has immunity to fire damage, but weakness to cold damage.
Spells
\t◆At 1st level, Sirius knows Ember and Scorching Strike.
\t◆At 2nd level, Sirius learns Flamethrower.
Technicks
At 1st level, Sirius has the Arcane Study and Skill Focus (spellcraft) technicks.
Sirius
Summoner
Level
HP
MP
Attack
Damage
Ref
Defence
\t◆At 3rd level, Sirius gains the Defence Up technick.
Pyroclasm (Ultimate)
As an all-out action, Sirius deals 6d6 + (summoner's class level) fire damage. Sirius is immediately unsummoned afterwards.
Fort
Defence
Will
Defence
DR
Skills
1
105
63
+22
2d12+12 (B)
23/16*
27
23
5
Perception +14, Spellcraft +19, Unarmed +12
2
120
72
+23
2d12+13 (B)
24/17*
28
24
10
Perception +15, Spellcraft
*Flat-footed
+20, Unarmed +13
221\fSpecial Summons
Nyx (Scholar of Elenia)
F
ew there are who brave the barrier between worlds.
Speed
Nyx has a speed of 6 squares and a fly speed of 8 squares.
Size and Type
Nyx is a legendary medium infernal, occupying 1 square.
Stay Sexy
Any ally within 6 squares heals HP.
Technicks
\t◆At 2nd level, Nyx has the Weapon Proficiency (staves) technick.
Never Give Up! (Ultimate)
Nyx heals all allies. Nyx is immediately unsummoned after this.
Nyx
Companion
Level
HP
MP
Attack
Damage
Ref
Defence
Fort
Def.
Will
Def.
DR
Skills
2
14
18
+12
2d10+8 (S)
17/12*
14
18
-
Perception +12, Spellcraft+17, Unarmed +7
*While flat-footed.
73\fToast (Emerald Jelly of Ebon Rule)
A
squelch and a splat of gelatinous flesh herald this ally.
Speed
Toast has a speed of 6 squares.
Size and Type
Toast is a legendary tiny elemental, occupying 1 square.
Slime Slap
When Toast attacks an enemy threatening an ally, deal +1 die.
The Oracle Chain
This crystal locket summons Toast once per day. There is a 13% chance Nyx is summoned instead.
Availability: Legendary; Bulk 1/10
Technicks
\t◆At 2nd level, Toast has the Agile Manoeuvres technick.
Go Boom (Ultimate)
Toast explodes in holy light. Toast is immediately unsummoned afterwards.
Toast
Companion
Level
HP
MP
Attack
Damage
Ref
Defence
Fort
Def.
Will
Def.
DR
Skills
2
10
12
Slam +10
1d2 (B)
18/14*
12
15
-
Perception +9, Perform (dance) +9, Unarmed +10
*While flat-footed.
75
"""


def test_aeon_parser_extracts_primals_and_special_summons() -> None:
    """aeonParser parses Primals, Special Summons, drop caps, tables, and shared relics."""

    aeons = aeonParser(_SAMPLE_AEONS_TEXT).parse()
    assert [a["name"] for a in aeons] == ["Sirius", "Nyx", "Toast"]

    sirius = aeons[0]
    assert sirius["title"] == "The Raging Flame"
    assert sirius["category"] == "primal"
    assert sirius["affinity"] == "Fire"
    assert sirius["idol_name"] == "Idol of Flames"
    assert sirius["idol_availability"] == "Uncommon"
    assert sirius["description"].startswith("Sirius—primal of fire")
    assert sirius["spells"] == [
        {
            "level": 1,
            "spells": ["Ember", "Scorching Strike"],
            "text": "At 1st level, Sirius knows Ember and Scorching Strike.",
        },
        {
            "level": 2,
            "spells": ["Flamethrower"],
            "text": "At 2nd level, Sirius learns Flamethrower.",
        },
    ]
    assert [t["level"] for t in sirius["technicks"]] == [1, 3]
    assert sirius["technicks"][0]["technicks"] == [
        "Arcane Study",
        "Skill Focus (spellcraft)",
    ]
    assert [(ab["name"], ab["is_ultimate"]) for ab in sirius["abilities"]] == [
        ("Immolator", False),
        ("Pyroclasm", True),
    ]
    assert len(sirius["stat_progression"]) == 2
    assert sirius["stat_progression"][1]["skills"] == (
        "Perception +15, Spellcraft +20, Unarmed +13"
    )
    assert sirius["table_notes"] == ["*Flat-footed"]

    nyx = aeons[1]
    assert nyx["category"] == "special_summon"
    assert nyx["idol_name"] == "The Oracle Chain"
    assert nyx["idol_availability"] == "Legendary"
    assert nyx["stat_progression"][0]["skills"] == (
        "Perception +12, Spellcraft +17, Unarmed +7"
    )

    toast = aeons[2]
    assert toast["category"] == "special_summon"
    assert toast["description"].startswith("A squelch and a splat")
    assert toast["idol_name"] == "The Oracle Chain"
    assert toast["stat_progression"][0]["attack"] == "Slam +10"


def test_aeons_db_cli_and_api_round_trip() -> None:
    """Aeons persist cleanly, round-trip via aeon_to_dict, and query via CLI & FastAPI."""

    test_engine = configure_database("sqlite://")
    init_db(test_engine)

    parsed_aeons = aeonParser(_SAMPLE_AEONS_TEXT).parse()
    book = populate_database({"aeons": parsed_aeons}, source_name="Rules Cyclopedia")

    with get_session() as session:
        all_aeons = get_aeons(session, source_id=book.uuid)
        assert [a.name for a in all_aeons] == ["Sirius", "Nyx", "Toast"]
        assert aeon_to_dict(all_aeons[0]) == parsed_aeons[0]

        sirius = get_aeon_by_name(session, "sirius", source_id=book.uuid)
        assert sirius is not None
        sirius_id = sirius.id

    # CLI query with --affinity and --category
    runner = CliRunner()
    cli_res = runner.invoke(
        cli_app,
        ["query", "aeons", "--affinity", "fire", "--json"],
    )
    assert cli_res.exit_code == 0, cli_res.output
    cli_payload = json.loads(cli_res.output)
    assert [a["name"] for a in cli_payload] == ["Sirius"]

    # FastAPI query + alias ('primals') + detail endpoint
    client = TestClient(create_app())
    api_list = client.get(
        "/v1/api/query",
        params={"type": "primals", "category": "special_summon", "sort_by": "name"},
    )
    assert api_list.status_code == 200
    body = api_list.json()
    assert body["type"] == "aeons"
    assert [item["name"] for item in body["results"]] == ["Nyx", "Toast"]

    api_detail = client.get(f"/v1/api/compendium/aeons/{sirius_id}")
    assert api_detail.status_code == 200
    detail = api_detail.json()
    assert detail["type"] == "aeons"
    assert detail["item"]["name"] == "Sirius"
    assert detail["item"]["idol_name"] == "Idol of Flames"
