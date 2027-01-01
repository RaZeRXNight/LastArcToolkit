"""Backend tests for Phase 5: Advanced Classes, Aeons/Primals, and Sheet Feature Trackers."""

from __future__ import annotations

from fastapi.testclient import TestClient

from lastarctoolkit.database import (
    configure_database,
    get_session,
    init_db,
    populate_database,
)
from lastarctoolkit.database.query.character import get_character_builder_options
from lastarctoolkit.shared.character_logic import (
    calculate_character_sheet,
    evaluate_advanced_class_requirements,
    parse_class_rules,
)
from lastarctoolkit.web.backend.app import create_app


def _sample_summoner_class() -> dict:
    return {
        "name": "Summoner",
        "class_tier": "advanced",
        "hit_points": "Summoners gain HP equal to 5+Vit modifier at each level.",
        "mana_points": "Summoners gain MP equal to 3+Mnd modifier at each level.",
        "defence_bonuses": "At 1st level, summoners gain a +2 bonus to their Ref Defence and a +4 to their Will Defence.",
        "requirements": {
            "min_level": 7,
            "trained_skills": ["Lore (arcane)", "Spellcraft"],
            "technicks": ["Arcane Study"],
            "talents": "Summon Elemental and at least one other talent from the Conjurer talent tree.",
            "special": [
                {
                    "name": "The Old Gods Waken",
                    "description": "Must have obtained a primal idol.",
                }
            ],
        },
        "class_features": [
            {
                "name": "Summon Aeon",
                "description": "Summon any bound Aeon once per day for 5 + Mnd modifier turns.",
            },
            {
                "name": "Astral Conduit",
                "description": "Starting at 2nd level, summon any Aeon one additional time per day.",
            },
        ],
        "progression": [
            {"level": 1, "features": ["Defence Bonuses", "Summon Aeon", "Talent"]},
            {"level": 2, "features": ["Astral Conduit 1"]},
            {"level": 10, "features": ["Astral Conduit 5"]},
        ],
        "talent_trees": [
            {
                "name": "Evoker",
                "talents": [
                    {"name": "Call Forth", "description": "Reduce summon cost by 5 MP."}
                ],
            }
        ],
        "available_talent_trees": ["Arcanist", "Conjurer"],
    }


def _sample_mage_class() -> dict:
    return {
        "name": "Mage",
        "class_tier": "base",
        "hit_points": "Mages begin play with 18+Vit modifier HP, and gain 4+Vit modifier at each level.",
        "mana_points": "Mages begin play with 12+Mnd modifier MP, and gain 4+Mnd modifier at each level.",
        "defence_bonuses": "Mages gain +1 Ref and +2 Will.",
        "initiative": "d10",
        "starting_gold": "500 gold",
        "class_skills": {
            "trained": "4 + Int",
            "skills": ["Lore (taken individually)", "Spellcraft"],
        },
        "starting_technicks": ["Arcane Study"],
        "bonus_technicks": ["Arcane Study"],
        "talent_trees": [
            {
                "name": "Conjurer",
                "talents": [
                    {"name": "Summon Elemental", "description": "Summon an elemental."},
                    {"name": "Elemental Bond", "description": "Empower your elemental."},
                ],
            },
            {
                "name": "Arcanist",
                "talents": [
                    {"name": "Mana Well", "description": "Recover MP once per encounter."}
                ],
            },
        ],
    }


def test_parse_advanced_class_rules_handles_each_level_and_defence_prose() -> None:
    rules = parse_class_rules(_sample_summoner_class())
    assert rules["class_tier"] == "advanced"
    assert rules["max_level"] == 10
    assert rules["hp_per_level"] == 5
    assert rules["mp_per_level"] == 3
    assert rules["defence_bonuses"] == {"ref": 2, "fort": 0, "will": 4}
    assert len(rules["class_features"]) == 2


def test_evaluate_advanced_class_requirements_and_warnings() -> None:
    summoner = _sample_summoner_class()
    mage = _sample_mage_class()
    tree_lookup = {
        "conjurer": {"summon elemental", "elemental bond"},
        "arcanist": {"mana well"},
    }

    unmet = evaluate_advanced_class_requirements(
        summoner,
        level=5,
        trained_skills=["Spellcraft"],
        active_technicks=[],
        selected_talents=["Summon Elemental"],
        talent_trees_by_name=tree_lookup,
    )
    assert unmet["mechanical_met"] is False
    unmet_kinds = {it["kind"] for it in unmet["items"] if not it["met"]}
    assert unmet_kinds == {"level", "skill", "technick", "talent"}

    met = evaluate_advanced_class_requirements(
        summoner,
        level=8,
        trained_skills=["Lore (Arcane)", "Spellcraft"],
        active_technicks=["Arcane Study"],
        selected_talents=["Summon Elemental", "Elemental Bond"],
        talent_trees_by_name=tree_lookup,
    )
    assert met["mechanical_met"] is True
    assert any(it["kind"] == "special" and it["met"] for it in met["items"])

    # Sheet calculation produces warnings when prerequisites are unmet, without raising
    sheet_unmet = calculate_character_sheet(
        {
            "level": 5,
            "classes": [
                {"class_name": "Mage", "level": 4},
                {"class_name": "Summoner", "level": 1},
            ],
            "trained_skills": ["Spellcraft"],
            "talents": ["Summon Elemental"],
            "aeons": ["Sirius"],
            "play_state": {
                "feature_uses": {
                    "class_feature:summoner:summon aeon": {
                        "used": 1,
                        "max": 2,
                        "reset": "day",
                    }
                },
                "pinned_features": ["class_feature:summoner:summon aeon"],
                "active_aeon": {
                    "name": "Sirius",
                    "hp_current": 95,
                    "mp_current": 50,
                    "turns_remaining": 6,
                    "summoned": True,
                },
            },
        },
        class_dict=mage,
        class_dicts=[mage, summoner],
    )
    assert any("Summoner prerequisite not met" in w for w in sheet_unmet["warnings"])
    assert sheet_unmet["spellbook"]["aeons"] == ["Sirius"]
    assert sheet_unmet["spellbook"]["can_summon_aeons"] is True
    assert sheet_unmet["spellbook"]["summoner_level"] == 1
    assert sheet_unmet["classes"][1]["class_tier"] == "advanced"
    assert sheet_unmet["classes"][1]["bonus_technick_slots"] == 0
    assert sheet_unmet["play_state"]["feature_uses"]["class_feature:summoner:summon aeon"] == {
        "used": 1,
        "max": 2,
        "reset": "day",
    }
    assert sheet_unmet["play_state"]["pinned_features"] == [
        "class_feature:summoner:summon aeon"
    ]
    assert sheet_unmet["play_state"]["active_aeon"]["name"] == "Sirius"


def test_options_resolve_advanced_available_trees_and_aeons() -> None:
    configure_database("sqlite://")
    init_db()

    populate_database(
        {
            "classes": [_sample_mage_class()],
            "advanced_classes": [_sample_summoner_class()],
            "aeons": [
                {
                    "name": "Sirius",
                    "category": "primal",
                    "affinity": "Fire",
                    "idol_name": "Ember Idol",
                    "summon_cost": "5x Summoner Class Level MP",
                    "description": "Primal of flame.",
                    "stat_progression": [
                        {"level": 1, "hp": "105", "mp": "63", "attack": "+22"}
                    ],
                }
            ],
        },
        source_name="Core Rulebook",
    )

    with get_session() as session:
        opts = get_character_builder_options(session, sections=("classes", "aeons"))
        assert [c["name"] for c in opts["classes"]] == ["Mage", "Summoner"]
        summoner_opt = opts["classes"][1]
        tree_names = [t["name"] for t in summoner_opt["talent_trees"]]
        assert tree_names == ["Evoker", "Arcanist", "Conjurer"]
        assert summoner_opt["talent_trees"][0].get("is_inherited") is None
        assert summoner_opt["talent_trees"][1]["is_inherited"] is True
        assert summoner_opt["talent_trees"][1]["origin_class_name"] == "Mage"
        assert summoner_opt["talent_trees"][2]["is_inherited"] is True
        assert summoner_opt["talent_trees"][2]["origin_class_name"] == "Mage"
        assert len(opts["aeons"]) == 1
        assert opts["aeons"][0]["name"] == "Sirius"

    client = TestClient(create_app(debug=False))
    res = client.get("/v1/api/characters/options", params={"sections": "deferred"})
    assert res.status_code == 200
    assert [a["name"] for a in res.json()["aeons"]] == ["Sirius"]


def test_advanced_class_prerequisite_edge_cases_across_rulebook_patterns() -> None:
    tree_lookup = {
        "defender": {"deflect", "indomitable", "provoke", "shield ally", "shield expert"},
        "fighter": {
            "armour training",
            "advanced armour training",
            "weapon specialization",
            "counterstrike",
        },
        "barbarian": {"rage", "grit", "heavy handed", "brutal assault"},
        "arcanist": {"focused spell", "manafont", "penetrating spell", "swift spell"},
        "elementalist": {"numbing cold", "searing flame", "spellshape", "thunderclap"},
        "illusionist": {"fascinate", "legerdemain", "mind shield", "overawe"},
        "charlatan": {"convincing liar", "honeyed words", "swindle"},
        "footpad": {"evasive", "improved stealth"},
        "thief": {"cutpurse", "cat burglar", "stab and grab"},
        "academic": {"educated", "jack of all trades", "lore master"},
        "minstrel": {"fortissimo", "marcato", "medley", "pianissimo", "tenuto"},
    }

    # 1. Gladiator ("Defender talent tree or Fighter talent tree") with 4 Fighter talents
    gladiator = {
        "requirements": {
            "min_level": 7,
            "trained_skills": [],
            "technicks": ["Shake it Off"],
            "talents": "Any two talents from the Defender talent tree or Fighter talent tree",
            "special": [{"name": "Blood Sport", "description": "Win 8 arena matches."}],
        }
    }
    glad_eval = evaluate_advanced_class_requirements(
        gladiator,
        level=7,
        trained_skills=["1-Handed", "Athletics"],
        active_technicks=["Shake it Off", "Skill Focus"],
        selected_talents=[
            "Armour Training",
            "Advanced Armour Training",
            "Weapon Specialization",
            "Counterstrike",
        ],
        talent_trees_by_name=tree_lookup,
        focused_skills=["1-Handed"],
    )
    assert glad_eval["mechanical_met"] is True
    assert glad_eval["mechanical_met_count"] == 3
    assert glad_eval["mechanical_total_count"] == 3
    assert glad_eval["completion_ratio"] == 1.0

    # Shared suffix variant: "from the Fighter or Defender talent tree"
    gladiator_shared = {
        "requirements": {
            "min_level": 7,
            "talents": "Any two talents from the Fighter or Defender talent tree",
        }
    }
    assert (
        evaluate_advanced_class_requirements(
            gladiator_shared,
            level=7,
            trained_skills=[],
            active_technicks=[],
            selected_talents=["Armour Training", "Counterstrike"],
            talent_trees_by_name=tree_lookup,
        )["mechanical_met"]
        is True
    )

    # 2. Archmage ("or the Illusionist talent tree") & Purloiner ("either the Charlatan..., or the Thief...")
    archmage = {
        "requirements": {
            "min_level": 7,
            "trained_skills": ["Lore (arcane)", "Spellcraft"],
            "technicks": ["Arcane Study", "Combat Casting"],
            "talents": "Any two talents from the Arcanist talent tree, Elementalist talent tree, or the Illusionist talent tree.",
        }
    }
    assert (
        evaluate_advanced_class_requirements(
            archmage,
            level=7,
            trained_skills=["Lore (Arcane)", "Spellcraft"],
            active_technicks=["Arcane Study", "Combat Casting"],
            selected_talents=["Fascinate", "Mind Shield"],
            talent_trees_by_name=tree_lookup,
        )["mechanical_met"]
        is True
    )

    purloiner = {
        "requirements": {
            "min_level": 7,
            "trained_skills": ["Deception", "Stealth"],
            "technicks": [],
            "talents": "Cutpurse, and at least one other talent from either the Charlatan talent tree, Footpad talent tree, or the Thief talent tree",
        }
    }
    assert (
        evaluate_advanced_class_requirements(
            purloiner,
            level=7,
            trained_skills=["Deception", "Stealth"],
            active_technicks=[],
            selected_talents=["Cutpurse", "Swindle"],
            talent_trees_by_name=tree_lookup,
        )["mechanical_met"]
        is True
    )
    assert (
        evaluate_advanced_class_requirements(
            purloiner,
            level=7,
            trained_skills=["Deception", "Stealth"],
            active_technicks=[],
            selected_talents=["Cutpurse", "Cat Burglar"],
            talent_trees_by_name=tree_lookup,
        )["mechanical_met"]
        is True
    )

    # 3. Battlemage (two compound clauses, choosing 2nd tree in each)
    battlemage = {
        "requirements": {
            "min_level": 7,
            "trained_skills": ["Spellcraft"],
            "technicks": ["Arcane Study", "Combat Casting"],
            "talents": "Any one talent from the Defender talent tree or Fighter talent tree, and any one talent from the Arcanist talent tree or Elementalist talent tree",
        }
    }
    assert (
        evaluate_advanced_class_requirements(
            battlemage,
            level=7,
            trained_skills=["Spellcraft"],
            active_technicks=["Arcane Study", "Combat Casting"],
            selected_talents=["Counterstrike", "Searing Flame"],
            talent_trees_by_name=tree_lookup,
        )["mechanical_met"]
        is True
    )

    # 4. Troubadour ("Any one from Minstrel, and at least one other from Academic or Minstrel" + Skill Focus (perform instrument))
    troubadour = {
        "requirements": {
            "min_level": 7,
            "trained_skills": ["Perform (instrument)"],
            "technicks": ["Bardic Study", "Skill Focus (perform instrument)"],
            "talents": "Any one talent from the Minstrel talent tree, and at least one other talent from the Academic talent tree or Minstrel talent tree.",
        }
    }
    # Only 1 Minstrel talent is NOT enough (need 1 + 1 OTHER)
    assert (
        evaluate_advanced_class_requirements(
            troubadour,
            level=7,
            trained_skills=["Perform (Instrument)"],
            active_technicks=["Bardic Study", "Skill Focus"],
            selected_talents=["Fortissimo"],
            talent_trees_by_name=tree_lookup,
            focused_skills=["Perform (Instrument)"],
        )["mechanical_met"]
        is False
    )
    # 1 Minstrel + 1 Academic AND wrong focused skill -> fails technick, passes talent
    wrong_focus = evaluate_advanced_class_requirements(
        troubadour,
        level=7,
        trained_skills=["Perform (Instrument)"],
        active_technicks=["Bardic Study", "Skill Focus"],
        selected_talents=["Fortissimo", "Educated"],
        talent_trees_by_name=tree_lookup,
        focused_skills=["1-Handed"],
    )
    assert wrong_focus["mechanical_met"] is False
    assert wrong_focus["mechanical_met_count"] == 4
    assert wrong_focus["mechanical_total_count"] == 5
    # 1 Minstrel + 1 Academic + focused Perform (Instrument) -> MET!
    assert (
        evaluate_advanced_class_requirements(
            troubadour,
            level=7,
            trained_skills=["Perform (Instrument)"],
            active_technicks=["Bardic Study", "Skill Focus"],
            selected_talents=["Fortissimo", "Educated"],
            talent_trees_by_name=tree_lookup,
            focused_skills=["Perform (Instrument)"],
        )["mechanical_met"]
        is True
    )
    # 2 Minstrel talents also satisfies Troubadour
    assert (
        evaluate_advanced_class_requirements(
            troubadour,
            level=7,
            trained_skills=["Perform (Instrument)"],
            active_technicks=["Bardic Study", "Skill Focus"],
            selected_talents=["Fortissimo", "Marcato"],
            talent_trees_by_name=tree_lookup,
            focused_skills=["Perform (Instrument)"],
        )["mechanical_met"]
        is True
    )

    # 5. Scholar ("Educated, Loremaster." matches "Lore Master")
    scholar = {
        "requirements": {
            "min_level": 7,
            "trained_skills": ["Lore (arcane)", "Spellcraft"],
            "technicks": ["Arcane Study", "Linguist"],
            "talents": "Educated, Loremaster.",
        }
    }
    assert (
        evaluate_advanced_class_requirements(
            scholar,
            level=7,
            trained_skills=["Lore (Arcane)", "Spellcraft"],
            active_technicks=["Arcane Study", "Linguist"],
            selected_talents=["Educated", "Lore Master"],
            talent_trees_by_name=tree_lookup,
        )["mechanical_met"]
        is True
    )

    # 6. Technick specificity: Light Armour != Heavy Armour, Dodge Roll != Dodge, Knives != Swords
    paladin = {
        "requirements": {
            "min_level": 7,
            "technicks": ["Armour Proficiency (heavy)"],
        }
    }
    assert (
        evaluate_advanced_class_requirements(
            paladin,
            level=7,
            trained_skills=[],
            active_technicks=["Armour Proficiency (light)"],
            selected_talents=[],
        )["mechanical_met"]
        is False
    )
    sabreur = {
        "requirements": {
            "min_level": 7,
            "technicks": ["Dodge", "Weapon Proficiency (swords)"],
        }
    }
    sab_eval = evaluate_advanced_class_requirements(
        sabreur,
        level=7,
        trained_skills=[],
        active_technicks=["Dodge Roll", "Weapon Proficiency (Knives)"],
        selected_talents=[],
    )
    assert sab_eval["mechanical_met"] is False
    assert sab_eval["mechanical_met_count"] == 1  # only level met

    # Generic Weapon Proficiency satisfies Weapon Proficiency (swords)
    assert (
        evaluate_advanced_class_requirements(
            sabreur,
            level=7,
            trained_skills=[],
            active_technicks=["Dodge", "Weapon Proficiency"],
            selected_talents=[],
        )["mechanical_met"]
        is True
    )

    # 7. Blade Dancer ("and either Dual Wield I or Pole Fighter") + higher tier Dual Wield II
    blade_dancer = {
        "requirements": {
            "min_level": 7,
            "technicks": ["and either Dual Wield I or Pole Fighter"],
        }
    }
    bd_eval = evaluate_advanced_class_requirements(
        blade_dancer,
        level=7,
        trained_skills=[],
        active_technicks=["Dual Wield II"],
        selected_talents=[],
    )
    assert bd_eval["mechanical_met"] is True
    assert bd_eval["items"][1]["label"] == "Either Dual Wield I or Pole Fighter"


def test_shared_talent_tree_attribution_for_base_plus_advanced_class() -> None:
    fighter_tree = {
        "name": "Fighter",
        "talents": [
            {"name": "Armour Training", "description": ""},
            {"name": "Advanced Armour Training", "description": ""},
            {"name": "Weapon Specialization", "description": ""},
            {"name": "Counterstrike", "description": ""},
        ],
    }
    champion_tree = {
        "name": "Champion",
        "talents": [{"name": "Adrenaline Rush", "description": ""}],
    }
    warrior = {
        "id": 4,
        "name": "Warrior",
        "class_tier": "base",
        "hit_points": "30+Vit (+6/lv)",
        "mana_points": "6+Mnd (+2/lv)",
        "defence_bonuses": "+2 Fort, +1 Will",
        "initiative": "d10",
        "starting_gold": "1000 gold",
        "class_skills": {"trained": "6 + Int", "skills": ["1-Handed", "Athletics"]},
        "starting_technicks": ["Weapon Proficiency (Swords)"],
        "bonus_technicks": ["Shake it Off"],
        "talent_trees": [fighter_tree],
    }
    gladiator = {
        "id": 16,
        "name": "Gladiator",
        "class_tier": "advanced",
        "hit_points": "Gladiators gain HP equal to 6+Vit modifier at each level.",
        "mana_points": "Gladiators gain MP equal to 2+Mnd modifier at each level.",
        "defence_bonuses": "+4 Fort, +2 Will",
        "requirements": {
            "min_level": 7,
            "technicks": ["Shake it Off"],
            "talents": "Any two talents from the Defender talent tree or Fighter talent tree",
        },
        "talent_trees": [champion_tree, fighter_tree],
    }

    sheet = calculate_character_sheet(
        {
            "level": 8,
            "classes": [
                {"class_id": 4, "class_name": "Warrior", "level": 7, "talent_tree": "Fighter"},
                {"class_id": 16, "class_name": "Gladiator", "level": 1},
            ],
            "class_bonus_technicks": ["Shake it Off"],
            "talents": [
                "Armour Training",
                "Advanced Armour Training",
                "Weapon Specialization",
                "Counterstrike",
            ],
        },
        class_dict=warrior,
        class_dicts=[warrior, gladiator],
    )
    assert sheet["talents"]["by_class"][0]["selected_count"] == 4
    assert sheet["talents"]["by_class"][0]["selected_talent_tree"] == "Fighter"
    assert sheet["talents"]["by_class"][1]["selected_count"] == 0
    assert sheet["talents"]["by_class"][1]["selected_talent_tree"] is None
    assert not any("Gladiator prerequisite not met" in w for w in sheet["warnings"])
    assert not any("multiple Gladiator talent trees" in w for w in sheet["warnings"])


def test_advanced_class_min_level_counts_only_prior_lower_tier_levels() -> None:
    bard = {
        "id": 1,
        "name": "Bard",
        "class_tier": "base",
        "hit_points": "24+Vit (+5/lv)",
        "mana_points": "8+Mnd (+3/lv)",
        "defence_bonuses": "+2 Ref, +1 Will",
        "initiative": "d8",
        "starting_gold": "750 gold",
        "talent_trees": [],
    }
    summoner = _sample_summoner_class()
    summoner["id"] = 20
    blade_dancer = {
        "id": 21,
        "name": "Blade Dancer",
        "class_tier": "advanced",
        "hit_points": "5+Vit at each level.",
        "mana_points": "2+Mnd at each level.",
        "defence_bonuses": "+2 Ref",
        "requirements": {"min_level": 7},
        "talent_trees": [],
    }

    # Total level is 7, but base levels are only 5 -> BOTH advanced classes warn
    under_base = calculate_character_sheet(
        {
            "level": 7,
            "classes": [
                {"class_id": 1, "class_name": "Bard", "level": 5},
                {"class_id": 20, "class_name": "Summoner", "level": 1},
                {"class_id": 21, "class_name": "Blade Dancer", "level": 1},
            ],
        },
        class_dict=bard,
        class_dicts=[bard, summoner, blade_dancer],
    )
    assert any(
        "Summoner prerequisite not met: Minimum Character Level: 7 (have 5 prior base/lower-tier levels" in w
        for w in under_base["warnings"]
    )
    assert any(
        "Blade Dancer prerequisite not met: Minimum Character Level: 7 (have 5 prior base/lower-tier levels" in w
        for w in under_base["warnings"]
    )

    # Bard 6 / Summoner 1 (total 7) -> still only 6 prior levels
    six_plus_one = calculate_character_sheet(
        {
            "level": 7,
            "classes": [
                {"class_id": 1, "class_name": "Bard", "level": 6},
                {"class_id": 20, "class_name": "Summoner", "level": 1},
            ],
        },
        class_dict=bard,
        class_dicts=[bard, summoner],
    )
    assert any(
        "Summoner prerequisite not met: Minimum Character Level: 7 (have 6 prior base/lower-tier levels" in w
        for w in six_plus_one["warnings"]
    )

    # Bard 7 / Summoner 1 / Blade Dancer 1 (total 9) -> passes min_level for both
    valid = calculate_character_sheet(
        {
            "level": 9,
            "classes": [
                {"class_id": 1, "class_name": "Bard", "level": 7},
                {"class_id": 20, "class_name": "Summoner", "level": 1},
                {"class_id": 21, "class_name": "Blade Dancer", "level": 1},
            ],
        },
        class_dict=bard,
        class_dicts=[bard, summoner, blade_dancer],
    )
    assert not any("Minimum Character Level" in w for w in valid["warnings"])


def test_phase5_validation_caps_and_gold_override_safety() -> None:
    bard = {
        "id": 1,
        "name": "Bard",
        "class_tier": "base",
        "hit_points": "24+Vit (+5/lv)",
        "mana_points": "8+Mnd (+3/lv)",
        "defence_bonuses": "+2 Ref, +1 Will",
        "initiative": "d8",
        "starting_gold": "750 gold",
        "talent_trees": [],
    }
    huge_uses = {
        f"feat:{i}": {"used": 999, "max": 99999, "reset": "day"}
        for i in range(150)
    }
    huge_uses["bool_entry"] = {"used": True, "max": False, "reset": "day"}
    sheet = calculate_character_sheet(
        {
            "level": 1,
            "classes": [{"class_id": 1, "class_name": "Bard", "level": 1}],
            "starting_gold_override": "not-a-number",
            "aeons": [f"Aeon {i}" for i in range(80)],
            "play_state": {
                "feature_uses": huge_uses,
                "pinned_features": [f"pin:{i}" for i in range(150)],
                "active_aeon": {
                    "name": "A" * 200,
                    "hp_current": True,
                    "mp_current": "invalid",
                },
            },
        },
        class_dict=bard,
        class_dicts=[bard],
    )
    assert sheet["equipment"]["starting_gold"] == 750
    assert len(sheet["spellbook"]["aeons"]) == 50
    assert len(sheet["play_state"]["feature_uses"]) == 100
    assert "bool_entry" not in sheet["play_state"]["feature_uses"]
    assert sheet["play_state"]["feature_uses"]["feat:0"]["max"] == 12
    assert sheet["play_state"]["feature_uses"]["feat:0"]["used"] == 12
    assert len(sheet["play_state"]["pinned_features"]) == 100
    assert len(sheet["play_state"]["active_aeon"]["name"]) == 120
    assert sheet["play_state"]["active_aeon"]["hp_current"] == 0
    assert sheet["play_state"]["active_aeon"]["mp_current"] == 0
