"""Tests for Equipage crafting recipe parsing and bidirectional material links."""

from __future__ import annotations

from lastarctoolkit.database import (
    configure_database,
    get_session,
    init_db,
    populate_database,
)
from lastarctoolkit.database.query.equipage import (
    equipage_to_dict,
    get_equipage,
    get_equipage_by_name,
)
from lastarctoolkit.shared.parser import parse_crafting_recipe


def test_parse_crafting_recipe_handles_all_book_formats() -> None:
    """parse_crafting_recipe extracts skill, DC, and leading/trailing material quantities."""

    assert parse_crafting_recipe("Smithing: DC 15") == {
        "skill": "Smithing",
        "dc": 15,
        "materials": [],
    }
    assert parse_crafting_recipe("Alchemy: DC 25 (2 Poison Bulb)") == {
        "skill": "Alchemy",
        "dc": 25,
        "materials": [{"name": "Poison Bulb", "quantity": 2}],
    }
    assert parse_crafting_recipe(
        "Smithing: DC 40 (Daemon Heart, Orichalcum 2)"
    ) == {
        "skill": "Smithing",
        "dc": 40,
        "materials": [
            {"name": "Daemon Heart", "quantity": 1},
            {"name": "Orichalcum", "quantity": 2},
        ],
    }
    assert parse_crafting_recipe("Alchemy: DC N/A") == {
        "skill": "Alchemy",
        "dc": None,
        "materials": [],
    }
    assert parse_crafting_recipe("Smithing: N/A") == {
        "skill": "Smithing",
        "dc": None,
        "materials": [],
    }
    assert parse_crafting_recipe(None) is None
    assert parse_crafting_recipe("") is None


def test_equipage_crafting_materials_link_bidirectionally_across_books() -> None:
    """Crafting materials link to Resources across books regardless of import order."""

    test_engine = configure_database("sqlite://")
    init_db(test_engine)

    # Import supplement Equipage FIRST (before corebook Resources exist)
    supp_book = populate_database(
        {
            "equipage": [
                {
                    "name": "Flame Whip",
                    "category": "Whips",
                    "cost": "2,400",
                    "crafting": "Smithing: DC 30 (Flame Crystal 2, Fae Wood, Venomous Fang)",
                },
                {
                    "name": "Simple Club",
                    "category": "Bludgeons",
                    "cost": "50",
                    "crafting": "Smithing: DC 15",
                },
            ]
        },
        source_name="Atlas and Gazetteer",
    )

    # Import corebook Resources SECOND -> populate_database back-links all materials!
    core_book = populate_database(
        {
            "equipage": [
                {"name": "Crystal, Fire", "category": "Resources", "cost": "100"},
                {"name": "Wood, Fae", "category": "Resources", "cost": "250"},
                {"name": "Fang, Poison", "category": "Resources", "cost": "80"},
            ]
        },
        source_name="Rules Cyclopedia",
    )

    with get_session() as session:
        whips = get_equipage(session, source_id=supp_book.uuid, category="Whips")
        assert len(whips) == 1
        whip_dict = equipage_to_dict(whips[0])
        assert whip_dict["crafting_materials"] == [
            {
                "name": "Flame Crystal",
                "quantity": 2,
                "craft_skill": "Smithing",
                "craft_dc": 30,
                "equipage_id": whips[0].crafting_materials[0].material_equipage_id,
                "equipage_name": "Crystal, Fire",
                "equipage_category": "Resources",
                "equipage_source_id": str(core_book.uuid),
            },
            {
                "name": "Fae Wood",
                "quantity": 1,
                "craft_skill": "Smithing",
                "craft_dc": 30,
                "equipage_id": whips[0].crafting_materials[1].material_equipage_id,
                "equipage_name": "Wood, Fae",
                "equipage_category": "Resources",
                "equipage_source_id": str(core_book.uuid),
            },
            {
                "name": "Venomous Fang",
                "quantity": 1,
                "craft_skill": "Smithing",
                "craft_dc": 30,
                "equipage_id": whips[0].crafting_materials[2].material_equipage_id,
                "equipage_name": "Fang, Poison",
                "equipage_category": "Resources",
                "equipage_source_id": str(core_book.uuid),
            },
        ]

        # Simple Club has no material ingredients -> crafting_materials omitted cleanly
        club = get_equipage_by_name(session, "Simple Club", source_id=supp_book.uuid)
        assert club is not None
        assert "crafting_materials" not in equipage_to_dict(club)

        # Reverse relationship on Resource shows every item it crafts!
        fire_crystal = get_equipage_by_name(
            session, "Crystal, Fire", source_id=core_book.uuid
        )
        assert fire_crystal is not None
        assert [
            (link.equipage.name, link.quantity, link.craft_dc)
            for link in fire_crystal.used_in_crafting
        ] == [("Flame Whip", 2, 30)]
