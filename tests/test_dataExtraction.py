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
Ref 18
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
Ref 21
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
Ref 16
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
Ref 14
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
Ref 14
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
Ref +4
Offence
Melee bite +9 (1d8+5)
"""
    )

    assert monster["defence"] == {"ref": "+4"}


def test_parser_output_can_be_serialised_as_json() -> None:
    monster = parse_monster(
        """Djinn, Thunder
CR 7
chaotic Large outsider 8
XP 3,200
MP 40
Init +9
Defence
Ref 20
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
Ref 20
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


def test_high_arcana_is_parsed_separately_from_spells() -> None:
    monster = parse_monster(
        """Fae Mother
CR 15
Pure Neutral Medium Wood Elf Initiate 7/Druid 8
XP 3,000
Defence
Ref 31 (flat-footed 28), Fort 30, Will 34
DR 7; Threshold 30
Offence
Ranged Sage’s Staff +23 (3d8+7)
Spells (Spellcraft +23/+21*) Barrier, Cleanse, Windburst,
Whirlwind
High Arcana Adamant Spell, Intensified Spell, Multi-spell
Statistics
Attributes Str 14, Agi 16, Vit 14, Int 16, Mnd 18, Chr 10
"""
    )

    assert monster["offence"]["spells"] == [
        "Barrier",
        "Cleanse",
        "Windburst",
        "Whirlwind",
    ]
    assert monster["offence"]["high_arcana"] == [
        "Adamant Spell",
        "Intensified Spell",
        "Multi-spell",
    ]


def test_spaced_and_dagger_annotated_attack_bonuses_are_parsed() -> None:
    monster = parse_monster(
        """Zilant
CR 16
Pure Neutral Huge Dragon 16; Aggressive
XP 3,200
Defence
Ref 25 (flat-footed 25), Fort 34, Will 30
DR 15; Threshold 49
Offence
Melee Bite + 28 (2d6+18)
Melee Slam +21† (1d8+17†) or
Ranged Lob +24 (1d8+14)
Statistics
Attributes Str 31, Agi 10, Vit 25, Int 8, Mnd 17, Chr 10
"""
    )

    assert monster["offence"]["attacks"] == [
        {"type": "Melee", "name": "Bite", "bonus": "+28", "damage": "2d6+18"},
        {"type": "Melee", "name": "Slam", "bonus": "+21†", "damage": "1d8+17†"},
        {"type": "Ranged", "name": "Lob", "bonus": "+24", "damage": "1d8+14"},
    ]


def test_comma_separated_fast_healing_and_threshold_are_split() -> None:
    monster = parse_monster(
        """Tortoise, Great
CR 9
Neutral Huge Beast 10; Defensive
XP 1,800
Defence
Ref 17 (flat-footed 17), Fort 28, Will 22
DR 10; Fast Healing 13*, Threshold 43
Statistics
Attributes Str 28, Agi 6, Vit 24, Int 2, Mnd 13, Chr 6
"""
    )

    assert monster["defence"]["dr"] == "10"
    assert monster["defence"]["fast_healing"] == "13*"
    assert monster["defence"]["threshold"] == "43"


def test_parry_defence_and_wrapped_effects_immunity_are_parsed() -> None:
    highwayman = parse_monster(
        """Highwayman
CR 6
Neutral Evil Medium Human Rogue 6
XP 1,200
Defence
Ref 30 (flat-footed 27), Fort 23, Will 21
DR 6; Threshold 23
Resistance Electric
Parry Main-Gauche +22/20*
"""
    )
    assert highwayman["defence"]["resistance"] == ["Electric"]
    assert highwayman["defence"]["parry"] == "Main-Gauche +22/20*"

    treant = parse_monster(
        """Treant
CR 11
Pure Neutral Huge Fae 11; Defensive
XP 2,200
Defence
Ref 19 (flat-footed 19), Fort 27, Will 25
DR 10; Fast Healing 12*; Threshold 42
Immunity Blind, Confusion, Disease, Fear
Effects, Petrify, Sleep
"""
    )
    assert treant["defence"]["immunity"] == [
        "Blind",
        "Confusion",
        "Disease",
        "Fear Effects",
        "Petrify",
        "Sleep",
    ]


def test_gazetteer_multipage_legendary_cr_dash_and_defence_variants() -> None:
    monsters = monsterParser(
        """Continued
Abaddon (The Fell Angel)
CR 23
Pure Evil Huge Legendary Infernal CR 20
XP 13,800
HP 385
MP 240
Init d8
Speed 8 squares
Special Senses Dark Vision; Passive Perception 34
Defence
Ref 36 (flat-footed 28), Fort 43, Will 39
DR 15; Threshold 53
Immunity Curse of Lycanthropy, Curse
of Vampyrism
Resistant Dark
Weak Holy
Dodge +19
Abaddon (The Fell Angel) (Continued)
CR 23
Offence
Melee Sacrificial Dagger+20 (15*)
Melee Royal Sword +20** (2d10+19**)†
Melee Bite +26 (2d6+16) or,
Statistics
Attributes Str 38, Agi 26, Vit 36, Int 28, Mnd 28, Chr 34
Legendary Abilities
Deen: Double the MP cost of any spell.
Apple Jack
CR -
Corrupt Neutral Legendary Small Fae 7
XP -
HP 63
Defence
Ref 26, Fort 22, Will 21
Offence
Melee Slam +11 (1d3+6)
"""
    ).parse()

    assert [m["name"] for m in monsters] == [
        "Abaddon (The Fell Angel)",
        "Apple Jack",
    ]
    abaddon, apple_jack = monsters
    assert abaddon["header"]["type"] == "Legendary Infernal"
    assert abaddon["header"]["level"] == "20"
    assert abaddon["header"]["senses"] == "Dark Vision; Passive Perception 34"
    assert abaddon["defence"]["immunity"] == [
        "Curse of Lycanthropy",
        "Curse of Vampyrism",
    ]
    assert abaddon["defence"]["resistance"] == ["Dark"]
    assert abaddon["defence"]["weakness"] == ["Holy"]
    assert abaddon["defence"]["dodge"] == "+19"
    assert abaddon["offence"]["attacks"] == [
        {"type": "Melee", "name": "Sacrificial Dagger", "bonus": "+20", "damage": "15*"},
        {"type": "Melee", "name": "Royal Sword", "bonus": "+20**", "damage": "2d10+19**"},
        {"type": "Melee", "name": "Bite", "bonus": "+26", "damage": "2d6+16"},
    ]
    assert abaddon["abilities"] == [
        {"name": "Deen", "description": "Double the MP cost of any spell."}
    ]

    assert apple_jack["header"]["cr"] == "-"
    assert apple_jack["header"]["alignment"] == "Corrupt Neutral"
    assert apple_jack["header"]["size"] == "Small"
    assert apple_jack["header"]["type"] == "Legendary Fae"
    assert apple_jack["header"]["level"] == "7"


def test_gazetteer_parenthetical_behaviors_zodiacs_multiclass_and_initiative() -> None:
    monsters = monsterParser(
        """Hog, Wild
CR 3
Neutral Medium Beast 4 (aggressive)
XP 600
HP 32
Defence
Ref 16
Wolf, Timber
CR 8
Neutral Medium Beast 9 (territorial/
aggressive*)
XP 1,600
Defence
Ref 20
Wyrdspawn
CR 10
Corrupt Evil Medium Infernal* 11 (aggressive)
XP 2,000
Defence
Ref 22
Vouivre
CR -
Pure Good Legendary Neutral Small Dragon 12 Defensive
XP -
Defence
Ref 29
Brother Oswin (The Exiled Scholar)
CR 5
Neutral Good Medium Human Nonheroic 3/Bard 4 (Cancer)
XP 1,000
Defence
Ref 18
Sniq
CR 15
Corrupt Evil Small Legendary Hobgoblin Warrior 15 (Gemini)
XP 3,000
Defence
Ref 28
Goblin Trapper
CR 5
Corrupt Evil Small Goblin Nonheroic 4/Ranger 3/Shikari 1
XP 1,000
HP 44
Initiative d10
Speed 6 squares
Defence
Ref 23
Holy Dragoon Aspirant
CR 7
Pure Neutral Human Nonheroic 3/Initiate 1/Warrior 3/Dragoon 1
XP 1,400
Defence
Ref 22
"""
    ).parse()

    by_name = {m["name"]: m for m in monsters}

    hog = by_name["Hog, Wild"]["header"]
    assert hog["alignment"] == "Neutral"
    assert hog["size"] == "Medium"
    assert hog["type"] == "Beast"
    assert hog["level"] == "4"
    assert hog["behavior"] == "Aggressive"

    wolf = by_name["Wolf, Timber"]["header"]
    assert wolf["size"] == "Medium"
    assert wolf["type"] == "Beast"
    assert wolf["level"] == "9"
    assert wolf["behavior"] == "Territorial/Aggressive*"

    wyrd = by_name["Wyrdspawn"]["header"]
    assert wyrd["size"] == "Medium"
    assert wyrd["type"] == "Infernal*"
    assert wyrd["level"] == "11"
    assert wyrd["behavior"] == "Aggressive"

    vouivre = by_name["Vouivre"]["header"]
    assert vouivre["size"] == "Small"
    assert vouivre["type"] == "Legendary Dragon"
    assert vouivre["level"] == "12"
    assert vouivre["behavior"] == "Defensive"

    oswin = by_name["Brother Oswin (The Exiled Scholar)"]["header"]
    assert oswin["size"] == "Medium"
    assert oswin["type"] == "Human Nonheroic 3/Bard 4"
    assert oswin["level"] == "7"
    assert "behavior" not in oswin

    sniq = by_name["Sniq"]["header"]
    assert sniq["size"] == "Small"
    assert sniq["type"] == "Legendary Hobgoblin Warrior"
    assert sniq["level"] == "15"
    assert "behavior" not in sniq

    trapper = by_name["Goblin Trapper"]["header"]
    assert trapper["size"] == "Small"
    assert trapper["type"] == "Goblin Nonheroic 4/Ranger 3/Shikari 1"
    assert trapper["level"] == "8"
    assert trapper["init"] == "d10"
    assert "description" not in trapper

    aspirant = by_name["Holy Dragoon Aspirant"]["header"]
    assert "size" not in aspirant
    assert aspirant["type"] == "Human Nonheroic 3/Initiate 1/Warrior 3/Dragoon 1"
    assert aspirant["level"] == "8"


