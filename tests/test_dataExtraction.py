"""Regression tests for PDF monster-stat-block extraction edge cases."""

import json

from lastarctoolkit.dataExtractors.parsers.monsterParser import monsterParser


def parse_monster(stat_block: str) -> dict[str, object]:
    """Parse exactly one synthetic monster stat block."""

    monsters = monsterParser(stat_block).parse()
    assert len(monsters) == 1
    return monsters[0]


def test_header_senses_are_not_added_to_description() -> None:
    monster = parse_monster(
        """Night Stalker
CR 4
neutral Medium outsider 5
XP 1,200
Senses darkvision 60 ft., low-light vision
Defence
AC 18
"""
    )

    assert monster["header"]["senses"] == "darkvision 60 ft., low-light vision"
    assert "description" not in monster["header"]


def test_header_languages_are_not_added_to_description() -> None:
    monster = parse_monster(
        """Stone Giant
CR 8
neutral Large giant 9
XP 4,800
Languages Common, Giant
Defence
AC 21
"""
    )

    assert monster["header"]["languages"] == "Common, Giant"
    assert "description" not in monster["header"]


def test_wrapped_technicks_are_rejoined_into_full_names() -> None:
    monster = parse_monster(
        """Combat Instructor
CR 3
lawful Medium humanoid 4
XP 800
Defence
AC 16
Statistics
Technicks Skill
Focus (unarmed), Weapon
Proficiency, Rapid
Counter, Shake it
Off
"""
    )

    assert monster["statistics"]["technicks"] == [
        "Skill Focus (unarmed)",
        "Weapon Proficiency",
        "Rapid Counter",
        "Shake it Off",
    ]


def test_technicks_keep_comma_separated_parenthetical_choices_intact() -> None:
    monster = parse_monster(
        """Acolyte
CR 2
neutral Medium humanoid 3
XP 600
Defence
AC 14
Statistics
Technicks Skill\xa0Focus (persuasion, spellcraft), Weapon Proficiency (knives, staves)
"""
    )

    assert monster["statistics"]["technicks"] == [
        "Skill Focus (persuasion, spellcraft)",
        "Weapon Proficiency (knives, staves)",
    ]


def test_wrapped_skills_keep_name_specialisation_and_bonus_together() -> None:
    monster = parse_monster(
        """Sage
CR 2
neutral Small humanoid 3
XP 600
Defence
AC 14
Statistics
Skills light Weapon +11, lore
(terrestrial) +10, lore
(oratory) +18, lore (occult) +8
"""
    )

    assert monster["statistics"]["skills"] == {
        "light weapon": "+11",
        "lore (terrestrial)": "+10",
        "lore (oratory)": "+18",
        "lore (occult)": "+8",
    }


def test_owlbear_can_omit_fort_and_will_defences() -> None:
    monster = parse_monster(
        """Owlbear
CR 4
neutral Large magical beast 5
XP 1,200
Defence
AC 17, Ref +4
Offence
Melee bite +9 (1d8+5)
"""
    )

    assert monster["defence"] == {"ac": "17", "ref": "+4"}


def test_parser_output_can_be_serialised_as_json() -> None:
    monster = parse_monster(
        """Djinn, Thunder
CR 7
chaotic Large outsider 8
XP 3,200
MP 40
Init +9
Defence
AC 20
"""
    )

    rendered = json.dumps(monster)

    assert json.loads(rendered) == monster


def test_commas_and_adjacent_header_fields_are_preserved() -> None:
    monster = parse_monster(
        """Djinn, Thunder
CR 7
chaotic Large outsider 8
XP 3,200
MP 40
Init +9
Defence
AC 20
"""
    )

    assert monster["name"] == "Djinn, Thunder"
    assert monster["header"]["mp"] == "40"
    assert monster["header"]["init"] == "+9"


def test_npc_talents_and_wrapped_attacks_do_not_corrupt_attributes_or_offence() -> None:
    monster = parse_monster(
        """Vampyre
CR 7
Corrupt Evil Medium Human
Vampyre Rogue 4/Initiate 3
XP
XP 1,400
Languages Common, Infernal
The most devout acolytes may even receive the Blood Kiss.
HP 84
MP 35
Init d10
Speed 6
Senses Dark Vision; Passive Perception 20
Defence
Ref 24 (flat-footed 20), Fort 21, Will 21
DR 8; Threshold 21
Immunity Cold, Confusion, Dark, Death Effects,
Disease, Fear Effects, Paralysis, Poison, Stuns
Toad, Zombify
Weakness Holy, Fire
Offence
Melee Mythril Blade +18 (3d6+9) with rapid strike
Spells (Spellcraft +15) Maim, Torpor
Statistics
Attributes Str 16, Agi 18, Vit 17, Int 12, Mnd 14, Chr 18
Talents Dark Renewal, Enfeeble, Evasive,
Vampyric Seduction
Technicks Arcane Study, Armour Proficiency (light)
Skills Acrobatics +12, Light Weapon +17, Spellcraft +15/+17*
"""
    )

    assert monster["header"]["xp"] == "1,400"
    assert monster["defence"]["immunity"] == [
        "Cold",
        "Confusion",
        "Dark",
        "Death Effects",
        "Disease",
        "Fear Effects",
        "Paralysis",
        "Poison",
        "Stuns",
        "Toad",
        "Zombify",
    ]
    assert monster["offence"]["attacks"] == [
        {
            "type": "Melee",
            "name": "Mythril Blade",
            "bonus": "+18",
            "damage": "3d6+9",
            "notes": "with rapid strike",
        }
    ]
    assert monster["offence"]["spells"] == ["Maim", "Torpor"]
    assert monster["statistics"]["attributes"] == {
        "str": "16",
        "agi": "18",
        "vit": "17",
        "int": "12",
        "mnd": "14",
        "chr": "18",
    }
    assert monster["statistics"]["talents"] == [
        "Dark Renewal",
        "Enfeeble",
        "Evasive",
        "Vampyric Seduction",
    ]
    assert monster["statistics"]["skills"] == {
        "acrobatics": "+12",
        "light weapon": "+17",
        "spellcraft": "+15/+17*",
    }


def test_wrapped_attacks_shield_bash_and_semicolon_senses_are_parsed() -> None:
    monster = parse_monster(
        """Cleric
CR 5
Pure Good Medium Human Initiate 5
XP
1,000
Languages Celestial, Common,
Infernal
In the name of the goddess, these humble healers labor day and night.
HP 39
MP 49
Init d12
Speed 6
Senses; Passive Perception 20
Defence
Ref 14 (flat-footed 14),
Fort 17, Will 20; DR 5; Threshold 17
Block Targe +11
Offence
Melee
Faerie\xa0Wand +15 (3d4+2), or
Shield Bash Orcish Madu +11** (2d4+7**)
Spells
(Spellcraft\xa0+15/+17*)
Cleanse, Cure, Dispel
Statistics
Attributes Str 11, Agi 8, Vit 13, Int 15, Mnd 17, Chr 14
Talents Divine Caress, Healer’s Blessing I, Lay on Hands
"""
    )

    assert monster["header"]["xp"] == "1,000"
    assert monster["header"]["languages"] == "Celestial, Common, Infernal"
    assert monster["header"]["senses"] == "Passive Perception 20"
    assert "Senses" not in monster["header"]["description"]
    assert monster["defence"]["dr"] == "5"
    assert monster["defence"]["threshold"] == "17"
    assert monster["defence"]["block"] == "Targe +11"
    assert monster["offence"]["attacks"] == [
        {
            "type": "Melee",
            "name": "Faerie Wand",
            "bonus": "+15",
            "damage": "3d4+2",
        },
        {
            "type": "Shield Bash",
            "name": "Orcish Madu",
            "bonus": "+11**",
            "damage": "2d4+7**",
        },
    ]
    assert monster["offence"]["spells"] == ["Cleanse", "Cure", "Dispel"]

