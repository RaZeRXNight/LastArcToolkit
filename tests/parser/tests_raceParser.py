"""Tests for extraction of Last Arc racial-trait sections."""

import json

import pytest

from lastarctoolkit.dataExtractors.parsers.raceParser import raceParser


def test_parser_extracts_metadata_traits_and_wrapped_prose() -> None:
    races = raceParser(
        """-Racial Traits-
        Dwarven Racial Traits
        ◆ Attribute Adjustments: +2 Vit, -2 Agi
        ◆ Darkvision: Dwarves can see in darkness up to 60 feet.
        ◆ Hardy: Dwarves are stout and stubborn.
        They receive +1 to all defences.
        """
    ).parse()

    assert races == [
        {
            "name": "Dwarven",
            "metadata": {"attribute_adjustments": "+2 Vit, -2 Agi"},
            "traits": [
                {
                    "name": "Darkvision",
                    "description": "Dwarves can see in darkness up to 60 feet.",
                },
                {
                    "name": "Hardy",
                    "description": (
                        "Dwarves are stout and stubborn. "
                        "They receive +1 to all defences."
                    ),
                },
            ],
        }
    ]


def test_parser_detects_multiple_races_and_preserves_unknown_traits() -> None:
    races = raceParser(
        """Human Racial Traits
        Attribute Caps: Str 20, Agi 20
        Adaptable: Humans learn quickly.

        Elven Racial Traits
        Languages: Common, Elven
        Keen Senses: Elves notice fine details.
        """
    ).parse()

    assert [race["name"] for race in races] == ["Human", "Elven"]
    assert races[0]["metadata"] == {"attribute_caps": "Str 20, Agi 20"}
    assert races[0]["traits"] == [
        {"name": "Adaptable", "description": "Humans learn quickly."}
    ]
    assert races[1]["metadata"] == {"languages": "Common, Elven"}
    assert races[1]["traits"] == [
        {"name": "Keen Senses", "description": "Elves notice fine details."}
    ]
    assert json.loads(json.dumps(races)) == races


def test_parser_requires_text_input() -> None:
    with pytest.raises(TypeError, match="text must be a string"):
        raceParser(None)  # type: ignore[arg-type]


def test_parser_ignores_lore_after_the_final_known_languages_trait() -> None:
    races = raceParser(
        """Dwarven Racial Traits
        Hardy: Dwarves are stout and stubborn.
        Known Languages: Dwarven and Common. Dwarf 19 19 T he dwarves lived
        in the northern holds.
        Chapter 2: Races
        Their ancestors lived in the northern holds.
        Personality: Dwarves are proud.

        Highlander Racial Traits
        Outrider: Highlanders are skilled riders.
        Known Languages: Dwarven and Common. Highland Dwarf 20
        """
    ).parse()

    assert races == [
        {
            "name": "Dwarven",
            "metadata": {},
            "traits": [
                {"name": "Hardy", "description": "Dwarves are stout and stubborn."},
                {"name": "Known Languages", "description": "Dwarven and Common."},
            ],
        },
        {
            "name": "Highlander",
            "metadata": {},
            "traits": [
                {
                    "name": "Outrider",
                    "description": "Highlanders are skilled riders.",
                },
                {"name": "Known Languages", "description": "Dwarven and Common."},
            ],
        },
    ]


def test_parser_preserves_wrapped_metadata_and_normalises_language_label() -> None:
    races = raceParser(
        """Human Racial Traits
        Attribute Adjustments: Add +2 to any one attribute.
        Attribute Caps: Str 20, Agi 20, Vit 20, Int 20,
        Mnd 20, Chr 20
        Speed: Human base speed is 6 squares.
        Skilled: Humans learn quickly.
        Known Language: Common.
        """
    ).parse()

    assert races == [
        {
            "name": "Human",
            "metadata": {
                "attribute_adjustments": "Add +2 to any one attribute.",
                "attribute_caps": (
                    "Str 20, Agi 20, Vit 20, Int 20, Mnd 20, Chr 20"
                ),
                "speed": "Human base speed is 6 squares.",
            },
            "traits": [
                {"name": "Skilled", "description": "Humans learn quickly."},
                {"name": "Known Languages", "description": "Common."},
            ],
        }
    ]


def test_parser_preserves_wrapped_known_languages_and_colons_in_trait_prose() -> None:
    races = raceParser(
        """Dwarven Racial Traits
        Hardy: Dwarves are stout and stubborn.
        They receive the following bonus: +1 to all defences.
        Known Languages: Dwarven and
        Common. Dwarf 19
        Personality: Dwarves are proud.
        """
    ).parse()

    assert races == [
        {
            "name": "Dwarven",
            "metadata": {},
            "traits": [
                {
                    "name": "Hardy",
                    "description": (
                        "Dwarves are stout and stubborn. "
                        "They receive the following bonus: +1 to all defences."
                    ),
                },
                {"name": "Known Languages", "description": "Dwarven and Common."},
            ],
        }
    ]


def test_parser_handles_gazetteer_compact_traits_and_attributes_alias() -> None:
    races = raceParser(
        """Black Goblin Racial Traits
        ◆Black Goblin Traits: +2 Agi, +2 Mnd,
        -2\xa0Str; Darkvision
        ◆Attribute Caps: Str 18, Agi 22, Vit 20, Int 20, Mnd 22, Chr 20
        ◆Speed: Black Goblin base speed is 6 squares.
        ◆Known Languages: Goblin and Common.
        Black Orcish Racial Traits
        ◆Attributes: +2 Agi, +2 Vit, -2 Mnd
        ◆Known Languages: Orcish and Common.
        """
    ).parse()

    assert races == [
        {
            "name": "Black Goblin",
            "metadata": {
                "attribute_adjustments": "+2 Agi, +2 Mnd, -2 Str",
                "vision": "Darkvision",
                "attribute_caps": (
                    "Str 18, Agi 22, Vit 20, Int 20, Mnd 22, Chr 20"
                ),
                "speed": "Black Goblin base speed is 6 squares.",
            },
            "traits": [
                {"name": "Known Languages", "description": "Goblin and Common."},
            ],
        },
        {
            "name": "Black Orcish",
            "metadata": {
                "attribute_adjustments": "+2 Agi, +2 Vit, -2 Mnd",
            },
            "traits": [
                {"name": "Known Languages", "description": "Orcish and Common."},
            ],
        },
    ]
