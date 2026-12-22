"""Tests for extraction of Last Arc technick sections."""

import json

import pytest

from lastarctoolkit.dataExtractors.parsers.technickParser import technickParser


def test_parser_extracts_technicks_wrapped_prerequisites_and_special_fields() -> None:
    text = """Selecting Technicks
Characters gain a technick at their first character level.
Prerequisites
Many technicks have listed prerequisites.
Technick Descriptions
Technick Name
A concise description of the mechanical benefits.
Prerequisites: Minimum attributes, skill requirements.
Special: Additional information unique to the technick.
Acrobatic Strike
You gain a +2 bonus to any melee attacks made against a
target that you successfully juked past in the current turn.
Prerequisites: Trained in Acrobatics
TECHNICKS
78
Dual Wield III
Take no penalty when attacking with 2 weapons.
Prerequisites: Agility 19, Character Level 11, Dual\xa0Wield
I, Dual Wield II
80
Mighty Strikes
On your turn, before making an attack roll, you may
choose to take up to a -1 penalty on all melee attacks.
Special: If you attack with a two-handed weapon, you
instead add twice the number subtracted.
Prerequisites: Strength 13
81
Technicks
Weapon Proficiency
Select one weapon group. You ignore the -5 penalty on
skill checks made with weapons of that group.
Special: You may take this technick more than once, each
time selecting a different weapon group.
"""
    technicks = technickParser(text).parse()

    assert technicks == [
        {
            "name": "Acrobatic Strike",
            "description": (
                "You gain a +2 bonus to any melee attacks made against a "
                "target that you successfully juked past in the current turn."
            ),
            "prerequisites": ["Trained in Acrobatics"],
            "special": "",
        },
        {
            "name": "Dual Wield III",
            "description": "Take no penalty when attacking with 2 weapons.",
            "prerequisites": [
                "Agility 19",
                "Character Level 11",
                "Dual Wield I",
                "Dual Wield II",
            ],
            "special": "",
        },
        {
            "name": "Mighty Strikes",
            "description": (
                "On your turn, before making an attack roll, you may "
                "choose to take up to a -1 penalty on all melee attacks."
            ),
            "prerequisites": ["Strength 13"],
            "special": (
                "If you attack with a two-handed weapon, you instead add "
                "twice the number subtracted."
            ),
        },
        {
            "name": "Weapon Proficiency",
            "description": (
                "Select one weapon group. You ignore the -5 penalty on "
                "skill checks made with weapons of that group."
            ),
            "prerequisites": [],
            "special": (
                "You may take this technick more than once, each time "
                "selecting a different weapon group."
            ),
        },
    ]
    assert json.loads(json.dumps(technicks)) == technicks


def test_parser_requires_text_input() -> None:
    with pytest.raises(TypeError, match="text must be a string"):
        technickParser(None)  # type: ignore[arg-type]


def test_parser_keeps_comma_separated_parenthetical_prerequisites_intact() -> None:
    technicks = technickParser(
        """Weapon Proficiency
        Choose a weapon group in which to specialise.
        Prerequisites: Weapon Proficiency (knives, staves), Agility 13
        """
    ).parse()

    assert technicks == [
        {
            "name": "Weapon Proficiency",
            "description": "Choose a weapon group in which to specialise.",
            "prerequisites": [
                "Weapon Proficiency (knives, staves)",
                "Agility 13",
            ],
            "special": "",
        }
    ]


def test_parser_extracts_gazetteer_technicks() -> None:
    technicks = technickParser(
        """Chapter 4:
        Technicks
        New Technick Descriptions
        Burnout
        Move twice your base speed in a single secondary action.
        Prerequisites: Trained in Athletics
        No-nonsense
        Gain a +5 bonus to Will Defence.
        Prerequisites: Trained in Perception
        """
    ).parse()

    assert technicks == [
        {
            "name": "Burnout",
            "description": "Move twice your base speed in a single secondary action.",
            "prerequisites": ["Trained in Athletics"],
            "special": "",
        },
        {
            "name": "No-nonsense",
            "description": "Gain a +5 bonus to Will Defence.",
            "prerequisites": ["Trained in Perception"],
            "special": "",
        },
    ]


def test_parser_drops_technicks_without_description() -> None:
    technicks = technickParser(
        """Acrobatic Strike
        Prerequisites: Trained in Acrobatics
        Burnout
        Move twice your base speed in a single secondary action.
        """
    ).parse()

    assert [t["name"] for t in technicks] == ["Burnout"]


def test_parser_does_not_split_wrapped_prerequisite_matching_technick_name() -> None:
    technicks = technickParser(
        """Whirlwind Attack
        Strike every enemy within reach.
        Prerequisites: Strength 15, Power Attack,
        Cleave
        Burnout
        Move twice your base speed in a single secondary action.
        """
    ).parse()

    assert technicks == [
        {
            "name": "Whirlwind Attack",
            "description": "Strike every enemy within reach.",
            "prerequisites": ["Strength 15", "Power Attack", "Cleave"],
            "special": "",
        },
        {
            "name": "Burnout",
            "description": "Move twice your base speed in a single secondary action.",
            "prerequisites": [],
            "special": "",
        },
    ]

