"""Tests for extraction of Last Arc skill sections."""

import json

import pytest

from lastarctoolkit.dataExtractors.parsers.skillParser import skillParser


def test_parser_extracts_summary_table_and_unwraps_acrobatics_prose() -> None:
    text = """Acrobatics (Agi)
Armour Check Penalty
Move swiflty across rough terrain, slip past foes, and safely
fall from dizzying hights.
Balance: You may make a Acrobatics check, to move
at 1/2 speed along a narrow surface.
DC
Narrow Surface Examples
10
Log Bridge, Fallen Pillar, etc.
15
Railing (deckside or staircase)
20
Tightrope
Escape Bonds: You may make an Acrobatics check to
slip free of restraints.
Skills
Skill (Attribute)
Use
Untrained?
Armour Check
Penalty?
Bard
Initiate
Mage
Ranger
Rogue
Warrior
Acrobatics (Agi)
Yes*
Yes
C
-
-
C
C
C
Alchemy (Int)
No
Yes
C
C
C
C
C
C
C: Class Skill
* Some features require training.
† May use untrained if it is a class skill.
60
It requires an all-out action to escape a net (DC 15).
Fall Prone (Trained Only): Make a DC 15 check, you may drop
to a prone position as a free action.
Juke (Trained Only): Make a DC 15 Acrobatics check to move
through the threatened area of an enemy creature.
Example: A rogue wants to move past a single enemy’s threatened square.
Acrobatics Additional: You cannot Take 10 or 20 on an Acrobatics check.
Time: Unless otherwise stated, an Acrobatics check is made as part of another action.
Retry: None
61
Skills
Alchemy (Int)
Armour Check Penalty
You must be trained in this skill to use it.
Craft poisons, potions, accessories, and other magickal items.
Craft Item: Crafting an item requires components worth half its market cost in gold.
Alchemy Additional: You may Take 10 but you can’t take 20.
Time: Crafting items with Alchemy requires 8 days.
Retry: You may attempt to redo Alchemy checks.
"""
    skills = skillParser(text).parse()

    assert skills == [
        {
            "name": "Acrobatics",
            "attribute": "Agi",
            "trained_only": False,
            "armour_check_penalty": True,
            "classes": ["Bard", "Ranger", "Rogue", "Warrior"],
            "description": (
                "Move swiflty across rough terrain, slip past foes, and safely "
                "fall from dizzying hights."
            ),
            "actions": [
                {
                    "name": "Balance",
                    "trained_only": False,
                    "description": (
                        "You may make a Acrobatics check, to move at 1/2 speed "
                        "along a narrow surface. DC Narrow Surface Examples "
                        "10 Log Bridge, Fallen Pillar, etc. "
                        "15 Railing (deckside or staircase) 20 Tightrope"
                    ),
                },
                {
                    "name": "Escape Bonds",
                    "trained_only": False,
                    "description": (
                        "You may make an Acrobatics check to slip free of "
                        "restraints. It requires an all-out action to escape "
                        "a net (DC 15)."
                    ),
                },
                {
                    "name": "Fall Prone",
                    "trained_only": True,
                    "description": (
                        "Make a DC 15 check, you may drop to a prone position "
                        "as a free action."
                    ),
                },
                {
                    "name": "Juke",
                    "trained_only": True,
                    "description": (
                        "Make a DC 15 Acrobatics check to move through the "
                        "threatened area of an enemy creature. Example: A rogue "
                        "wants to move past a single enemy’s threatened square."
                    ),
                },
            ],
            "additional": "You cannot Take 10 or 20 on an Acrobatics check.",
            "time": (
                "Unless otherwise stated, an Acrobatics check is made as part "
                "of another action."
            ),
            "retry": "None",
        },
        {
            "name": "Alchemy",
            "attribute": "Int",
            "trained_only": True,
            "armour_check_penalty": True,
            "classes": ["Bard", "Initiate", "Mage", "Ranger", "Rogue", "Warrior"],
            "description": (
                "Craft poisons, potions, accessories, and other magickal items."
            ),
            "actions": [
                {
                    "name": "Craft Item",
                    "trained_only": False,
                    "description": (
                        "Crafting an item requires components worth half its "
                        "market cost in gold."
                    ),
                }
            ],
            "additional": "You may Take 10 but you can’t take 20.",
            "time": "Crafting items with Alchemy requires 8 days.",
            "retry": "You may attempt to redo Alchemy checks.",
        },
    ]


def test_parser_skips_embedded_device_table_and_preserves_inline_track_labels() -> None:
    text = """Disable (Agi)
Armour Check Penalty
You must be trained in this skill to use it.
Disarm traps, pick locks, and sabotage devices.
Device DC Examples
DC
Check
Modifier
Description
Simple
15
Sabotage a simple device.
Bypass Lock: You bypass any type of lock or jam it.
Disable/Reset Trap: You disarm traps or reset them to be sprung again.
Disable Additional: You may Take 10 but you can’t take 20.
Time: The time it requires to complete a Disable check is an all-out action.
Retry: Varies, depending on the aspect of the skill used.
Survival (Mnd)
Forage, hunt, or guide a group safely through treacherous terrain.
Track (Trained Only): As an all-out action, you may make a Survival check.
DC
Surface
10
Deep Tracks
20
Shallow Tracks
30
Contextual Tracks
Deep Tracks: Can be found in outdoor surfaces that hold clear impressions.
Shallow Tracks: Can be found in outdoor surfaces or dirty indoor surfaces.
Contextual Tracks: Any surface that doesn’t hold footprints.
Survival Additional: You may take 10 when making a Survival check.
Retry: You may retry only after 24 hours.
Time: Survival checks usually take place out of combat.
"""
    skills = skillParser(text).parse()

    assert len(skills) == 2
    assert skills[0]["name"] == "Disable"
    assert skills[0]["description"] == "Disarm traps, pick locks, and sabotage devices."
    assert [action["name"] for action in skills[0]["actions"]] == [
        "Bypass Lock",
        "Disable/Reset Trap",
    ]

    assert skills[1]["name"] == "Survival"
    assert skills[1]["actions"] == [
        {
            "name": "Track",
            "trained_only": True,
            "description": (
                "As an all-out action, you may make a Survival check. "
                "DC Surface 10 Deep Tracks 20 Shallow Tracks 30 Contextual Tracks "
                "Deep Tracks: Can be found in outdoor surfaces that hold clear "
                "impressions. Shallow Tracks: Can be found in outdoor surfaces "
                "or dirty indoor surfaces. Contextual Tracks: Any surface that "
                "doesn’t hold footprints."
            ),
        }
    ]
    assert skills[1]["retry"] == "You may retry only after 24 hours."
    assert skills[1]["time"] == "Survival checks usually take place out of combat."


def test_parser_extracts_weapon_skills_and_normalises_table_aliases() -> None:
    text = """Skills
Skill (Attribute)
Use Untrained?
Armour Check Penalty?
Bard
Initiate
Mage
Ranger
Rogue
Warrior
1-handed (Str)
Yes
Yes
C
C
C
C
C
C
Light Wpn (Agi)
Yes
Yes
C
C
C
C
C
C
Weapon Skills
Armour Check Penalty
Weapon skills cover the usage of a variety of weapons.
Taking 10 or 20: You cannot take 10 or 20 when using
weapon skills.
Natural 1: Weapon skills automatically fail when you roll a 1 on a d20.
1-Handed (Str)
Use this skill to resolve attack rolls made with 1-handed weapons.
Light Weapon (Agi)
Use this skill to resolve attack rolls made with light weapons.
"""
    skills = skillParser(text).parse()

    assert skills == [
        {
            "name": "1-Handed",
            "attribute": "Str",
            "trained_only": False,
            "armour_check_penalty": True,
            "classes": ["Bard", "Initiate", "Mage", "Ranger", "Rogue", "Warrior"],
            "description": (
                "Use this skill to resolve attack rolls made with 1-handed weapons."
            ),
            "actions": [],
            "additional": "You cannot take 10 or 20 when using weapon skills.",
            "time": "",
            "retry": "",
        },
        {
            "name": "Light Weapon",
            "attribute": "Agi",
            "trained_only": False,
            "armour_check_penalty": True,
            "classes": ["Bard", "Initiate", "Mage", "Ranger", "Rogue", "Warrior"],
            "description": (
                "Use this skill to resolve attack rolls made with light weapons."
            ),
            "actions": [],
            "additional": "You cannot take 10 or 20 when using weapon skills.",
            "time": "",
            "retry": "",
        },
    ]
    assert json.loads(json.dumps(skills)) == skills


def test_parser_requires_text_input() -> None:
    with pytest.raises(TypeError, match="text must be a string"):
        skillParser(None)  # type: ignore[arg-type]


def test_parser_drops_skills_without_description() -> None:
    skills = skillParser(
        """Acrobatics (Agi)
        Armour Check Penalty
        Alchemy (Int)
        Craft poisons, potions, and accessories.
        """
    ).parse()

    assert [s["name"] for s in skills] == ["Alchemy"]


def test_parser_keeps_skill_with_actions_or_footer_when_intro_prose_absent() -> None:
    skills = skillParser(
        """Acrobatics (Agi)
        Armour Check Penalty
        Balance: Move across narrow surfaces at half speed.
        Time: Part of movement.
        """
    ).parse()

    assert len(skills) == 1
    assert skills[0]["name"] == "Acrobatics"
    assert skills[0]["description"] == ""
    assert skills[0]["actions"] == [
        {
            "name": "Balance",
            "trained_only": False,
            "description": "Move across narrow surfaces at half speed.",
        }
    ]
    assert skills[0]["time"] == "Part of movement."

