"""Tests for extraction of Last Arc equipage sections."""

import json

import pytest

from lastarctoolkit.dataExtractors.parsers.equipageParser import equipageParser


def test_parser_extracts_weapons_cursed_items_and_split_column_prose() -> None:
    text = """and brigands. When you hit a flanked target, reroll 1s.
Smithing: DC 25 (Beast Horn 2)
Battleaxe
A traditional and versatile war axe.
Smithing: DC 15
AXES
AXES
Name
Cost
Atk Bonus
Damage
Type
Size
Availability
Battleaxe
400
-
2d8
Slashing
Medium
Common
Bandit’s Bhuj
8,500
+2
2d6+2
Slashing
Small
Uncommon
Acha de Armas
27,400
+4
2d10+4
Piercing or
Slashing
Large
Rare
Berserker’s
Labrys
31,600
+4
2d12+4
Slashing
Large
Epic
Acha de Armas
This versatile long axe bears a large spike at its tip.
Smithing: DC 35
Bandit’s Bhuj
An axe-knife fitted to a long haft, favoured by bandits
86
Berserker’s Labrys
This cursed weapon is mighty and terrible.
Cursed Item: You may become confused at the start of each turn.
Smithing: DC 40 (Daemon Heart, Orichalcum 2)
"""
    items = equipageParser(text).parse()

    assert items == [
        {
            "name": "Battleaxe",
            "category": "Axes",
            "cost": "400",
            "attack_bonus": "-",
            "damage": "2d8",
            "damage_type": "Slashing",
            "size": "Medium",
            "availability": "Common",
            "description": "A traditional and versatile war axe.",
            "crafting": "Smithing: DC 15",
        },
        {
            "name": "Bandit’s Bhuj",
            "category": "Axes",
            "cost": "8,500",
            "attack_bonus": "+2",
            "damage": "2d6+2",
            "damage_type": "Slashing",
            "size": "Small",
            "availability": "Uncommon",
            "description": (
                "An axe-knife fitted to a long haft, favoured by bandits "
                "and brigands. When you hit a flanked target, reroll 1s."
            ),
            "crafting": "Smithing: DC 25 (Beast Horn 2)",
        },
        {
            "name": "Acha de Armas",
            "category": "Axes",
            "cost": "27,400",
            "attack_bonus": "+4",
            "damage": "2d10+4",
            "damage_type": "Piercing or Slashing",
            "size": "Large",
            "availability": "Rare",
            "description": "This versatile long axe bears a large spike at its tip.",
            "crafting": "Smithing: DC 35",
        },
        {
            "name": "Berserker’s Labrys",
            "category": "Axes",
            "cost": "31,600",
            "attack_bonus": "+4",
            "damage": "2d12+4",
            "damage_type": "Slashing",
            "size": "Large",
            "availability": "Epic",
            "description": "This cursed weapon is mighty and terrible.",
            "cursed_item": "You may become confused at the start of each turn.",
            "crafting": "Smithing: DC 40 (Daemon Heart, Orichalcum 2)",
        },
    ]


def test_parser_extracts_crossbows_shields_and_armour_penalties() -> None:
    text = """CROSSBOWS
Name
Cost
Atk
Bonus
Damage
Type
Capacity
Size
Availability
Hand Crossbow
100
-
2d6
Piercing
5
Small
Common
Hand Crossbow
This small crossbow is easy to conceal.
Smithing: DC 15
SHIELDS
Name
Cost
Atk Bonus
Size
Availability
Targe
300
-
Small
Common
Targe
A round shield, larger than a buckler.
Smithing: DC 15
Quilted Doublet
A padded gambeson worn for day-to-day protection.
Smithing: DC 15
LIGHT ARMOUR
LIGHT ARMOUR (-5-5)
Name
Cost
Reflex Bonus
Damage
Reduction
Max Agility
Bonus
Availability
Quilted Doublet
100
1
2
+5
Common
Wizard’s Robes
Classic magickal robes.
Alchemy: DC 15
MYSTIC ARMOUR (-2-2)
Name
Cost
Damage Reduction
Availability
Wizard’s Robes
100
2
Common
"""
    items = equipageParser(text).parse()

    assert [item["category"] for item in items] == [
        "Crossbows",
        "Shields",
        "Light Armour",
        "Mystic Armour",
    ]
    assert items[0]["capacity"] == "5"
    assert items[1]["size"] == "Small"
    assert items[2] == {
        "name": "Quilted Doublet",
        "category": "Light Armour",
        "cost": "100",
        "reflex_bonus": "1",
        "damage_reduction": "2",
        "max_agility_bonus": "+5",
        "availability": "Common",
        "description": "A padded gambeson worn for day-to-day protection.",
        "crafting": "Smithing: DC 15",
        "armour_check_penalty": "-5",
    }
    assert items[3]["armour_check_penalty"] == "-2"
    assert items[3]["damage_reduction"] == "2"


def test_parser_extracts_accessories_inline_effects_poisons_and_aliases() -> None:
    text = """ACCESSORIES
Name
Cost
Slot
Availability
Malachite Ring
400
Finger*
Common
Silver Spectacles
1,000
Eyes
Uncommon
*May equip 2 accessories that occupy this slot.
Malachite Ring
This crystalline ore is said to be good for one’s vision.
Alchemy: DC 15 (Magicite)
Silver Specs
These magick spectacles allow the wearer to see in pitch darkness.
Alchemy: DC 20 (Mythril)
POTIONS
Name
Cost
Effect
Availability
Ammonia Salt*
200
Restores 1/4 maximum HP.
Alchemy: DC 25 (Magick Root)
Uncommon
*Only works on unconscious creatures.
POISONS
Name
Type
Cost
Attack
Effect
Availability
Hag’s Grasp
Ingested/
Injury
500
d20+15
Target loses 4d6 MP. See Text.
Exotic
Hag’s Grasp
Should the poison’s attack roll beat Fort Defence, the target loses 4d6 MP.
Alchemy: DC 25 (Poison Bulb, Magicite)
"""
    items = equipageParser(text).parse()

    assert items == [
        {
            "name": "Malachite Ring",
            "category": "Accessories",
            "cost": "400",
            "slot": "Finger",
            "availability": "Common",
            "description": "This crystalline ore is said to be good for one’s vision.",
            "crafting": "Alchemy: DC 15 (Magicite)",
            "note": "May equip 2 accessories that occupy this slot.",
        },
        {
            "name": "Silver Spectacles",
            "category": "Accessories",
            "cost": "1,000",
            "slot": "Eyes",
            "availability": "Uncommon",
            "description": (
                "These magick spectacles allow the wearer to see in pitch darkness."
            ),
            "crafting": "Alchemy: DC 20 (Mythril)",
        },
        {
            "name": "Ammonia Salt",
            "category": "Potions",
            "cost": "200",
            "effect": "Restores 1/4 maximum HP.",
            "description": "Restores 1/4 maximum HP.",
            "availability": "Uncommon",
            "crafting": "Alchemy: DC 25 (Magick Root)",
            "note": "Only works on unconscious creatures.",
        },
        {
            "name": "Hag’s Grasp",
            "category": "Poisons",
            "type": "Ingested/Injury",
            "cost": "500",
            "attack": "d20+15",
            "effect": "Target loses 4d6 MP. See Text.",
            "availability": "Exotic",
            "description": (
                "Should the poison’s attack roll beat Fort Defence, "
                "the target loses 4d6 MP."
            ),
            "crafting": "Alchemy: DC 25 (Poison Bulb, Magicite)",
        },
    ]


def test_parser_extracts_prosthetics_general_items_mounts_and_resources() -> None:
    text = """PROSTHETICS
Name
Cost
Availability
Hand, Hook
2,000
Uncommon
Hook Hand
A simple hook that reduces the penalties of a severed arm.
Smithing: DC 25
ITEMS
Name
Cost
Availability
Thieves’ Tools*
200
Common*
*Though common, being caught with such items could
be illegal in some places.
Thieves’ Tools
Required to use the Disable skill.
◆Light bulk (1/10)
MOUNTS
Name
Cost
Size
Availability
Horse
200
Large
Common
RESOURCES
Name
Cost
Gather
Craft
Adamantite
1,500
DC 35
Smithing: DC 35
(Mythril,
Orichalcum)
Chitin
50
-
-
"""
    items = equipageParser(text).parse()

    assert items == [
        {
            "name": "Hand, Hook",
            "category": "Prosthetics",
            "cost": "2,000",
            "availability": "Uncommon",
            "description": "A simple hook that reduces the penalties of a severed arm.",
            "crafting": "Smithing: DC 25",
        },
        {
            "name": "Thieves’ Tools",
            "category": "General Equipment",
            "cost": "200",
            "availability": "Common",
            "description": "Required to use the Disable skill.",
            "crafting": None,
            "bulk": "Light bulk (1/10)",
            "note": (
                "Though common, being caught with such items could "
                "be illegal in some places."
            ),
        },
        {
            "name": "Horse",
            "category": "Mounts",
            "cost": "200",
            "size": "Large",
            "availability": "Common",
        },
        {
            "name": "Adamantite",
            "category": "Resources",
            "cost": "1,500",
            "gather": "DC 35",
            "craft": "Smithing: DC 35 (Mythril, Orichalcum)",
        },
        {
            "name": "Chitin",
            "category": "Resources",
            "cost": "50",
            "gather": "-",
            "craft": "-",
        },
    ]
    assert json.loads(json.dumps(items)) == items


def test_parser_requires_text_input() -> None:
    with pytest.raises(TypeError, match="text must be a string"):
        equipageParser(None)  # type: ignore[arg-type]
