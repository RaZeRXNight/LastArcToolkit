"""Tests for extraction of Last Arc bardic performance sections."""

import json

import pytest

from lastarctoolkit.dataExtractors.parsers.performanceParser import performanceParser


def test_parser_extracts_performances_dc_tiers_and_special_fields() -> None:
    text = """Learning Performances
Characters who take the Bardic Study technick, may
learn a number of performances.
Performing
When using a performance, you make a perform check.
Performing in Melee
Performing while within a creature’s threatened area
provokes a counterattack.
Beau Capriccio
An elegant tune that grants your allies a stronger
sense of self.
Make a Perform check. Until the start of your next turn,
allies may choose to use your Perform check in place of
their Will Defence.
Jack Tar Chantey
A lively song that inspires your allies to complete the
tasks at hand.
Make a Perform check. The result of the check determines
the effect, if any.
DC 15: Allies gain a +1 bonus to all skill checks, excluding
Weapon skills, Alchemy, Smithing, and Spellcraft checks.
PERFORMANCES
PERFORMANCES
156
DC 20: As DC 15, but the bonus is +2.
Savage Scherzo
A blustering tune, able to cut as deep as any blade.
Make a Perform check. The result of your check
determines the effect, if any.
DC 20: Should your check beat an enemy’s Will Defence,
they take 1d4 unaspected damage. This is a mind effect.
DC 25: As DC 20, except they take 1d6 unaspected damage.
Special: Targets affected by this performance become
immune to this performance until the start of your next
turn. This performance does not end other performances
affecting the creature.
Vagrant's Threnody
A disheartening verse that weakens the enemy’s resolve.
Make a Perform check. Should your check beat an
enemy’s Will Defence, the target suffers a -2 penalty to
all attack rolls and skill checks until the start of your next
turn. This is a mind effect.
157
Performances
"""
    performances = performanceParser(text).parse()

    assert performances == [
        {
            "name": "Beau Capriccio",
            "description": (
                "An elegant tune that grants your allies a stronger "
                "sense of self."
            ),
            "check": (
                "Make a Perform check. Until the start of your next turn, "
                "allies may choose to use your Perform check in place of "
                "their Will Defence."
            ),
            "dc_effects": [],
            "special": "",
        },
        {
            "name": "Jack Tar Chantey",
            "description": (
                "A lively song that inspires your allies to complete the "
                "tasks at hand."
            ),
            "check": (
                "Make a Perform check. The result of the check determines "
                "the effect, if any."
            ),
            "dc_effects": [
                {
                    "dc": 15,
                    "description": (
                        "Allies gain a +1 bonus to all skill checks, excluding "
                        "Weapon skills, Alchemy, Smithing, and Spellcraft checks."
                    ),
                },
                {
                    "dc": 20,
                    "description": "As DC 15, but the bonus is +2.",
                },
            ],
            "special": "",
        },
        {
            "name": "Savage Scherzo",
            "description": (
                "A blustering tune, able to cut as deep as any blade."
            ),
            "check": (
                "Make a Perform check. The result of your check determines "
                "the effect, if any."
            ),
            "dc_effects": [
                {
                    "dc": 20,
                    "description": (
                        "Should your check beat an enemy’s Will Defence, "
                        "they take 1d4 unaspected damage. This is a mind effect."
                    ),
                },
                {
                    "dc": 25,
                    "description": (
                        "As DC 20, except they take 1d6 unaspected damage."
                    ),
                },
            ],
            "special": (
                "Targets affected by this performance become immune to this "
                "performance until the start of your next turn. This "
                "performance does not end other performances affecting the "
                "creature."
            ),
        },
        {
            "name": "Vagrant’s Threnody",
            "description": (
                "A disheartening verse that weakens the enemy’s resolve."
            ),
            "check": (
                "Make a Perform check. Should your check beat an enemy’s "
                "Will Defence, the target suffers a -2 penalty to all attack "
                "rolls and skill checks until the start of your next turn. "
                "This is a mind effect."
            ),
            "dc_effects": [],
            "special": "",
        },
    ]
    assert json.loads(json.dumps(performances)) == performances


def test_parser_requires_text_input() -> None:
    with pytest.raises(TypeError, match="text must be a string"):
        performanceParser(None)  # type: ignore[arg-type]


def test_parser_drops_performances_without_description() -> None:
    performances = performanceParser(
        """Beau Capriccio
        Savage Scherzo
        A blustering tune, able to cut as deep as any blade.
        Make a Perform check.
        """
    ).parse()

    assert [p["name"] for p in performances] == ["Savage Scherzo"]


def test_parser_keeps_flavorless_performance_with_check_and_dc_effects() -> None:
    performances = performanceParser(
        """Beau Capriccio
        Make a Perform check. Allies use your check in place of Will Defence.
        DC 15: Allies gain +1 Will.
        """
    ).parse()

    assert len(performances) == 1
    assert performances[0]["name"] == "Beau Capriccio"
    assert performances[0]["description"] == ""
    assert performances[0]["check"] == (
        "Make a Perform check. Allies use your check in place of Will Defence."
    )
    assert performances[0]["dc_effects"] == [
        {"dc": 15, "description": "Allies gain +1 Will."}
    ]

