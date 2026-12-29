"""Tests for High Arcana <-> Spell compatibility rules and Compendium item detail API."""

from __future__ import annotations

from fastapi.testclient import TestClient

from lastarctoolkit.database import configure_database, get_session, init_db
from lastarctoolkit.database.query import (
    create_book,
    create_classes,
    create_equipage,
    create_magicks,
    create_monsters,
    create_performances,
    create_races,
    create_skills,
    create_technicks,
)
from lastarctoolkit.shared.high_arcana_logic import (
    evaluate_high_arcana_compatibility,
    evaluate_high_arcana_spells,
    evaluate_spell_high_arcana,
)
from lastarctoolkit.web.backend.app import create_app

HIGH_ARCANA_FIXTURES = [
    {
        "name": "Adamant Spell",
        "description": "When casting an Adamant Spell, ignore Break Gauge penalties to the Spellcraft check.",
    },
    {
        "name": "Distant Spell",
        "description": "When casting a Distant Spell, double the spell's range.",
    },
    {
        "name": "Enlarged Spell",
        "description": "When casting an Enlarged Spell, double the spell's targeted area. This does not include secondary effects.",
    },
    {
        "name": "Intensified Spell",
        "description": "When casting an Intensified Spell, double the number of damage dice rolled.",
    },
    {
        "name": "Lingering Spell",
        "description": "When casting a Lingering Spell, double its duration. This only affects spells with a scaling duration.",
    },
    {
        "name": "Multi-Spell",
        "description": "When you cast a Multi-Spell, you may target a number of additional creatures equal to your Mnd modifier (min 1). This only works with spells that target a single creature. Spells that affect an area may not overlap when using this talent.",
    },
]

SPELL_FIXTURES = [
    {
        "name": "Chain Lightning",
        "school": "Red Magick",
        "mp_cost": 16,
        "description": "Unleash an arc of electricity that jumps from target to target.",
        "time": "Primary Action",
        "target": "One creature within 6 squares and line of sight.",
        "check": "Make a Spellcraft check. The result of the check determines the effect, if any.",
        "dc_effects": [
            {"dc": 20, "description": "Beat Ref Defence: 4d6 electric damage."},
            {"dc": 25, "description": "As DC 20, may target up to 4 creatures."},
        ],
        "special": "Uses the same check against all targets.",
    },
    {
        "name": "Fireball",
        "school": "Red Magick",
        "mp_cost": 16,
        "description": "Launch a sphere of fire at a foe.",
        "time": "Primary Action",
        "target": "One creature within 12 squares and line of sight.",
        "check": "Make a Spellcraft check. The result of the check determines the effect, if any.",
        "dc_effects": [
            {
                "dc": 20,
                "description": "Beat Ref Defence: target takes 4d6 fire damage. Adjacent creatures take half.",
            },
            {"dc": 25, "description": "As DC 20, except targets take 6d6 fire damage."},
        ],
        "special": "",
    },
    {
        "name": "Miasma",
        "school": "Black Magick",
        "mp_cost": 24,
        "description": "Release dark vapour around a target.",
        "time": "Primary Action",
        "target": "One creature with 12 squares and line of sight.",
        "check": "Make a Spellcraft check. The result of the check determines the effect, if any.",
        "dc_effects": [
            {
                "dc": 20,
                "description": "Beat Fort Defence: target and adjacent creatures take 4d6 dark damage. This is an area effect.",
            },
            {"dc": 25, "description": "As DC 20, except it affects all creatures within 2 squares of the target."},
        ],
        "special": "",
    },
    {
        "name": "Shockwave",
        "school": "Green Magick",
        "mp_cost": 10,
        "description": "Send a shockwave across the ground.",
        "time": "Primary Action",
        "target": "All creatures in a 6 square cone.",
        "check": "Make a Spellcraft check. Beat Ref Defence: 4d6 blunt damage. This is an area effect.",
        "dc_effects": [],
        "special": "",
    },
    {
        "name": "Gravity",
        "school": "Blue Magick",
        "mp_cost": 10,
        "description": "Crush a creature with heavy gravity.",
        "time": "Primary Action",
        "target": "One creature within 12 squares and line of sight.",
        "check": "Make a Spellcraft check. The result of the check determines the effect, if any.",
        "dc_effects": [
            {"dc": 20, "description": "Beat Fort Defence: encumbered until the start of your next turn."},
            {"dc": 25, "description": "As DC 20, but the duration is increased to 2 turns."},
            {"dc": 30, "description": "As DC 20, but the duration is increased to 3 turns."},
        ],
        "special": "",
    },
    {
        "name": "Haste",
        "school": "Blue Magick",
        "mp_cost": 4,
        "description": "Accelerate an ally.",
        "time": "Secondary Action",
        "target": "You, or a single creature within 12 squares and line of sight.",
        "check": "Make a Spellcraft check. The result of the check determines the effect, if any.",
        "dc_effects": [
            {"dc": 15, "description": "Target speed +2 for the duration of the encounter."},
            {"dc": 20, "description": "As DC 15, bonus increases to +3."},
        ],
        "special": "May be dispelled.",
    },
    {
        "name": "Tempest",
        "school": "Green Magick",
        "mp_cost": 10,
        "description": "Surround yourself in slashing winds.",
        "time": "Primary Action",
        "target": "You.",
        "check": "Make a Spellcraft check. The result of the check determines the effect, if any.",
        "dc_effects": [
            {"dc": 20, "description": "At the end of your turn, adjacent creatures take 4d6 slashing damage. This effect lasts for 2 turns."},
            {"dc": 25, "description": "As DC 20, but the effect lasts for 3 turns."},
        ],
        "special": "May be dispelled.",
    },
    {
        "name": "Corrode",
        "school": "Black Magick",
        "mp_cost": 24,
        "description": "Rust an item.",
        "time": "All-out Action",
        "target": "An unattended item within 6 squares and line of sight.",
        "check": "Make a Spellcraft check.",
        "dc_effects": [
            {"dc": 20, "description": "Moves item -1 step on Break Gauge."},
        ],
        "special": "",
    },
    {
        "name": "Cure",
        "school": "White Magick",
        "mp_cost": 6,
        "description": "Heal an ally.",
        "time": "Primary Action",
        "target": "You, or a single living creature within 6 squares and line of sight.",
        "check": "Make a Spellcraft check.",
        "dc_effects": [
            {"dc": 15, "description": "Healed an amount of HP equal to 5+ your character level."},
            {"dc": 20, "description": "Healed an amount of HP equal to 10+ your character level."},
        ],
        "special": "",
    },
]


def _compat_names(spell: dict) -> set[str]:
    return {
        item["name"]
        for item in evaluate_spell_high_arcana(
            spell, HIGH_ARCANA_FIXTURES, only_compatible=True
        )
    }


def test_high_arcana_rules_cover_range_area_damage_duration_and_multi_target() -> None:
    spells_by_name = {s["name"]: s for s in SPELL_FIXTURES}

    assert _compat_names(spells_by_name["Chain Lightning"]) == {
        "Adamant Spell",
        "Distant Spell",
        "Intensified Spell",
        "Multi-Spell",
    }

    # Fireball has secondary splash only (not an Enlarged Spell area effect)
    assert _compat_names(spells_by_name["Fireball"]) == {
        "Adamant Spell",
        "Distant Spell",
        "Intensified Spell",
        "Multi-Spell",
    }

    # Miasma targets one creature with 12 squares AND declares "This is an area effect"
    assert _compat_names(spells_by_name["Miasma"]) == {
        "Adamant Spell",
        "Distant Spell",
        "Enlarged Spell",
        "Intensified Spell",
        "Multi-Spell",
    }
    miasma_multi = evaluate_high_arcana_compatibility(
        spells_by_name["Miasma"], HIGH_ARCANA_FIXTURES[5]
    )
    assert miasma_multi.compatible is True
    assert miasma_multi.note is not None and "overlap" in miasma_multi.note.lower()

    # Shockwave is a 6-square cone: Enlarged + Intensified + Adamant, NOT Distant/Multi/Lingering
    assert _compat_names(spells_by_name["Shockwave"]) == {
        "Adamant Spell",
        "Enlarged Spell",
        "Intensified Spell",
    }

    # Gravity has a scaling turn duration (2 turns -> 3 turns)
    assert _compat_names(spells_by_name["Gravity"]) == {
        "Adamant Spell",
        "Distant Spell",
        "Lingering Spell",
        "Multi-Spell",
    }

    # Haste has fixed "duration of the encounter" -> NOT Lingering
    assert _compat_names(spells_by_name["Haste"]) == {
        "Adamant Spell",
        "Distant Spell",
        "Multi-Spell",
    }

    # Tempest is Target: You with adjacent damage aura and scaling turns
    assert _compat_names(spells_by_name["Tempest"]) == {
        "Adamant Spell",
        "Enlarged Spell",
        "Intensified Spell",
        "Lingering Spell",
    }

    # Corrode targets an item (not a creature) -> Distant, NOT Multi-Spell
    assert _compat_names(spells_by_name["Corrode"]) == {
        "Adamant Spell",
        "Distant Spell",
    }

    # Cure heals flat HP (no damage dice) -> NOT Intensified
    assert _compat_names(spells_by_name["Cure"]) == {
        "Adamant Spell",
        "Distant Spell",
        "Multi-Spell",
    }

    lingering_spells = evaluate_high_arcana_spells(
        HIGH_ARCANA_FIXTURES[4], SPELL_FIXTURES
    )
    assert {s["name"] for s in lingering_spells} == {"Gravity", "Tempest"}


def test_compendium_item_and_high_arcana_api_endpoints(tmp_path) -> None:
    configure_database("sqlite://")
    init_db()

    with get_session() as session:
        book = create_book(session, "Core Rulebook")
        create_magicks(
            session,
            book,
            {
                "schools": [
                    {"name": "Red Magick", "description": "Elemental destruction."},
                    {"name": "Blue Magick", "description": "Time and space."},
                    {"name": "Black Magick", "description": "Dark affliction."},
                ],
                "spells": SPELL_FIXTURES[:6],
                "high_arcana": HIGH_ARCANA_FIXTURES,
            },
        )
        create_equipage(
            session,
            book,
            {
                "Axes": [
                    {
                        "name": "Battleaxe",
                        "cost": "400",
                        "availability": "Common",
                        "bulk": "1 bulk",
                        "damage": "1d10 Slashing",
                        "description": "Reliable war axe.",
                    },
                    {
                        "name": "Berserker's Labrys",
                        "cost": "31,600",
                        "availability": "Epic",
                        "bulk": "2 bulk",
                        "damage": "2d12+4 Slashing",
                        "crafting": "Smithing DC 40",
                        "cursed_item": "You may become confused at the start of each turn.",
                        "description": "This cursed weapon is mighty and terrible.",
                    },
                ]
            },
        )
        create_monsters(
            session,
            book,
            [
                {
                    "name": "Goblin Skirmisher",
                    "header": {"cr": "1/2", "level": "1", "size": "Small", "type": "Goblin", "hp": "18"},
                    "defence": {"ref": "15", "fort": "10", "will": "9"},
                    "offence": {"attacks": ["Melee Short Sword +4 (1d6+1)"]},
                    "statistics": {"attributes": {"str": "10", "agi": "14"}},
                    "abilities": [{"name": "Pack Tactics", "description": "Gains flanking bonus."}],
                },
                {
                    "name": "Owlbear Matriarch",
                    "header": {"cr": "4", "level": "5", "size": "Large", "type": "Beast", "hp": "78"},
                    "defence": {"ref": "16", "fort": "18", "will": "13"},
                    "offence": {"attacks": ["Melee Rend Claws +8 (2d8+4)"]},
                    "statistics": {"attributes": {"str": "19", "agi": "14"}},
                    "abilities": [{"name": "Territorial Screech", "description": "Shakes foes."}],
                },
            ],
        )
        create_classes(
            session,
            book,
            [
                {"name": "Knight", "description": "Armoured defender.", "hit_points": "30+Vit"},
                {"name": "Mage", "description": "Arcane caster.", "hit_points": "18+Vit"},
            ],
        )
        create_races(
            session,
            book,
            [
                {"name": "Human", "metadata": {"size": "Medium"}, "traits": [{"name": "Versatile", "description": "Adaptable."}]},
                {"name": "Elf", "metadata": {"size": "Medium"}, "traits": [{"name": "Keen Sight", "description": "Sharp eyes."}]},
            ],
        )
        create_skills(
            session,
            book,
            [
                {"name": "Athletics", "attribute": "Str", "description": "Physical feats."},
                {"name": "Spellcraft", "attribute": "Mnd", "description": "Channel magick."},
            ],
        )
        create_technicks(
            session,
            book,
            [
                {"name": "Power Attack", "description": "Trade accuracy for damage."},
                {"name": "Cleave", "description": "Strike adjacent foes."},
            ],
        )
        create_performances(
            session,
            book,
            [
                {"name": "Battle Hymn", "description": "Inspires allies.", "check": "Perform"},
                {"name": "Dirge", "description": "Weakens enemies.", "check": "Perform"},
            ],
        )
        session.commit()

    app = create_app(frontend_dist_dir=tmp_path / "missing-dist")
    client = TestClient(app)

    # 1. Lookup spell by slug -> includes siblings and compatible_high_arcana
    spell_resp = client.get("/v1/api/compendium/magick/chain-lightning")
    assert spell_resp.status_code == 200
    spell_data = spell_resp.json()
    assert spell_data["type"] == "magick"
    assert spell_data["item"]["name"] == "Chain Lightning"
    assert spell_data["source"]["name"] == "Core Rulebook"
    assert {s["name"] for s in spell_data["siblings"]} == {"Chain Lightning", "Fireball"}
    compat_names = {
        a["name"] for a in spell_data["compatible_high_arcana"] if a["compatible"]
    }
    assert compat_names == {
        "Adamant Spell",
        "Distant Spell",
        "Intensified Spell",
        "Multi-Spell",
    }

    # 2. Lookup High Arcana by "{id}-{slug}" -> includes compatible_spells
    lingering_entry = next(
        a for a in spell_data["compatible_high_arcana"] if a["name"] == "Lingering Spell"
    )
    ha_resp = client.get(f"/v1/api/compendium/high_arcana/{lingering_entry['slug']}")
    assert ha_resp.status_code == 200
    ha_data = ha_resp.json()
    assert ha_data["item"]["name"] == "Lingering Spell"
    assert [s["name"] for s in ha_data["compatible_spells"]] == ["Gravity"]

    # 3. Dedicated High Arcana compatibility endpoint
    pair_resp = client.get(
        "/v1/api/compendium/high-arcana/compatibility",
        params={
            "spell_id": spell_data["item"]["id"],
            "high_arcana_id": lingering_entry["id"],
        },
    )
    assert pair_resp.status_code == 200
    assert pair_resp.json()["compatible"] is False

    spell_compat_resp = client.get(
        "/v1/api/compendium/high-arcana/compatibility",
        params={"spell_id": spell_data["item"]["id"]},
    )
    assert spell_compat_resp.status_code == 200
    assert spell_compat_resp.json()["compatible_count"] == 4

    # 4. Equipage lookup by slug includes previous neighbor and related items
    eq_resp = client.get("/v1/api/compendium/equipage/berserker-s-labrys")
    assert eq_resp.status_code == 200
    eq_data = eq_resp.json()
    assert eq_data["item"]["name"] == "Berserker's Labrys"
    assert eq_data["previous"]["name"] == "Battleaxe"
    assert [r["name"] for r in eq_data["related"]] == ["Battleaxe"]

    # 5. Monster lookup by slug (with related monsters exercising m.challenge_rating)
    mon_resp = client.get("/v1/api/compendium/monsters/owlbear-matriarch")
    assert mon_resp.status_code == 200
    mon_data = mon_resp.json()
    assert mon_data["item"]["name"] == "Owlbear Matriarch"
    assert mon_data["previous"]["name"] == "Goblin Skirmisher"
    assert [r["name"] for r in mon_data["related"]] == ["Goblin Skirmisher"]
    assert "CR 1/2" in mon_data["related"][0]["subtitle"]

    # 6. Verify remaining 5 compendium categories return 200 with related entries
    for cat, slug, expected_name in (
        ("classes", "knight", "Knight"),
        ("races", "human", "Human"),
        ("skills", "athletics", "Athletics"),
        ("technicks", "power-attack", "Power Attack"),
        ("performances", "battle-hymn", "Battle Hymn"),
    ):
        resp = client.get(f"/v1/api/compendium/{cat}/{slug}")
        assert resp.status_code == 200, f"Failed for {cat}/{slug}: {resp.text}"
        body = resp.json()
        assert body["item"]["name"] == expected_name
        assert len(body["related"]) >= 1

    # 6b. Specialized skill/technick slugs (e.g. Lore (Arcana), Weapon Focus (Longsword))
    spec_skill_resp = client.get("/v1/api/compendium/skills/athletics-climbing")
    assert spec_skill_resp.status_code == 200
    assert spec_skill_resp.json()["item"]["name"] == "Athletics"

    spec_tech_resp = client.get("/v1/api/compendium/technicks/power-attack-greataxe")
    assert spec_tech_resp.status_code == 200
    assert spec_tech_resp.json()["item"]["name"] == "Power Attack"

    # 7. Error handling (400 / 404)
    assert client.get("/v1/api/compendium/invalid-type/foo").status_code == 400
    assert client.get("/v1/api/compendium/monsters/nonexistent-beast").status_code == 404
    assert client.get("/v1/api/compendium/high-arcana/compatibility").status_code == 400


def test_compendium_item_prefers_canonical_non_stub_over_monster_and_class_stubs(tmp_path) -> None:
    """Parameterized/aliased links must resolve to full canonical entries instead of FK stubs."""

    configure_database("sqlite://")
    init_db()

    with get_session() as session:
        core_book = create_book(session, "Core Rulebook")
        supp_book = create_book(session, "Bestiary Supplement")

        create_skills(
            session,
            core_book,
            [
                {
                    "name": "Lore",
                    "attribute": "Int",
                    "description": "Recall specialised knowledge across academic fields.",
                },
                {
                    "name": "Perform",
                    "attribute": "Chr",
                    "description": "Entertain audiences and channel bardic performances.",
                },
                {
                    "name": "Light Weapon",
                    "attribute": "Agi",
                    "description": "Attack with light and agile weapons.",
                },
            ],
        )
        create_technicks(
            session,
            core_book,
            [
                {
                    "name": "Weapon Proficiency",
                    "description": "Select one weapon group and ignore the -5 penalty.",
                    "special": "May be taken multiple times.",
                },
                {
                    "name": "Armour Proficiency (light)",
                    "description": "Wear light armour without armour check penalties.",
                },
                {
                    "name": "Armour Proficiency (heavy)",
                    "description": "Wear heavy armour without armour check penalties.",
                },
                {
                    "name": "Skill Focus",
                    "description": "Gain a +5 bonus to checks with a chosen skill.",
                },
                {
                    "name": "Bardic Study",
                    "description": "Learn additional bardic performances.",
                },
            ],
        )
        # Create monster & class records that generate descriptionless FK stubs
        create_classes(
            session,
            core_book,
            [
                {
                    "name": "Bard",
                    "description": "Inspiring performer.",
                    "hit_points": "24+Vit",
                    "class_skills": {
                        "trained": "4 + Int",
                        "skills": [
                            "Lore (taken individually)",
                            "Perform (taken individually)",
                        ],
                    },
                    "starting_technicks": [
                        "Armour Proficiency (light)",
                        "Bardic Study*",
                    ],
                }
            ],
        )
        create_monsters(
            session,
            supp_book,
            [
                {
                    "name": "Acolyte",
                    "header": {"cr": "2", "languages": "Common, Celestial"},
                    "statistics": {
                        "technicks": [
                            "Weapon Proficiency (knives, staves)",
                            "Skill Focus (persuasion, spellcraft)",
                            "Armour Proficiency (light, heavy)",
                        ],
                        "skills": {
                            "lore (terrestrial)": "+10",
                            "perform (instrument)": "+12",
                            "light wpn": "+8",
                        },
                    },
                }
            ],
        )
        session.commit()

        from lastarctoolkit.database.query.technick import get_technick_by_name

        stub_wp = get_technick_by_name(
            session, "Weapon Proficiency (knives, staves)", source_id=supp_book.uuid
        )
        assert stub_wp is not None
        assert stub_wp.description == ""
        stub_wp_id = stub_wp.id
        supp_uuid = str(supp_book.uuid)

    app = create_app(frontend_dist_dir=tmp_path / "missing-dist")
    client = TestClient(app)

    # Slug matching a stub in the DB must resolve to the canonical non-stub entry
    wp_resp = client.get("/v1/api/compendium/technicks/weapon-proficiency-knives-staves")
    assert wp_resp.status_code == 200
    assert wp_resp.json()["item"]["name"] == "Weapon Proficiency"
    assert "weapon group" in wp_resp.json()["item"]["description"].lower()

    # Even if scoped to the supplement book that only has the stub, fall back to canonical non-stub
    wp_scoped = client.get(
        "/v1/api/compendium/technicks/weapon-proficiency-knives-staves",
        params={"source_id": supp_uuid},
    )
    assert wp_scoped.status_code == 200
    assert wp_scoped.json()["item"]["name"] == "Weapon Proficiency"
    assert wp_scoped.json()["item"]["description"] != ""

    # Even direct lookup by the stub's numeric ID redirects to the canonical non-stub entry
    wp_by_stub_id = client.get(f"/v1/api/compendium/technicks/{stub_wp_id}")
    assert wp_by_stub_id.status_code == 200
    assert wp_by_stub_id.json()["item"]["name"] == "Weapon Proficiency"
    assert wp_by_stub_id.json()["item"]["description"] != ""

    # Skill Focus, Armour Proficiency (US spelling & multi-qualifier), Bardic Study*
    sf_resp = client.get("/v1/api/compendium/technicks/skill-focus-persuasion-spellcraft")
    assert sf_resp.status_code == 200
    assert sf_resp.json()["item"]["name"] == "Skill Focus"
    assert sf_resp.json()["item"]["description"] != ""

    armor_us = client.get("/v1/api/compendium/technicks/armor-proficiency-heavy")
    assert armor_us.status_code == 200
    assert armor_us.json()["item"]["name"] == "Armour Proficiency (heavy)"
    assert armor_us.json()["item"]["description"] != ""

    bardic_resp = client.get("/v1/api/compendium/technicks/bardic-study")
    assert bardic_resp.status_code == 200
    assert bardic_resp.json()["item"]["name"] == "Bardic Study"
    assert bardic_resp.json()["item"]["description"] != ""

    # Specialized skills & aliases resolve to canonical non-stub skills instead of FK stubs
    for slug, expected_name in (
        ("lore-taken-individually", "Lore"),
        ("lore-terrestrial", "Lore"),
        ("perform-taken-individually", "Perform"),
        ("perform-instrument", "Perform"),
        ("light-wpn", "Light Weapon"),
    ):
        resp = client.get(f"/v1/api/compendium/skills/{slug}")
        assert resp.status_code == 200, f"Failed for {slug}: {resp.text}"
        assert resp.json()["item"]["name"] == expected_name
        assert resp.json()["item"]["description"] != ""
