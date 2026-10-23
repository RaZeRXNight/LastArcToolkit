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
