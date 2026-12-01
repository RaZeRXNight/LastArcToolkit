"""Tests for manual attributes, Light Weapon / Weapon Finesse rules, and options loading optimization."""

from __future__ import annotations

from fastapi.testclient import TestClient

from lastarctoolkit.database import configure_database, get_session, init_db
from lastarctoolkit.database.query.character import (
    clear_character_builder_options_cache,
    get_character_builder_options,
)
from lastarctoolkit.shared.character_logic import (
    calculate_character_sheet,
    classify_weapon_for_wielder,
    get_weapon_attack_summary,
)
from lastarctoolkit.shared.effects_engine import preview_entry_effects
from lastarctoolkit.web.backend.app import create_app


def test_manual_attribute_allocation_without_method_warnings() -> None:
    sheet = calculate_character_sheet(
        {
            "level": 1,
            "attribute_method": "manual",
            "base_attributes": {
                "str": 18,
                "vit": 15,
                "agi": 17,
                "int": 12,
                "mnd": 9,
                "chr": 14,
            },
        }
    )

    assert sheet["attribute_method"] == "manual"
    assert sheet["attributes"]["str"] == 18
    assert sheet["attributes"]["agi"] == 17
    assert sheet["attribute_modifiers"]["str"] == 4
    assert sheet["attribute_modifiers"]["agi"] == 3
    assert not any(
        "Point Buy" in w or "Standard Array" in w for w in sheet["warnings"]
    )


def test_light_weapon_size_rules_and_weapon_finesse() -> None:
    # Medium wielder vs Tiny weapon (2 size steps smaller -> Light, must use Light Weapon)
    tiny_med = classify_weapon_for_wielder(
        {"category": "Knives", "size": "Tiny"}, "Medium"
    )
    assert tiny_med["is_light"] is True
    assert tiny_med["must_use_light_skill"] is True
    assert tiny_med["can_be_thrown"] is True
    assert tiny_med["allowed_skills"] == ["Light Weapon"]
    assert tiny_med["light_bulk"] == 0.1

    # Medium wielder vs Small sword (1 size step smaller -> Light, 1-Handed or Light Weapon)
    small_med = classify_weapon_for_wielder(
        {"category": "Swords", "size": "Small"}, "Medium"
    )
    assert small_med["is_light"] is True
    assert small_med["must_use_light_skill"] is False
    assert small_med["can_be_thrown"] is True
    assert small_med["allowed_skills"] == ["Light Weapon", "1-Handed"]
    assert small_med["light_bulk"] == 0.1

    # Small wielder vs Small sword (same size -> NOT Light)
    small_small = classify_weapon_for_wielder(
        {"category": "Swords", "size": "Small"}, "Small"
    )
    assert small_small["is_light"] is False
    assert small_small["allowed_skills"] == ["1-Handed"]

    # Small wielder vs Tiny knife (1 size step smaller -> Light, 1-Handed or Light Weapon)
    tiny_small = classify_weapon_for_wielder(
        {"category": "Knives", "size": "Tiny"}, "Small"
    )
    assert tiny_small["is_light"] is True
    assert tiny_small["must_use_light_skill"] is False
    assert tiny_small["allowed_skills"] == ["Light Weapon", "1-Handed"]

    # Weapon Finesse applies Agi modifier to damage for Light weapons & assigns 1/10 Bulk
    medium_sheet = calculate_character_sheet(
        {
            "level": 1,
            "attribute_method": "manual",
            "base_attributes": {
                "str": 10,
                "vit": 10,
                "agi": 18,
                "int": 10,
                "mnd": 10,
                "chr": 10,
            },
            "trained_skills": ["Light Weapon"],
            "character_technicks": ["Weapon Finesse"],
            "equipment": [
                {
                    "name": "Copper Sword",
                    "category": "Swords",
                    "size": "Small",
                    "damage": "2d6-1",
                    "equipped": True,
                    "quantity": 1,
                }
            ],
        },
        race_dict={"name": "Human", "metadata": {"Size": "Medium"}},
    )
    assert medium_sheet["equipment"]["bulk_total"] == 0.1

    atk_small_sword = get_weapon_attack_summary(
        {"category": "Swords", "size": "Small", "damage": "2d6-1"},
        medium_sheet,
    )
    assert atk_small_sword["is_light"] is True
    assert atk_small_sword["finesse_applied"] is True
    assert atk_small_sword["damage_mod"] == 4
    assert atk_small_sword["skill_name"] == "Light Weapon"

    atk_medium_sword = get_weapon_attack_summary(
        {"category": "Swords", "size": "Medium", "damage": "2d8"},
        medium_sheet,
    )
    assert atk_medium_sword["is_light"] is False
    assert atk_medium_sword["finesse_applied"] is False
    assert atk_medium_sword["damage_mod"] == 0


def test_character_options_sections_and_caching() -> None:
    configure_database("sqlite://")
    init_db()
    clear_character_builder_options_cache()

    app = create_app(debug=False)
    client = TestClient(app)

    core_resp = client.get("/v1/api/characters/options?sections=core")
    assert core_resp.status_code == 200
    core_data = core_resp.json()
    assert set(core_data.keys()) == {"races", "classes", "skills"}

    deferred_resp = client.get("/v1/api/characters/options?sections=deferred")
    assert deferred_resp.status_code == 200
    deferred_data = deferred_resp.json()
    assert set(deferred_data.keys()) == {
        "technicks",
        "magick",
        "performances",
        "equipage",
    }

    bad_resp = client.get("/v1/api/characters/options?sections=invalid_section")
    assert bad_resp.status_code == 400

    # Verify cache returns isolated copies so mutating a response does not pollute cache
    with get_session() as session:
        first = get_character_builder_options(session, sections=["core"])
        first["races"].append({"id": 999, "name": "Mutated"})
        second = get_character_builder_options(session, sections=["core"])
        assert len(second["races"]) == 0


def test_spellbook_capacity_warnings_and_allow_uncommon_gear() -> None:
    sheet = calculate_character_sheet(
        {
            "level": 1,
            "attribute_method": "manual",
            "base_attributes": {
                "str": 10,
                "vit": 10,
                "agi": 10,
                "int": 12,
                "mnd": 10,
                "chr": 10,
            },
            "character_technicks": ["Arcane Study", "Bardic Study"],
            "spells": ["Fire", "Ice", "Bolt"],
            "performances": ["Heroic Ballad", "Lullaby", "March"],
            "allow_uncommon_gear": True,
            "equipment": [
                {
                    "name": "Runed Blade",
                    "category": "Swords",
                    "cost": "100",
                    "availability": "Uncommon",
                    "quantity": 1,
                    "equipped": True,
                }
            ],
        }
    )

    assert sheet["spellbook"]["max_spells_known"] == 2
    assert sheet["spellbook"]["max_performances_known"] == 2
    assert (
        "Selected 3 spell(s), exceeding Arcane Study limit of 2."
        in sheet["warnings"]
    )
    assert (
        "Selected 3 performance(s), exceeding Bardic Study limit of 2."
        in sheet["warnings"]
    )
    assert not any("Common gear" in w for w in sheet["warnings"])


def test_technick_and_talent_effects_framework_keyword_extraction() -> None:
    rogue_class = {
        "name": "Rogue",
        "hit_points": "Rogues begin with 24+Vit. Every level gain 5+Vit.",
        "mana_points": "Rogues begin with 4+Mnd. Every level gain 1+Mnd.",
        "defence_bonuses": "+2 Ref, +1 Fort.",
        "initiative": "1d6",
        "starting_gold": "750 gp",
        "talent_trees": [
            {
                "name": "Shadow",
                "talents": [
                    {
                        "name": "Ghost Step",
                        "description": (
                            "Your base speed increases by 2 squares and you gain a +2 bonus to Stealth checks."
                        ),
                    },
                    {
                        "name": "Ambush Guard",
                        "description": "While flanking, you gain a +3 bonus to Ref defence.",
                    },
                ],
            }
        ],
    }

    sheet = calculate_character_sheet(
        {
            "level": 2,
            "attribute_method": "manual",
            "base_attributes": {
                "str": 10,
                "vit": 10,
                "agi": 14,
                "int": 10,
                "mnd": 10,
                "chr": 10,
            },
            "character_technicks": ["Iron Resolve", "HP Up"],
            "talents": ["Ghost Step", "Ambush Guard"],
        },
        class_dict=rogue_class,
        technicks_catalog=[
            {
                "name": "Iron Resolve",
                "description": "You gain a +2 bonus to Will defence and +2 DR.",
            }
        ],
    )

    assert sheet["stats"]["technick_hp_bonus"] == 7
    assert sheet["stats"]["defences"]["breakdown"]["technick"]["will"] == 2
    assert sheet["stats"]["damage_reduction"] == 2
    assert sheet["stats"]["speed"] == 8
    stealth = next(s for s in sheet["skills"]["list"] if s["name"] == "Stealth")
    assert stealth["breakdown"]["talent_bonus"] == 2
    assert sheet["stats"]["defences"]["breakdown"]["technick"]["ref"] == 0

    ambush = next(e for e in sheet["effects"] if e["source_name"] == "Ambush Guard")
    assert ambush["active"] is False
    assert "conditional:while" in ambush["keywords"]


def test_toggleable_situational_effects_and_weapon_bonuses() -> None:
    technicks_catalog = [
        {
            "name": "Acrobatic Strike",
            "description": (
                "You gain a +2 bonus to any melee attacks made against a target that you successfully juked past."
            ),
        },
        {
            "name": "Pack Mule",
            "description": "You gain a +4 bonus to your carrying capacity and +5 to Second Wind healing.",
        },
        {
            "name": "Deadly Aim",
            "description": "You gain a +3 bonus to ranged weapon damage rolls.",
        },
    ]

    base_build = {
        "level": 2,
        "attribute_method": "manual",
        "base_attributes": {
            "str": 12,
            "vit": 10,
            "agi": 14,
            "int": 14,
            "mnd": 10,
            "chr": 10,
        },
        "character_technicks": [
            "Acrobatic Strike",
            "Pack Mule",
            "Deadly Aim",
            "Arcane Study",
        ],
    }

    inactive_sheet = calculate_character_sheet(
        base_build, technicks_catalog=technicks_catalog
    )
    acro = next(
        e for e in inactive_sheet["effects"] if e["source_name"] == "Acrobatic Strike"
    )
    assert acro["id"] == "technick:acrobatic-strike:melee_attack"
    assert acro["toggleable"] is True
    assert acro["active"] is False
    assert inactive_sheet["equipment"]["bulk_limit"] == 10
    assert any(e["source_name"] == "Arcane Study" for e in inactive_sheet["effects"])

    sword = {"category": "Swords", "size": "Medium", "damage": "2d8"}
    bow = {"category": "Bows", "size": "Medium", "damage": "2d6"}
    sword_inactive = get_weapon_attack_summary(sword, inactive_sheet)
    bow_summary = get_weapon_attack_summary(bow, inactive_sheet)
    assert sword_inactive["effect_attack_bonus"] == 0
    assert bow_summary["effect_damage_bonus"] == 3

    active_sheet = calculate_character_sheet(
        {
            **base_build,
            "play_state": {
                "active_effect_ids": ["technick:acrobatic-strike:melee_attack"]
            },
        },
        technicks_catalog=technicks_catalog,
    )
    sword_active = get_weapon_attack_summary(sword, active_sheet)
    assert sword_active["effect_attack_bonus"] == 2
    assert sword_active["attack_mod"] == sword_inactive["attack_mod"] + 2
    assert "Acrobatic Strike: +2 Melee Atk" in sword_active["applied_weapon_effects"]

    preview = preview_entry_effects(source_type="technick", name="HP Up", level=4)
    assert preview[0]["label"] == "+9 Max HP"


def test_equipped_equipage_bonuses_meld_into_character_sheet() -> None:
    equipment = [
        {
            "name": "Blessed Ankh",
            "category": "Accessories",
            "cost": "200",
            "quantity": 1,
            "equipped": True,
            "description": "Increases your maximum HP by +10.",
        },
        {
            "name": "Talisman of Wisdom",
            "category": "Accessories",
            "cost": "500",
            "quantity": 1,
            "equipped": True,
            "description": "Increases your maximum MP by +15.",
        },
        {
            "name": "Battle Harness",
            "category": "Accessories",
            "cost": "200",
            "quantity": 1,
            "equipped": True,
            "description": "You gain a +2 bonus to your Break Threshold.",
        },
        {
            "name": "Scholar's Specs",
            "category": "Accessories",
            "cost": "400",
            "quantity": 1,
            "equipped": True,
            "description": "You gain a +2 bonus to Lore checks.",
        },
        {
            "name": "Seven-League Boots",
            "category": "Accessories",
            "cost": "800",
            "quantity": 1,
            "equipped": True,
            "description": "Your movement speed is increased by 2 squares.",
        },
        {
            "name": "Silver Spectacles",
            "category": "Accessories",
            "cost": "400",
            "quantity": 1,
            "equipped": True,
            "description": "You gain Dark Vision.",
        },
        {
            "name": "Steel Gorget",
            "category": "Accessories",
            "cost": "300",
            "quantity": 1,
            "equipped": True,
            "description": "While at or below 1/4 your maximum HP, you gain 5 DR.",
        },
        {
            "name": "Unequipped Ankh",
            "category": "Accessories",
            "cost": "200",
            "quantity": 1,
            "equipped": False,
            "description": "Increases your maximum HP by +10.",
        },
    ]

    base = calculate_character_sheet(
        {
            "level": 1,
            "attribute_method": "manual",
            "base_attributes": {
                "str": 10,
                "vit": 10,
                "agi": 10,
                "int": 10,
                "mnd": 10,
                "chr": 10,
            },
        }
    )
    geared = calculate_character_sheet(
        {
            "level": 1,
            "attribute_method": "manual",
            "base_attributes": {
                "str": 10,
                "vit": 10,
                "agi": 10,
                "int": 10,
                "mnd": 10,
                "chr": 10,
            },
            "equipment": equipment,
        }
    )

    assert geared["stats"]["max_hp"] == base["stats"]["max_hp"] + 10
    assert geared["stats"]["max_mp"] == base["stats"]["max_mp"] + 15
    assert geared["stats"]["break_threshold"] == base["stats"]["break_threshold"] + 2
    assert geared["stats"]["speed"] == base["stats"]["speed"] + 2
    assert "Dark Vision" in geared["stats"]["special_senses"]
    lore_arcane = next(
        s for s in geared["skills"]["list"] if s["name"] == "Lore (Arcane)"
    )
    assert lore_arcane["breakdown"]["technick_bonus"] == 2
    assert geared["stats"]["damage_reduction"] == 0

    toggled = calculate_character_sheet(
        {
            "level": 1,
            "attribute_method": "manual",
            "base_attributes": {
                "str": 10,
                "vit": 10,
                "agi": 10,
                "int": 10,
                "mnd": 10,
                "chr": 10,
            },
            "equipment": equipment,
            "play_state": {"active_effect_ids": ["equipage:steel-gorget:dr"]},
        }
    )
    assert toggled["stats"]["damage_reduction"] == 5
