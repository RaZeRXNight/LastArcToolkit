"""Tests for manual attributes, Light Weapon / Weapon Finesse rules, and options loading optimization."""

from __future__ import annotations

from fastapi.testclient import TestClient

from lastarctoolkit.database import configure_database, get_session, init_db
from lastarctoolkit.database.query.character import (
    clear_character_builder_options_cache,
    get_character_builder_options,
)
from lastarctoolkit.shared.character_logic import (
    LEVEL_XP_THRESHOLDS,
    calculate_character_sheet,
    calculate_xp_progress,
    classify_weapon_for_wielder,
    get_weapon_attack_summary,
    xp_threshold_for_level,
)
from lastarctoolkit.shared.effects_engine import (
    _equipage_source_key,
    preview_entry_effects,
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
        "aeons",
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

    gorget_eff = next(e for e in geared["effects"] if e["source_name"] == "Steel Gorget")
    assert gorget_eff["toggleable"] is True
    assert gorget_eff["active"] is False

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
            "play_state": {"active_effect_ids": [gorget_eff["id"]]},
        }
    )
    assert toggled["stats"]["damage_reduction"] == 5


def test_review_fixes_clause_conditionals_immunities_mp_cost_and_weapon_scoping() -> None:
    sheet = calculate_character_sheet(
        {
            "level": 2,
            "attribute_method": "manual",
            "base_attributes": {
                "str": 12,
                "vit": 10,
                "agi": 12,
                "int": 10,
                "mnd": 10,
                "chr": 10,
            },
            "character_technicks": ["Arcane Strike", "Wind Recovery", "Master Duelist"],
            "equipment": [
                {
                    "id": 501,
                    "name": "Runed Blade",
                    "category": "Swords",
                    "size": "Medium",
                    "damage": "2d8",
                    "quantity": 1,
                    "equipped": True,
                    "description": "You gain a +2 bonus to melee attack rolls and +2 bonus to melee damage.",
                },
                {
                    "id": 502,
                    "name": "Iron Sword",
                    "category": "Swords",
                    "size": "Medium",
                    "damage": "2d8",
                    "quantity": 1,
                    "equipped": True,
                    "description": "A standard iron blade.",
                },
                {
                    "id": 503,
                    "name": "Dragon Robes",
                    "category": "Mystic Armour",
                    "quantity": 1,
                    "equipped": True,
                    "description": "You gain immunity to poison, sleep, and paralysis. While flanking, you gain +2 DR.",
                },
            ],
        },
        technicks_catalog=[
            {
                "name": "Arcane Strike",
                "description": "Spend 5 MP to deal extra damage on your next hit.",
            },
            {
                "name": "Wind Recovery",
                "description": "You gain +5 extra Second Wind healing.",
            },
            {
                "name": "Master Duelist",
                "description": "You gain a +1 bonus to attack rolls and a +2 bonus to melee attack rolls.",
            },
        ],
    )

    assert not any(
        e["source_name"] == "Arcane Strike" and e["target"] == "mp"
        for e in sheet["effects"]
    )
    assert sheet["stats"]["second_wind_uses"] == 1
    robe_immunities = [
        e
        for e in sheet["effects"]
        if e["source_name"] == "Dragon Robes" and e["target"] == "immunity"
    ]
    assert len(robe_immunities) == 3
    assert all(e["active"] and not e["toggleable"] for e in robe_immunities)
    robe_dr = next(
        e
        for e in sheet["effects"]
        if e["source_name"] == "Dragon Robes" and e["target"] == "dr"
    )
    assert robe_dr["active"] is False
    assert robe_dr["toggleable"] is True

    runed_atk = get_weapon_attack_summary(
        {"id": 501, "name": "Runed Blade", "category": "Swords", "size": "Medium", "damage": "2d8"},
        sheet,
    )
    iron_atk = get_weapon_attack_summary(
        {"id": 502, "name": "Iron Sword", "category": "Swords", "size": "Medium", "damage": "2d8"},
        sheet,
    )
    assert runed_atk["effect_attack_bonus"] == 5
    assert runed_atk["effect_damage_bonus"] == 2
    assert iron_atk["effect_attack_bonus"] == 3
    assert iron_atk["effect_damage_bonus"] == 0


def test_xp_progression_thresholds_and_level_up_detection() -> None:
    assert LEVEL_XP_THRESHOLDS[1] == 0
    assert LEVEL_XP_THRESHOLDS[2] == 1000
    assert LEVEL_XP_THRESHOLDS[3] == 3000
    assert LEVEL_XP_THRESHOLDS[4] == 6000
    assert LEVEL_XP_THRESHOLDS[5] == 10000
    assert LEVEL_XP_THRESHOLDS[10] == 45000
    assert LEVEL_XP_THRESHOLDS[20] == 190000
    assert xp_threshold_for_level(20) == 190000

    # Default XP for a level 3 character starts at level 3 base (3,000)
    lv3_default = calculate_xp_progress(3)
    assert lv3_default["xp_current"] == 3000
    assert lv3_default["current_level_xp"] == 3000
    assert lv3_default["next_level"] == 4
    assert lv3_default["next_level_xp"] == 6000
    assert lv3_default["xp_to_next_level"] == 3000
    assert lv3_default["progress_percent"] == 0
    assert lv3_default["can_level_up"] is False
    assert lv3_default["eligible_level"] == 3
    assert lv3_default["levels_available"] == 0

    # Mid-level progress
    lv1_mid = calculate_xp_progress(1, 500)
    assert lv1_mid["progress_percent"] == 50
    assert lv1_mid["xp_to_next_level"] == 500
    assert lv1_mid["can_level_up"] is False

    # Surpassing single threshold
    lv1_ready = calculate_xp_progress(1, 1000)
    assert lv1_ready["can_level_up"] is True
    assert lv1_ready["eligible_level"] == 2
    assert lv1_ready["levels_available"] == 1
    assert lv1_ready["xp_to_next_level"] == 0
    assert lv1_ready["progress_percent"] == 100

    # Surpassing multiple thresholds
    lv1_multi = calculate_xp_progress(1, 6500)
    assert lv1_multi["can_level_up"] is True
    assert lv1_multi["eligible_level"] == 4
    assert lv1_multi["levels_available"] == 3

    # Max level (Lv 20)
    lv20 = calculate_xp_progress(20, 200000)
    assert lv20["is_max_level"] is True
    assert lv20["next_level"] is None
    assert lv20["next_level_xp"] is None
    assert lv20["can_level_up"] is False
    assert lv20["progress_percent"] == 100

    # Sheet integration
    sheet = calculate_character_sheet(
        {"level": 1, "play_state": {"xp_current": 1250}}
    )
    assert sheet["play_state"]["xp_current"] == 1250
    assert sheet["progression"]["can_level_up"] is True
    assert sheet["progression"]["eligible_level"] == 2


def test_xp_tracking_persists_via_characters_api() -> None:
    configure_database("sqlite://")
    init_db()
    clear_character_builder_options_cache()
    app = create_app()
    client = TestClient(app)

    sign_up = client.post(
        "/v1/api/auth/sign-up/email",
        json={
            "name": "XP Tester",
            "email": "xp.tester@example.com",
            "password": "secure-password-123",
        },
    )
    assert sign_up.status_code in (200, 201)

    created = client.post(
        "/v1/api/characters",
        json={
            "name": "Kael",
            "level": 1,
            "data": {"play_state": {"xp_current": 400}},
        },
    )
    assert created.status_code == 201
    char = created.json()
    assert char["computed"]["play_state"]["xp_current"] == 400
    assert char["computed"]["progression"]["can_level_up"] is False
    assert char["computed"]["progression"]["xp_to_next_level"] == 600

    # Award XP past the Lv 2 threshold (1,000 XP)
    patched = client.patch(
        f"/v1/api/characters/{char['id']}",
        json={"data": {"play_state": {"xp_current": 1200}}},
    )
    assert patched.status_code == 200
    updated = patched.json()
    assert updated["computed"]["play_state"]["xp_current"] == 1200
    assert updated["computed"]["progression"]["can_level_up"] is True
    assert updated["computed"]["progression"]["eligible_level"] == 2
    assert updated["computed"]["progression"]["levels_available"] == 1

    # Level up to Lv 2 while keeping 1,200 XP
    leveled = client.patch(
        f"/v1/api/characters/{char['id']}",
        json={
            "level": 2,
            "data": {"play_state": {"xp_current": 1200}},
        },
    )
    assert leveled.status_code == 200
    lv2 = leveled.json()
    assert lv2["level"] == 2
    assert lv2["computed"]["progression"]["can_level_up"] is False
    assert lv2["computed"]["progression"]["next_level"] == 3
    assert lv2["computed"]["progression"]["next_level_xp"] == 3000
    assert lv2["computed"]["progression"]["xp_to_next_level"] == 1800


def test_multiclassing_last_arc_rules() -> None:
    warrior = {
        "id": 1,
        "name": "Warrior",
        "hit_points": "Warriors begin play at 1st level with 30+Vit. At every level thereafter, gain 6+Vit.",
        "mana_points": "Warriors begin play at 1st level with 6+Mnd. At every level thereafter, gain 2+Mnd.",
        "defence_bonuses": "+2 Fortitude, +1 Will.",
        "initiative": "1d8",
        "starting_gold": "1,000 gp",
        "class_skills": {
            "trained": "6 + Int modifier",
            "skills": ["1-Handed", "2-Handed", "Athletics", "Ride"],
        },
        "starting_technicks": [
            "Armour Proficiency (Light)",
            "Armour Proficiency (Heavy)",
            "Weapon Proficiency (Swords)",
        ],
        "bonus_technicks": ["Power Attack", "Toughness"],
        "talent_trees": [
            {
                "name": "Fighter",
                "talents": [
                    {"name": "Weapon Specialization", "description": "Focus on arms."},
                    {"name": "Battle Stance", "description": "Steady stance."},
                ],
            }
        ],
    }
    initiate = {
        "id": 2,
        "name": "Initiate",
        "hit_points": "Initiates begin play at 1st level with 18+Vit. At every level thereafter, gain 4+Vit.",
        "mana_points": "Initiates begin play at 1st level with 12+Mnd. At every level thereafter, gain 3+Mnd.",
        "defence_bonuses": "+1 Fortitude, +2 Will.",
        "initiative": "1d10",
        "starting_gold": "500 gp",
        "class_skills": {
            "trained": "4 + Int modifier",
            "skills": ["Lore (Mystic)", "Medicine", "Spellcraft"],
        },
        "starting_technicks": ["Armour Proficiency (Mystic)", "Arcane Study"],
        "bonus_technicks": ["Channel", "MP Up"],
        "talent_trees": [
            {
                "name": "Cleric",
                "talents": [
                    {"name": "Divine Grace", "description": "Blessing."},
                    {"name": "Healing Light", "description": "Mend wounds."},
                ],
            }
        ],
    }

    # Eldin: Warrior 4 / Initiate 3 -> Character Level 7
    sheet = calculate_character_sheet(
        {
            "level": 7,
            "attribute_method": "manual",
            "base_attributes": {
                "str": 14,
                "vit": 12,  # +1
                "agi": 10,  # +0
                "int": 12,  # +1
                "mnd": 14,  # +2
                "chr": 10,  # +0
            },
            "classes": [
                {"class_id": 1, "class_name": "Warrior", "level": 4},
                {
                    "class_id": 2,
                    "class_name": "Initiate",
                    "level": 3,
                    "starting_technick_choice": "Arcane Study",
                },
            ],
            "talents": ["Weapon Specialization", "Battle Stance", "Divine Grace"],
        },
        class_dict=warrior,
        class_dicts=[warrior, initiate],
    )

    assert sheet["level"] == 7
    assert sheet["is_multiclass"] is True
    assert sheet["class_summary"] == "Warrior 4 / Initiate 3"

    # HP: Warrior Lv1 (30+1=31) + 3*(6+1=7) + Initiate 3*(4+1=5) = 31 + 21 + 15 = 67
    assert sheet["stats"]["max_hp"] == 67
    # MP: Warrior Lv1 (6+2=8) + 3*(2+2=4) + Initiate 3*(3+2=5) = 8 + 12 + 15 = 35
    assert sheet["stats"]["max_mp"] == 35

    # Defences: max(Warrior +2 Fort/+1 Will, Initiate +1 Fort/+2 Will) -> Ref 0, Fort +2, Will +2
    assert sheet["stats"]["defences"]["breakdown"]["class"] == {
        "ref": 0,
        "fort": 2,
        "will": 2,
    }

    # Initiative: uses base/primary (starting) class die (Warrior 1d8, ignoring multiclass Initiate 1d10)
    assert sheet["stats"]["init_die"] == "d8"

    # Skills: Starting class slots only (Warrior 6 + Int 1 = 7), but Initiate's Medicine is now a class skill
    assert sheet["skills"]["slots_total"] == 7
    med_skill = next(s for s in sheet["skills"]["list"] if s["name"] == "Medicine")
    assert med_skill["class_skill"] is True

    # Starting Technicks: all 3 Warrior starting + 1 chosen Initiate ("Arcane Study")
    assert "Arcane Study" in sheet["technicks"]["starting"]
    assert "Armour Proficiency (Mystic)" not in sheet["technicks"]["starting"]
    # Unchosen Initiate starting technick becomes a Class Bonus Technick
    assert "Armour Proficiency (Mystic)" in sheet["technicks"]["bonus_pool"]

    # Character Technicks: odd character levels (1, 3, 5, 7) -> 4
    assert sheet["technicks"]["character_slots_total"] == 4
    # Class Bonus Technicks: Warrior Lv4 (2) + Initiate Lv3 (1) -> 3
    assert sheet["technicks"]["class_bonus_slots_total"] == 3
    # Talents: Warrior Lv4 (odd 1,3 -> 2) + Initiate Lv3 (odd 1,3 -> 2) -> 4
    assert sheet["talents"]["slots_total"] == 4
    assert sheet["talents"]["by_class"][0]["selected_count"] == 2
    assert sheet["talents"]["by_class"][1]["selected_count"] == 1

    # Rulebook check: minimum 1 MP/level even with negative Mnd modifier, Lv 1 multiclass bonus pool gating,
    # and multiclass starting technick prerequisite validation
    kress = calculate_character_sheet(
        {
            "level": 3,
            "attribute_method": "manual",
            "base_attributes": {
                "str": 14,
                "vit": 10,
                "agi": 10,
                "int": 10,
                "mnd": 6,  # -2 modifier -> Warrior 2 + (-2) = 0 -> min 1 MP/level!
                "chr": 10,
            },
            "classes": [
                {"class_id": 1, "class_name": "Warrior", "level": 2},
                {
                    "class_id": 2,
                    "class_name": "Initiate",
                    "level": 1,
                    "starting_technick_choice": "Arcane Study",
                },
            ],
        },
        class_dict=warrior,
        class_dicts=[warrior, initiate],
        technicks_catalog=[
            {"name": "Arcane Study", "prerequisites": ["Mnd 13"]},
            {"name": "Armour Proficiency (Mystic)", "prerequisites": []},
        ],
    )
    # MP: Warrior Lv1 (6 + -2 = 4) + Warrior Lv2 (max(1, 2 + -2) = 1) + Initiate Lv1 (max(1, 3 + -2) = 1) = 6
    assert kress["stats"]["max_mp"] == 6
    # Warrior Lv2 has 1 bonus technick slot; Initiate Lv1 has 0 -> Initiate's bonus/unchosen technicks are NOT in bonus_pool yet
    assert kress["technicks"]["class_bonus_slots_total"] == 1
    assert "Power Attack" in kress["technicks"]["bonus_pool"]
    assert "Channel" not in kress["technicks"]["bonus_pool"]
    assert "Armour Proficiency (Mystic)" not in kress["technicks"]["bonus_pool"]
    # Talents: Warrior Lv2 (1) + Initiate Lv1 (1) = 2
    assert kress["talents"]["slots_total"] == 2
    # Prerequisite warning for Arcane Study (requires Mnd 13, Kress has Mnd 6)
    assert any(
        "Arcane Study" in w and "prerequisites" in w for w in kress["warnings"]
    )

    # Reverse class order: Initiate primary (1d10) + Warrior multiclass (1d8) -> d10
    # and Improved Initiative steps down from the primary class's die (d10 -> d8)
    initiate_primary = calculate_character_sheet(
        {
            "level": 3,
            "attribute_method": "manual",
            "base_attributes": {
                "str": 12,
                "vit": 12,
                "agi": 10,
                "int": 10,
                "mnd": 14,
                "chr": 10,
            },
            "classes": [
                {"class_id": 2, "class_name": "Initiate", "level": 2},
                {"class_id": 1, "class_name": "Warrior", "level": 1},
            ],
        },
        class_dict=initiate,
        class_dicts=[initiate, warrior],
    )
    assert initiate_primary["stats"]["init_die"] == "d10"

    initiate_primary_improved = calculate_character_sheet(
        {
            "level": 3,
            "attribute_method": "manual",
            "base_attributes": {
                "str": 12,
                "vit": 12,
                "agi": 10,
                "int": 10,
                "mnd": 14,
                "chr": 10,
            },
            "classes": [
                {"class_id": 2, "class_name": "Initiate", "level": 2},
                {"class_id": 1, "class_name": "Warrior", "level": 1},
            ],
            "character_technicks": ["Improved Initiative"],
        },
        class_dict=initiate,
        class_dicts=[initiate, warrior],
    )
    assert initiate_primary_improved["stats"]["init_die"] == "d8"


def test_review_fixes_character_and_effects_parity() -> None:
    import pytest

    from lastarctoolkit.database.query.auth import create_user_with_password
    from lastarctoolkit.database.query.book import create_book
    from lastarctoolkit.database.query.character import (
        character_to_dict,
        create_character,
        update_character,
    )
    from lastarctoolkit.database.query.class_ import create_class

    # 1. Shared non-ASCII Ward emoji equipage source key (matches frontend getEquipageSourceKey)
    assert _equipage_source_key({"name": "Ward 🛡", "category": "Accessories"}) == "ward-200231ee"

    # 2. Reject > 20 distinct classes before stat calculation
    with pytest.raises(ValueError, match="distinct classes"):
        calculate_character_sheet(
            {
                "level": 20,
                "classes": [
                    {"class_id": idx + 1, "class_name": f"Class {idx + 1}", "level": 1}
                    for idx in range(21)
                ],
            }
        )

    # 3. US-spelling "Heavy Armor" selected as equipped_armour and secondary armor excluded
    armor_sheet = calculate_character_sheet(
        {
            "level": 2,
            "attribute_method": "manual",
            "base_attributes": {
                "str": 12,
                "vit": 10,
                "agi": 12,
                "int": 10,
                "mnd": 10,
                "chr": 10,
            },
            "equipment": [
                {
                    "id": 601,
                    "name": "Aegis Plate",
                    "category": "Heavy Armor",
                    "reflex_bonus": "+1",
                    "damage_reduction": "4",
                    "quantity": 1,
                    "equipped": True,
                    "description": "You gain +2 to Fortitude Defence.",
                },
                {
                    "id": 602,
                    "name": "Backup Mail",
                    "category": "Light Armor",
                    "reflex_bonus": "+2",
                    "damage_reduction": "1",
                    "quantity": 1,
                    "equipped": True,
                    "description": "You gain +3 to Will Defence.",
                },
            ],
        }
    )
    assert armor_sheet["equipment"]["equipped_armour"]["name"] == "Aegis Plate"
    assert any(
        e["source_name"] == "Aegis Plate" and e["target"] == "fort"
        for e in armor_sheet["effects"]
    )
    assert not any(e["source_name"] == "Backup Mail" for e in armor_sheet["effects"])

    # 4. Per-class bonus technick pool & capacity assignment validation
    cls_a = {"id": 21, "name": "Blade", "bonus_technicks": ["Power Attack", "Cleave"]}
    cls_b = {"id": 22, "name": "Sage", "bonus_technicks": ["MP Up", "Spell Focus"]}
    bad_pool = calculate_character_sheet(
        {
            "level": 4,
            "classes": [
                {"class_id": 21, "class_name": "Blade", "level": 2},
                {"class_id": 22, "class_name": "Sage", "level": 2},
            ],
            "class_bonus_technicks": ["Power Attack", "Cleave"],
        },
        class_dict=cls_a,
        class_dicts=[cls_a, cls_b],
    )
    assert bad_pool["technicks"]["class_bonus_slots_total"] == 2
    assert any("each class's bonus technick pool" in w for w in bad_pool["warnings"])

    ok_pool = calculate_character_sheet(
        {
            "level": 4,
            "classes": [
                {"class_id": 21, "class_name": "Blade", "level": 2},
                {"class_id": 22, "class_name": "Sage", "level": 2},
            ],
            "class_bonus_technicks": ["Power Attack", "MP Up"],
        },
        class_dict=cls_a,
        class_dicts=[cls_a, cls_b],
    )
    assert not any("each class's bonus technick pool" in w for w in ok_pool["warnings"])

    # 5. Effects engine: distinct passive + conditional grants, immunity stopping before grant, Max MP grant + spend clause
    effects = preview_entry_effects(
        source_type="equipage",
        name="Ward 🛡",
        description=(
            "You gain +1 to Reflex Defence. While flanking, you gain +2 to Reflex Defence. "
            "You gain immunity to Poison and Blind and you gain +2 DR. "
            "You gain +5 Max MP, and you may spend 2 MP to reroll."
        ),
    )
    ref_effects = [e for e in effects if e["target"] == "ref"]
    assert len(ref_effects) == 2
    assert len({e["id"] for e in ref_effects}) == 2
    assert any(e["active"] and not e["toggleable"] and e["value"] == 1 for e in ref_effects)
    assert any(not e["active"] and e["toggleable"] and e["value"] == 2 for e in ref_effects)

    imm_effects = [e for e in effects if e["target"] == "immunity"]
    assert [e["skill_name"].lower() for e in imm_effects] == ["poison", "blind"]
    assert any(e["target"] == "dr" and e["value"] == 2 for e in effects)
    assert any(e["target"] == "mp" and e["value"] == 5 for e in effects)

    spend_only = preview_entry_effects(
        source_type="technick",
        name="Mana Burn",
        description="Spend 4 MP to deal fire damage.",
    )
    assert not any(e["target"] == "mp" for e in spend_only)

    # 6. DB & API checks: same-name classes from two books, PATCH scalar guard, quick-create equipment HP, /calculate validation
    configure_database("sqlite://")
    init_db()
    clear_character_builder_options_cache()

    with get_session() as session:
        user = create_user_with_password(
            session, email="review@example.com", password="secret-password"
        )
        book1 = create_book(session, name="Core Book")
        book2 = create_book(session, name="Supplement Book")
        c1 = create_class(
            session,
            book1,
            {
                "name": "Warrior",
                "hit_points": "Warriors begin play at 1st level with 30+Vit. At every level thereafter, gain 6+Vit.",
                "mana_points": "Warriors begin play at 1st level with 6+Mnd. At every level thereafter, gain 2+Mnd.",
                "initiative": "1d8",
            },
        )
        c2 = create_class(
            session,
            book2,
            {
                "name": "Warrior",
                "hit_points": "Warriors begin play at 1st level with 20+Vit. At every level thereafter, gain 10+Vit.",
                "mana_points": "Warriors begin play at 1st level with 6+Mnd. At every level thereafter, gain 2+Mnd.",
                "initiative": "1d10",
            },
        )
        session.flush()

        # Quick-create character with data.equipment preserves custom max_hp + equipage_hp_bonus
        quick = create_character(
            session,
            user,
            {
                "name": "Quick Hero",
                "level": 2,
                "max_hp": 45,
                "max_mp": 12,
                "data": {
                    "equipment": [
                        {
                            "name": "Blessed Ankh",
                            "category": "Accessories",
                            "quantity": 1,
                            "equipped": True,
                            "description": "You gain +5 Max HP.",
                        }
                    ]
                },
            },
        )
        session.flush()
        quick_dict = character_to_dict(quick, viewer_user_id=user.id)
        assert quick_dict["computed"]["stats"]["max_hp"] == 50

        # Scalar-only update works on record without data.classes
        update_character(session, quick, {"level": 3})
        assert quick.level == 3

        # Multiclass character with two same-name classes from distinct books keeps both by ID
        mc_char = create_character(
            session,
            user,
            {
                "name": "Dual Warrior",
                "level": 3,
                "class_id": c1.id,
                "data": {
                    "attribute_method": "manual",
                    "base_attributes": {
                        "str": 10,
                        "vit": 10,
                        "agi": 10,
                        "int": 10,
                        "mnd": 10,
                        "chr": 10,
                    },
                    "classes": [
                        {"class_id": c1.id, "class_name": "Warrior", "level": 2},
                        {"class_id": c2.id, "class_name": "Warrior", "level": 1},
                    ],
                },
            },
        )
        session.flush()
        mc_dict = character_to_dict(mc_char, viewer_user_id=user.id)
        assert len(mc_dict["computed"]["classes"]) == 2
        # Lv1 c1 (30) + Lv2 c1 (6) + Lv1 c2 (10) = 46 (proves c2's distinct rules matched by ID!)
        assert mc_dict["computed"]["stats"]["max_hp"] == 46
        # Primary class initiative die (c1: 1d8) wins over multiclass (c2: 1d10)
        assert mc_dict["computed"]["stats"]["init_die"] == "d8"
        assert mc_dict["init_bonus"] == "d8"

        # Pre-existing builder character with stale stored init_bonus still serializes primary class init_die
        mc_char.init_bonus = "d10"
        session.flush()
        stale_mc_dict = character_to_dict(mc_char, viewer_user_id=user.id)
        assert stale_mc_dict["init_bonus"] == "d8"
        assert stale_mc_dict["computed"]["stats"]["init_die"] == "d8"

        # Scalar-only level or class_id patch rejected when data.classes exists
        with pytest.raises(ValueError, match="data.classes"):
            update_character(session, mc_char, {"level": 5})
        with pytest.raises(ValueError, match="data.classes"):
            update_character(session, mc_char, {"class_id": c2.id})
        session.commit()
        c1_id, c2_id = c1.id, c2.id

    app = create_app()
    client = TestClient(app)

    # /calculate rejects invalid multiclass IDs with HTTP 400
    for bad_id in ("abc", {"nested": 1}, True):
        resp = client.post(
            "/v1/api/characters/calculate",
            json={"level": 2, "classes": [{"class_id": bad_id, "level": 2}]},
        )
        assert resp.status_code == 400

    # /calculate preserves requested class_id on multiclass rule dicts so same-name classes resolve by ID
    calc_resp = client.post(
        "/v1/api/characters/calculate",
        json={
            "level": 3,
            "class_id": c1_id,
            "attribute_method": "manual",
            "base_attributes": {
                "str": 10,
                "vit": 10,
                "agi": 10,
                "int": 10,
                "mnd": 10,
                "chr": 10,
            },
            "classes": [
                {"class_id": c1_id, "class_name": "Warrior", "level": 2},
                {"class_id": c2_id, "class_name": "Warrior", "level": 1},
            ],
        },
    )
    assert calc_resp.status_code == 200
    assert calc_resp.json()["stats"]["max_hp"] == 46

    # /calculate rejects >20 distinct classes with HTTP 400
    too_many_resp = client.post(
        "/v1/api/characters/calculate",
        json={
            "level": 20,
            "classes": [
                {"class_name": f"Class {idx}", "level": 1} for idx in range(21)
            ],
        },
    )
    assert too_many_resp.status_code == 400


def test_character_options_multi_source_filtering() -> None:
    """GET /v1/api/characters/options supports repeatable/comma source_id and sources=none."""

    from lastarctoolkit.database.query.book import create_book
    from lastarctoolkit.database.query.character import (
        clear_character_builder_options_cache,
    )
    from lastarctoolkit.database.query.class_ import create_class

    configure_database("sqlite://")
    init_db()
    clear_character_builder_options_cache()

    with get_session() as session:
        book1 = create_book(session, name="Rules Cyclopedia")
        book2 = create_book(session, name="Atlas & Gazetteer")
        book3 = create_book(session, name="Unused Supplement")
        create_class(session, book1, {"name": "Rogue", "initiative": "1d6"})
        create_class(session, book2, {"name": "Warden", "initiative": "1d8"})
        create_class(session, book3, {"name": "Chronomancer", "initiative": "1d10"})
        session.commit()
        b1, b2 = str(book1.uuid), str(book2.uuid)

    app = create_app()
    client = TestClient(app)

    # All sources
    all_resp = client.get("/v1/api/characters/options?sections=classes")
    assert all_resp.status_code == 200
    assert {c["name"] for c in all_resp.json()["classes"]} == {
        "Rogue",
        "Warden",
        "Chronomancer",
    }

    # Repeatable source_id
    multi_resp = client.get(
        f"/v1/api/characters/options?sections=classes&source_id={b1}&source_id={b2}"
    )
    assert multi_resp.status_code == 200
    assert {c["name"] for c in multi_resp.json()["classes"]} == {"Rogue", "Warden"}

    # Comma-separated source_id
    comma_resp = client.get(
        f"/v1/api/characters/options?sections=classes&source_id={b1},{b2}"
    )
    assert comma_resp.status_code == 200
    assert {c["name"] for c in comma_resp.json()["classes"]} == {"Rogue", "Warden"}

    # Explicit sources=none
    none_resp = client.get("/v1/api/characters/options?sections=classes&sources=none")
    assert none_resp.status_code == 200
    assert none_resp.json()["classes"] == []

    # Validation errors
    assert (
        client.get("/v1/api/characters/options?source_id=not-a-uuid").status_code == 400
    )
    assert (
        client.get("/v1/api/characters/options?sources=invalid").status_code == 400
    )


def test_shield_size_proficiency_bulk_and_block_rules() -> None:
    """Verify Last Arc shield size skills, STR 15 rule, bulk, attack_bonus, and proficiency penalties."""

    from lastarctoolkit.shared.character_logic import (
        calculate_character_sheet,
        classify_shield_for_wielder,
        get_shield_block_summary,
    )

    # 1. Medium wielder classifications
    pelta = classify_shield_for_wielder({"size": "Tiny"}, "Medium", 10)
    assert pelta["size_class"] == "light"
    assert pelta["must_use_light_skill"] is True
    assert pelta["allowed_skills"] == ["Light Weapon"]
    assert pelta["bulk"] == 0.1
    assert pelta["hands_required"] == 1

    targe = classify_shield_for_wielder({"size": "Small"}, "Medium", 10)
    assert targe["size_class"] == "light"
    assert targe["must_use_light_skill"] is False
    assert targe["allowed_skills"] == ["Light Weapon", "1-Handed"]
    assert targe["bulk"] == 0.1
    assert targe["hands_required"] == 1

    heater = classify_shield_for_wielder({"size": "Medium"}, "Medium", 10)
    assert heater["size_class"] == "standard"
    assert heater["allowed_skills"] == ["1-Handed"]
    assert heater["bulk"] == 1.0
    assert heater["hands_required"] == 1

    war_door_low_str = classify_shield_for_wielder({"size": "Large"}, "Medium", 14)
    assert war_door_low_str["size_class"] == "heavy"
    assert war_door_low_str["can_use_one_handed_with_str"] is False
    assert war_door_low_str["allowed_skills"] == ["2-Handed"]
    assert war_door_low_str["bulk"] == 2.0
    assert war_door_low_str["hands_required"] == 2

    war_door_high_str = classify_shield_for_wielder({"size": "Large"}, "Medium", 15)
    assert war_door_high_str["size_class"] == "heavy"
    assert war_door_high_str["can_use_one_handed_with_str"] is True
    assert war_door_high_str["allowed_skills"] == ["1-Handed", "2-Handed"]
    assert war_door_high_str["bulk"] == 2.0
    assert war_door_high_str["hands_required"] == 1

    # 2. Proficient warrior with Heavy Shield (+2 War-Door) and STR 16
    prof_sheet = calculate_character_sheet(
        {
            "level": 4,
            "attribute_method": "manual",
            "base_attributes": {
                "str": 16,
                "vit": 12,
                "agi": 10,
                "int": 10,
                "mnd": 10,
                "chr": 10,
            },
            "trained_skills": ["1-Handed"],
            "character_technicks": ["Shield Proficiency"],
            "equipment": [
                {
                    "name": "War-Door",
                    "category": "Shields",
                    "cost": "7,300",
                    "attack_bonus": "+2",
                    "size": "Large",
                    "equipped": True,
                }
            ],
        }
    )
    assert prof_sheet["equipment"]["shield_proficient"] is True
    assert prof_sheet["equipment"]["bulk_total"] == 2.0
    shd_block = prof_sheet["equipment"]["equipped_shield_block"]
    assert shd_block is not None
    assert shd_block["size_class"] == "heavy"
    assert shd_block["proficient"] is True
    assert shd_block["proficiency_penalty"] == 0
    assert shd_block["cumulative_block_penalty"] == -5
    assert shd_block["skill_name"] == "1-Handed"
    # floor(4/2)=2 + Str(+3) + Trained(+5) + Shield(+2) = +12
    assert shd_block["block_mod"] == 12
    assert shd_block["consecutive_block_mods"] == [12, 7, 2]

    # Switching preferred skill to 2-Handed uses untrained 2-Handed: 2 + 3 + 0 + 2 = +7
    alt_block = get_shield_block_summary(
        prof_sheet["equipment"]["equipped_shield"],
        prof_sheet,
        preferred_skill="2-Handed",
    )
    assert alt_block["skill_name"] == "2-Handed"
    assert alt_block["block_mod"] == 7

    # 3. Non-proficient character with Light Shield (Bronze Pelta, Tiny, -)
    unprof_sheet = calculate_character_sheet(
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
            "trained_skills": ["Light Weapon"],
            "equipment": [
                {
                    "name": "Bronze Pelta",
                    "category": "Shields",
                    "cost": "100",
                    "attack_bonus": "-",
                    "size": "Tiny",
                    "equipped": True,
                }
            ],
        }
    )
    assert unprof_sheet["equipment"]["shield_proficient"] is False
    assert unprof_sheet["equipment"]["bulk_total"] == 0.1
    unprof_block = unprof_sheet["equipment"]["equipped_shield_block"]
    assert unprof_block is not None
    assert unprof_block["size_class"] == "light"
    assert unprof_block["must_use_light_skill"] is True
    assert unprof_block["skill_name"] == "Light Weapon"
    assert unprof_block["proficiency_penalty"] == -5
    assert unprof_block["cumulative_block_penalty"] == -10
    # floor(2/2)=1 + Agi(+2) + Trained(+5) + Shield(0) - Non-prof(5) = +3
    assert unprof_block["block_mod"] == 3
    assert unprof_block["consecutive_block_mods"] == [3, -7, -17]


def test_oversized_str_15_one_handed_applies_to_larger_weapons_and_crossbows_but_not_bows() -> None:
    from lastarctoolkit.shared.character_logic import (
        classify_weapon_for_wielder,
        get_weapon_attack_summary,
        get_weapon_hands_required,
    )

    # Larger melee weapons (Swords, Polearms): 2H below 15 Str, 1H or 2H at 15+ Str
    greatsword_low = classify_weapon_for_wielder(
        {"category": "Swords", "size": "Large"}, "Medium", 14
    )
    assert greatsword_low["is_heavy"] is True
    assert greatsword_low["requires_str_15_for_1h"] is True
    assert greatsword_low["can_use_one_handed_with_str"] is False
    assert greatsword_low["allowed_skills"] == ["2-Handed"]
    assert greatsword_low["hands_required"] == 2

    greatsword_high = classify_weapon_for_wielder(
        {"category": "Swords", "size": "Large"}, "Medium", 15
    )
    assert greatsword_high["is_heavy"] is True
    assert greatsword_high["can_use_one_handed_with_str"] is True
    assert greatsword_high["allowed_skills"] == ["1-Handed", "2-Handed"]
    assert greatsword_high["hands_required"] == 1

    assert (
        get_weapon_hands_required({"category": "Polearms", "size": "Large"}, "Medium", 14)
        == 2
    )
    assert (
        get_weapon_hands_required({"category": "Polearms", "size": "Large"}, "Medium", 15)
        == 1
    )

    # Crossbows do not share the Bow 2-hand outlier rule
    assert (
        get_weapon_hands_required({"category": "Crossbows", "size": "Small"}, "Medium", 10)
        == 1
    )
    assert (
        get_weapon_hands_required({"category": "Crossbows", "size": "Medium"}, "Medium", 10)
        == 1
    )
    assert (
        get_weapon_hands_required({"category": "Crossbows", "size": "Large"}, "Medium", 14)
        == 2
    )
    assert (
        get_weapon_hands_required({"category": "Crossbows", "size": "Large"}, "Medium", 15)
        == 1
    )
    # Small wielder with Medium crossbow (1 size larger): 2H below 15 Str, 1H at 15+ Str
    assert (
        get_weapon_hands_required({"category": "Crossbows", "size": "Medium"}, "Small", 14)
        == 2
    )
    assert (
        get_weapon_hands_required({"category": "Crossbows", "size": "Medium"}, "Small", 15)
        == 1
    )

    # Bows are the only outlier: always 2-handed regardless of size or Strength
    bow_high_str = classify_weapon_for_wielder(
        {"category": "Bows", "size": "Medium"}, "Medium", 18
    )
    assert bow_high_str["hands_required"] == 2
    assert bow_high_str["can_use_one_handed_with_str"] is False
    assert bow_high_str["requires_str_15_for_1h"] is False
    assert (
        get_weapon_hands_required({"category": "Bows", "size": "Small"}, "Medium", 18) == 2
    )
    assert (
        get_weapon_hands_required({"category": "Bows", "size": "Large"}, "Medium", 18) == 2
    )

    # STR 16 character with Large Greatsword can toggle between 1-Handed (1x Str dmg) and 2-Handed (2x Str dmg)
    high_str_sheet = calculate_character_sheet(
        {
            "level": 4,
            "attribute_method": "manual",
            "base_attributes": {
                "str": 16,
                "vit": 12,
                "agi": 10,
                "int": 10,
                "mnd": 10,
                "chr": 10,
            },
            "trained_skills": ["1-Handed"],
        }
    )
    gs = {"name": "Greatsword", "category": "Swords", "size": "Large", "damage": "2d6"}
    as_1h = get_weapon_attack_summary(gs, high_str_sheet)
    assert as_1h["hands_required"] == 1
    assert as_1h["can_use_one_handed_with_str"] is True
    assert as_1h["allowed_skills"] == ["1-Handed", "2-Handed"]
    assert as_1h["skill_name"] == "1-Handed"
    assert as_1h["damage_mod"] == 3  # 1x Str

    as_2h = get_weapon_attack_summary(gs, high_str_sheet, preferred_skill="2-Handed")
    assert as_2h["skill_name"] == "2-Handed"
    assert as_2h["damage_mod"] == 6  # 2x Str


def test_dual_wield_penalties_and_technick_progression():
    from lastarctoolkit.shared.character_logic import (
        can_dual_wield_equipped_weapons,
        get_dual_wield_summary,
    )

    assert get_dual_wield_summary([]) == {
        "tier": 0,
        "technick_label": None,
        "penalty": -10,
    }
    assert get_dual_wield_summary(["Dual Wield I*"])["penalty"] == -5
    assert get_dual_wield_summary(["Dual Wield I", "Dual Wield II"])["penalty"] == -2
    assert (
        get_dual_wield_summary(["Dual Wield I", "Dual Wield II", "Dual Wield III"])[
            "penalty"
        ]
        == 0
    )

    longsword = {
        "id": 901,
        "name": "Longsword",
        "category": "Swords",
        "size": "Medium",
        "damage": "1d8",
        "quantity": 1,
        "equipped": True,
    }
    dagger = {
        "id": 902,
        "name": "Dagger",
        "category": "Knives",
        "size": "Tiny",
        "damage": "1d4",
        "quantity": 1,
        "equipped": True,
    }
    base_data = {
        "level": 6,
        "attribute_method": "manual",
        "base_attributes": {
            "str": 14,
            "vit": 12,
            "agi": 18,
            "int": 10,
            "mnd": 10,
            "chr": 10,
        },
        "trained_skills": ["1-Handed", "Light Weapon"],
        "equipment": [longsword, dagger],
        "play_state": {"dual_wielding": True},
    }

    sheet_base = calculate_character_sheet(base_data)
    assert can_dual_wield_equipped_weapons(sheet_base) is True
    assert sheet_base["play_state"]["dual_wielding"] is True

    sword_off = get_weapon_attack_summary(longsword, sheet_base, dual_wielding=False)
    sword_on = get_weapon_attack_summary(longsword, sheet_base, dual_wielding=True)
    dagger_off = get_weapon_attack_summary(dagger, sheet_base, dual_wielding=False)
    dagger_on = get_weapon_attack_summary(dagger, sheet_base, dual_wielding=True)

    assert sword_on["dual_wield_applied"] is True
    assert sword_on["dual_wield_penalty"] == -10
    assert sword_on["attack_mod"] == sword_off["attack_mod"] - 10
    assert dagger_on["attack_mod"] == dagger_off["attack_mod"] - 10

    sheet_dw1 = calculate_character_sheet(
        {**base_data, "character_technicks": ["Dual Wield I"]}
    )
    assert (
        get_weapon_attack_summary(longsword, sheet_dw1, dual_wielding=True)[
            "attack_mod"
        ]
        == sword_off["attack_mod"] - 5
    )

    sheet_dw2 = calculate_character_sheet(
        {**base_data, "character_technicks": ["Dual Wield I", "Dual Wield II"]}
    )
    assert (
        get_weapon_attack_summary(longsword, sheet_dw2, dual_wielding=True)[
            "attack_mod"
        ]
        == sword_off["attack_mod"] - 2
    )

    sheet_dw3 = calculate_character_sheet(
        {
            **base_data,
            "character_technicks": [
                "Dual Wield I",
                "Dual Wield II",
                "Dual Wield III",
            ],
        }
    )
    dw3_sword = get_weapon_attack_summary(longsword, sheet_dw3, dual_wielding=True)
    assert dw3_sword["dual_wield_applied"] is True
    assert dw3_sword["dual_wield_penalty"] == 0
    assert dw3_sword["attack_mod"] == sword_off["attack_mod"]


def test_starting_gold_scales_with_half_xp_above_level_one_and_checks_availability() -> None:
    from lastarctoolkit.shared.character_logic import calculate_starting_gold

    warrior_class = {
        "name": "Warrior",
        "hit_points": "30+Vit (+6/lv)",
        "mana_points": "6+Mnd (+2/lv)",
        "defence_bonuses": "+2 Fort, +1 Will",
        "initiative": "d10",
        "starting_gold": "1,000 gp",
    }

    assert calculate_starting_gold(1000, 1) == 1000
    assert calculate_starting_gold(1000, 2) == 1500  # 1000 + (1000 // 2)
    assert calculate_starting_gold(1000, 7) == 11500  # 1000 + (21000 // 2)

    lv1 = calculate_character_sheet(
        {
            "level": 1,
            "equipment": [
                {
                    "name": "Mythril Blade",
                    "category": "Swords",
                    "cost": "1200",
                    "availability": "Rare",
                    "quantity": 1,
                }
            ],
        },
        class_dict=warrior_class,
    )
    assert lv1["equipment"]["starting_gold"] == 1000
    assert lv1["equipment"]["gold_remaining"] == -200
    assert any("exceeds starting gold (1000 gp)" in w for w in lv1["warnings"])
    assert any("Level 1 characters are restricted to Common gear" in w for w in lv1["warnings"])

    lv7 = calculate_character_sheet(
        {
            "level": 7,
            "equipment": [
                {
                    "name": "Mythril Blade",
                    "category": "Swords",
                    "cost": "1200",
                    "availability": "Rare",
                    "quantity": 1,
                }
            ],
        },
        class_dict=warrior_class,
    )
    assert lv7["equipment"]["starting_gold"] == 11500
    assert lv7["equipment"]["gold_remaining"] == 10300
    assert not any("exceeds starting gold" in w for w in lv7["warnings"])
    assert any("requires GM discretion" in w for w in lv7["warnings"])

    lv7_gm_approved = calculate_character_sheet(
        {
            "level": 7,
            "allow_uncommon_gear": True,
            "starting_gold_override": 2500,
            "equipment": [
                {
                    "name": "Mythril Blade",
                    "category": "Swords",
                    "cost": "1200",
                    "availability": "Rare",
                    "quantity": 1,
                }
            ],
        },
        class_dict=warrior_class,
    )
    assert lv7_gm_approved["equipment"]["starting_gold"] == 2500
    assert not any("GM discretion" in w for w in lv7_gm_approved["warnings"])




