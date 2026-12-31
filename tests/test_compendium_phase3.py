"""Phase 3 Compendium cross-linking & new category API tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from lastarctoolkit.database import (
    configure_database,
    init_db,
    populate_database,
)
from lastarctoolkit.web.backend.app import create_app


def _seed_phase3_db() -> dict[str, str]:
    test_engine = configure_database("sqlite://")
    init_db(test_engine)

    core_payload = {
        "skills": [{"name": "Athletics", "attribute": "Str", "trained_only": False}],
        "technicks": [{"name": "Power Attack", "description": "Trade accuracy for damage."}],
        "magick": [
            {
                "name": "Ember",
                "school": "Black Magick",
                "mp_cost": 4,
                "description": "Scorches a target.",
                "time": "Primary Action",
                "target": "One creature",
            }
        ],
        "performances": [],
        "races": [],
        "classes": [
            {
                "name": "Warrior",
                "class_tier": "base",
                "description": "Master of steel and front-line endurance.",
                "hit_points": "30+Vit",
                "mana_points": "6+Mnd",
                "initiative": "1d8",
                "defence_bonuses": "+2 Fort",
                "starting_gold": "600gp",
                "class_skills": {"trained": "4 + Int", "skills": ["Athletics"]},
                "progression": [{"level": 1, "features": ["Talent"]}],
                "talent_trees": [
                    {
                        "name": "Vanguard",
                        "description": "Shield and line-holding tactics.",
                        "talents": [
                            {
                                "name": "Hold the Line",
                                "description": "Prevent foes from advancing.",
                                "prerequisites": [],
                            }
                        ],
                    }
                ],
            },
            {
                "name": "Paladin",
                "class_tier": "advanced",
                "description": "Holy knight bound by oath and sacred steel.",
                "hit_points": "+6 / Lv",
                "mana_points": "+3 / Lv",
                "requirements": {
                    "min_level": 7,
                    "trained_skills": ["Athletics"],
                    "technicks": ["Power Attack"],
                    "talents": "Two Warrior talents",
                    "special": [{"name": "Oath", "description": "Must swear a sacred vow."}],
                },
                "progression": [{"level": 1, "features": ["Smite Evil"]}],
                "class_features": [
                    {"name": "Smite Evil", "description": "Channel holy wrath into melee strikes."}
                ],
                "available_talent_trees": ["Vanguard", "Devotion"],
                "talent_trees": [
                    {
                        "name": "Crusader",
                        "description": "Sacred offensive arts.",
                        "talents": [
                            {
                                "name": "Radiant Blade",
                                "description": "Add holy damage to weapon strikes.",
                                "prerequisites": [],
                            }
                        ],
                    }
                ],
                "extra_sections": [
                    {"title": "Knight Brigades", "content": "Order of the Silver Dawn."}
                ],
            },
        ],
        "equipage": [
            {
                "name": "Crystal, Fire",
                "category": "Resources",
                "cost": "150",
                "availability": "Uncommon",
                "description": "A glowing shard of elemental fire.",
            },
            {
                "name": "Mythril",
                "category": "Resources",
                "cost": "500",
                "availability": "Rare",
                "description": "Light and resilient silver-blue ore.",
            },
            {
                "name": "Flamebrand",
                "category": "Swords",
                "cost": "2400",
                "availability": "Rare",
                "description": "A blade wreathed in embers.",
                "crafting": "Smithing: DC 18 (2 Mythril, Fire Crystal)",
            },
        ],
        "monsters": [
            {
                "name": "Cinder Drake",
                "header": {"cr": "5", "level": "6", "size": "Large", "type": "Dragon", "hp": "110"},
                "defence": {"ref": "18", "fort": "20", "will": "16"},
                "offence": {"attacks": []},
                "statistics": {"attributes": {"str": 20}},
                "abilities": [],
                "items": {
                    "equipped": [{"name": "Flamebrand"}],
                    "loot": [
                        {"name": "Fire Crystal", "drop_rate": "50%", "quantity": "2"},
                        {"name": "450gp"},
                    ],
                    "steal": [{"name": "Mythril", "drop_rate": "20%"}],
                },
            }
        ],
        "aeons": [
            {
                "name": "Sirius",
                "title": "The Raging Flame",
                "category": "primal",
                "affinity": "Fire",
                "idol_name": "Idol of Flames",
                "idol_availability": "Uncommon",
                "idol_description": "Warm obsidian carving of a blazing lion.",
                "summon_cost": "12 MP",
                "description": "Primal of fire and forge.",
                "speed": "8 squares (hover)",
                "size": "Large (2x2, reach 2)",
                "spells": [{"level": 1, "spells": ["Ember"], "text": "At 1st level, knows Ember."}],
                "technicks": [
                    {
                        "level": 1,
                        "technicks": ["Power Attack"],
                        "text": "At 1st level, gains Power Attack.",
                    }
                ],
                "abilities": [
                    {"name": "Immolator", "description": "Immune to fire.", "is_ultimate": False},
                    {
                        "name": "Pyroclasm",
                        "description": "Massive fire blast; unsummons Sirius.",
                        "is_ultimate": True,
                    },
                ],
                "stat_progression": [
                    {
                        "level": 1,
                        "hp": "105",
                        "mp": "63",
                        "attack": "+22",
                        "damage": "2d12+12 (B)",
                        "ref": "23/16*",
                        "fort": "27",
                        "will": "23",
                        "dr": "5",
                        "skills": "Perception +14",
                    }
                ],
                "table_notes": ["*Flat-footed"],
            },
            {
                "name": "Nyx",
                "title": "Scholar of Elenia",
                "category": "special_summon",
                "idol_name": "The Oracle Chain",
                "idol_availability": "Legendary",
                "description": "A scholar from beyond the veil.",
                "abilities": [],
                "stat_progression": [],
                "table_notes": [],
            },
        ],
    }

    supplement_payload = {
        "supplemental_talents": [
            {
                "name": "Siegebreaker",
                "target_class": "Warrior",
                "target_class_tier": "base",
                "description": "Fortification-shattering martial arts.",
                "talents": [
                    {
                        "name": "Shatter Wall",
                        "description": "Deal double damage to structures and shields.",
                        "prerequisites": ["Power Attack"],
                    }
                ],
            }
        ]
    }

    core_book = populate_database(core_payload, source_name="Rules Cyclopedia")
    supp_book = populate_database(supplement_payload, source_name="Atlas & Gazetteer")
    return {"core": str(core_book.uuid), "supplement": str(supp_book.uuid)}


def test_classes_tier_filter_and_supplemental_talents_cross_links() -> None:
    _seed_phase3_db()
    client = TestClient(create_app())

    # Unfiltered classes returns both Base and Advanced classes
    all_res = client.get("/v1/api/query", params={"type": "classes", "sort_by": "name"})
    assert all_res.status_code == 200
    all_names = [row["name"] for row in all_res.json()["results"]]
    assert all_names == ["Paladin", "Warrior"]

    # Base filter returns only Base classes, always includes explicit class_tier,
    # and attaches matching supplemental_talent_trees from supplementary books.
    base_res = client.get(
        "/v1/api/query", params={"type": "classes", "class_tier": "base"}
    )
    assert base_res.status_code == 200
    base_rows = base_res.json()["results"]
    assert [row["name"] for row in base_rows] == ["Warrior"]
    assert all(row.get("class_tier") == "base" for row in base_rows)
    assert [t["name"] for t in base_rows[0]["supplemental_talent_trees"]] == [
        "Siegebreaker"
    ]

    # Advanced filter returns only Advanced classes and includes explicit class_tier
    adv_res = client.get(
        "/v1/api/query", params={"type": "classes", "class_tier": "advanced"}
    )
    assert adv_res.status_code == 200
    adv_rows = adv_res.json()["results"]
    assert [row["name"] for row in adv_rows] == ["Paladin"]
    assert all(row.get("class_tier") == "advanced" for row in adv_rows)

    # Warrior detail includes merged supplemental_talent_trees from Atlas & Gazetteer
    warrior_detail = client.get("/v1/api/compendium/classes/warrior")
    assert warrior_detail.status_code == 200
    body = warrior_detail.json()
    assert body["item"]["class_tier"] == "base"
    supp_trees = body["supplemental_talent_trees"]
    assert len(supp_trees) == 1
    assert supp_trees[0]["name"] == "Siegebreaker"
    assert supp_trees[0]["source"]["name"] == "Atlas & Gazetteer"

    # Paladin detail preserves advanced class fields
    paladin_detail = client.get("/v1/api/compendium/classes/paladin")
    assert paladin_detail.status_code == 200
    p_body = paladin_detail.json()
    assert p_body["item"]["class_tier"] == "advanced"
    assert p_body["item"]["requirements"]["min_level"] == 7
    assert p_body["item"]["class_features"][0]["name"] == "Smite Evil"
    assert p_body["item"]["extra_sections"][0]["title"] == "Knight Brigades"

    # Standalone 'talents' category is no longer exposed in the Compendium
    assert client.get("/v1/api/query", params={"type": "talents"}).status_code == 400
    assert client.get("/v1/api/compendium/talents/siegebreaker").status_code == 400


def test_character_builder_merges_supplemental_talents_and_enforces_single_tree_per_class() -> None:
    books = _seed_phase3_db()
    client = TestClient(create_app())

    # Unrestricted character builder options merge Siegebreaker into Warrior's talent_trees
    all_opts = client.get("/v1/api/characters/options", params={"sections": "classes"})
    assert all_opts.status_code == 200
    warrior_opt = next(c for c in all_opts.json()["classes"] if c["name"] == "Warrior")
    tree_names = [t["name"] for t in warrior_opt["talent_trees"]]
    assert tree_names == ["Vanguard", "Siegebreaker"]
    siege_tree = warrior_opt["talent_trees"][1]
    assert siege_tree["is_supplemental"] is True
    assert siege_tree["source_name"] == "Atlas & Gazetteer"

    # Scoping options strictly to Rules Cyclopedia omits Atlas & Gazetteer supplemental trees
    core_only_opts = client.get(
        "/v1/api/characters/options",
        params={"sections": "classes", "source_id": books["core"]},
    )
    assert core_only_opts.status_code == 200
    core_warrior = next(c for c in core_only_opts.json()["classes"] if c["name"] == "Warrior")
    assert [t["name"] for t in core_warrior["talent_trees"]] == ["Vanguard"]

    # Backend sheet calculator enforces the 1 talent tree per class restriction
    from lastarctoolkit.shared.character_logic import calculate_character_sheet

    valid_sheet = calculate_character_sheet(
        {
            "level": 3,
            "classes": [{"class_id": warrior_opt["id"], "class_name": "Warrior", "level": 3, "talent_tree": "Siegebreaker"}],
            "talents": ["Shatter Wall"],
        },
        class_dict=warrior_opt,
        class_dicts=[warrior_opt],
    )
    assert valid_sheet["classes"][0]["selected_talent_tree"] == "Siegebreaker"
    assert valid_sheet["talents"]["by_class"][0]["selected_talent_tree"] == "Siegebreaker"
    assert not any("restricted to 1 talent tree" in w for w in valid_sheet["warnings"])

    conflict_sheet = calculate_character_sheet(
        {
            "level": 3,
            "classes": [{"class_id": warrior_opt["id"], "class_name": "Warrior", "level": 3}],
            "talents": ["Hold the Line", "Shatter Wall"],
        },
        class_dict=warrior_opt,
        class_dicts=[warrior_opt],
    )
    assert conflict_sheet["talents"]["by_class"][0]["used_talent_trees"] == [
        "Vanguard",
        "Siegebreaker",
    ]
    assert any("restricted to 1 talent tree" in w for w in conflict_sheet["warnings"])


def test_monster_loot_and_equipage_bidirectional_cross_links() -> None:
    _seed_phase3_db()
    client = TestClient(create_app())

    # Monster detail includes resolved equipage_slug on equipped, loot, and steal
    monster_res = client.get("/v1/api/compendium/monsters/cinder-drake")
    assert monster_res.status_code == 200
    items = monster_res.json()["item"]["items"]
    assert items["equipped"][0]["equipage_name"] == "Flamebrand"
    assert items["equipped"][0]["equipage_slug"].endswith("-flamebrand")
    assert items["loot"][0]["equipage_name"] == "Crystal, Fire"
    assert items["loot"][0]["equipage_slug"].endswith("-crystal-fire")
    assert items["loot"][1]["name"] == "450gp"
    assert "equipage_id" not in items["loot"][1]
    assert items["steal"][0]["equipage_name"] == "Mythril"
    assert items["steal"][0]["equipage_slug"].endswith("-mythril")

    # Crafted item (Flamebrand) has forward crafting_recipe AND reverse dropped_by_monsters
    sword_res = client.get("/v1/api/compendium/equipage/flamebrand")
    assert sword_res.status_code == 200
    sword_body = sword_res.json()
    recipe = sword_body["crafting_recipe"]
    assert recipe["skill"] == "Smithing"
    assert recipe["dc"] == 18
    mat_by_name = {m["name"]: m for m in recipe["materials"]}
    assert mat_by_name["Mythril"]["quantity"] == 2
    assert mat_by_name["Mythril"]["equipage_slug"].endswith("-mythril")
    assert mat_by_name["Fire Crystal"]["quantity"] == 1
    assert mat_by_name["Fire Crystal"]["equipage_slug"].endswith("-crystal-fire")
    assert len(sword_body["dropped_by_monsters"]) == 1
    assert sword_body["dropped_by_monsters"][0]["name"] == "Cinder Drake"
    assert sword_body["dropped_by_monsters"][0]["drop_type"] == "equipped"

    # Resource item (Crystal, Fire) has reverse used_to_craft AND dropped_by_monsters
    crystal_res = client.get("/v1/api/compendium/equipage/crystal-fire")
    assert crystal_res.status_code == 200
    crystal_body = crystal_res.json()
    assert len(crystal_body["used_to_craft"]) == 1
    assert crystal_body["used_to_craft"][0]["name"] == "Flamebrand"
    assert crystal_body["used_to_craft"][0]["quantity"] == 1
    assert len(crystal_body["dropped_by_monsters"]) == 1
    assert crystal_body["dropped_by_monsters"][0]["name"] == "Cinder Drake"
    assert crystal_body["dropped_by_monsters"][0]["drop_type"] == "loot"
    assert crystal_body["dropped_by_monsters"][0]["drop_rate"] == "50%"


def test_aeons_query_filters_and_detail() -> None:
    _seed_phase3_db()
    client = TestClient(create_app())

    primal_res = client.get(
        "/v1/api/query", params={"type": "aeons", "category": "primal", "affinity": "Fire"}
    )
    assert primal_res.status_code == 200
    assert [row["name"] for row in primal_res.json()["results"]] == ["Sirius"]

    special_res = client.get(
        "/v1/api/query",
        params={"type": "aeons", "category": "special_summon", "idol_availability": "Legendary"},
    )
    assert special_res.status_code == 200
    assert [row["name"] for row in special_res.json()["results"]] == ["Nyx"]

    detail_res = client.get("/v1/api/compendium/aeons/sirius")
    assert detail_res.status_code == 200
    body = detail_res.json()
    assert body["item"]["title"] == "The Raging Flame"
    assert body["item"]["abilities"][1]["is_ultimate"] is True
    assert len(body["item"]["stat_progression"]) == 1
    assert body["related"][0]["name"] == "Nyx"
