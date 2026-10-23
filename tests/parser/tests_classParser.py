"""Tests for extraction of Last Arc base-class sections."""

import pytest

from lastarctoolkit.dataExtractors.parsers.classParser import classParser


CLASS_TEXT = """The Bard
Level
Class Features
1
Defence Bonuses, Starting Technicks, Talent
2
Bonus Technick
Bards support their allies through words and music.
Bard
Class Skills (Trained in 6+Int modifier):
Acrobatics, Lore (taken individually), Perform (taken individually)
Hit Points
Bards begin with 24+Vit modifier. At every level they gain 5+Vit modifier.
Mana Points
Bards begin with 6+Mnd modifier. At every level they gain 2+Mnd modifier.
Defence Bonuses
Bards gain +2 Ref and +1 Will.
Initiative
Bards have an initiative of 1d6.
Starting Technicks
◆ Armour Proficiency (Light)
◆ Bardic Study
Talents
Academic Talent Tree
Learned individuals with broad knowledge.
◆ Educated: You may make Lore checks untrained.
Prerequisites: Int 13
◆ Lore Master: You may reroll Lore checks.
Prerequisites: Educated, Int 15
Bonus Technicks
◆ Dodge
◆ Skill Focus
Starting Gold
A 1st level bard begins play with 750 gold pieces.
"""


def test_parser_extracts_full_class_record() -> None:
    classes = classParser(CLASS_TEXT).parse()

    assert len(classes) == 1
    bard = classes[0]
    assert bard["name"] == "Bard"
    assert bard["description"] == "Bards support their allies through words and music."
    assert bard["progression"] == [
        {
            "level": 1,
            "features": ["Defence Bonuses", "Starting Technicks", "Talent"],
        },
        {"level": 2, "features": ["Bonus Technick"]},
    ]
    assert bard["class_skills"] == {
        "trained": "6+Int modifier",
        "skills": [
            "Acrobatics",
            "Lore (taken individually)",
            "Perform (taken individually)",
        ],
    }
    assert bard["starting_technicks"] == [
        "Armour Proficiency (Light)",
        "Bardic Study",
    ]
    assert bard["bonus_technicks"] == ["Dodge", "Skill Focus"]
    assert bard["talent_trees"] == [
        {
            "name": "Academic",
            "description": "Learned individuals with broad knowledge.",
            "talents": [
                {
                    "name": "Educated",
                    "description": "You may make Lore checks untrained.",
                    "prerequisites": ["Int 13"],
                },
                {
                    "name": "Lore Master",
                    "description": "You may reroll Lore checks.",
                    "prerequisites": ["Educated", "Int 15"],
                },
            ],
        }
    ]
    assert bard["starting_gold"] == "A 1st level bard begins play with 750 gold pieces."


def test_parser_detects_multiple_classes() -> None:
    text = CLASS_TEXT + "\nInitiates serve a faith.\nInitiate\nThe Initiate\nLevel\nClass Features\n1\nTalent\n"
    classes = classParser(text).parse()

    assert [record["name"] for record in classes] == ["Bard", "Initiate"]
    assert classes[1]["description"] == "Initiates serve a faith."


def test_parser_requires_text_input() -> None:
    with pytest.raises(TypeError, match="text must be a string"):
        classParser(None)  # type: ignore[arg-type]


def test_final_talent_does_not_absorb_next_class_preamble() -> None:
    text = """The Rogue
Level
Class Features
1
Talent
Starting Gold
A 1st level rogue begins play with 750 gold pieces.
Saboteur Talent Tree
Experts at disabling gear.
◆ Shear: Elemental damage ignores 5 points of DR.
Prerequisites: Expose,
Sabotage, Trained
in Disable
Be they savage barbarians or shining knights, warriors are the frontline.
Warrior
The Warrior
Level
Class Features
1
Talent
"""
    classes = classParser(text).parse()

    assert [record["name"] for record in classes] == ["Rogue", "Warrior"]
    assert classes[0]["talent_trees"][0]["talents"] == [
        {
            "name": "Shear",
            "description": "Elemental damage ignores 5 points of DR.",
            "prerequisites": ["Expose", "Sabotage", "Trained in Disable"],
        }
    ]
    assert (
        classes[1]["description"]
        == "Be they savage barbarians or shining knights, warriors are the frontline."
    )


def test_progression_handles_wrapped_features_and_discards_later_page_numbers() -> None:
    text = """The Bard
Level
Class Features
1
Defence Bonuses, Starting
Technicks, Talent
2
Bonus Technick
Bards support their allies through words and music.
3
Bard
Starting Gold
3
A 1st level bard begins play with 750 gold pieces.
"""
    bard = classParser(text).parse()[0]

    assert bard["progression"] == [
        {
            "level": 1,
            "features": ["Defence Bonuses", "Starting Technicks", "Talent"],
        },
        {"level": 2, "features": ["Bonus Technick"]},
    ]
    assert bard["description"] == "Bards support their allies through words and music."
    assert bard["starting_gold"] == "A 1st level bard begins play with 750 gold pieces."
