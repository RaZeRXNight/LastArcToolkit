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
