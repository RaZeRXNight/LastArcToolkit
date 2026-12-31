"""Tests for Monster Items (Equipped/Loot/Steal) extraction and Equipage linking."""

from __future__ import annotations

from fastapi.testclient import TestClient

from lastarctoolkit.dataExtractors.parsers.monsterParser import monsterParser
from lastarctoolkit.database import (
    configure_database,
    get_session,
    init_db,
    populate_database,
)
from lastarctoolkit.database.query.monster import (
    get_monster_by_name,
    get_monsters,
    monster_to_dict,
)
from lastarctoolkit.web.backend.app import create_app


def test_monster_parser_extracts_equipped_loot_and_steal_sections() -> None:
    """Equipped/Equip/Equipment, Loot, and Steal sub-lines parse cleanly and stop before footers."""

    sample = """
Animist
CR 3
Neutral Medium Elf 4
XP 600
Defence
Ref 16
Offence
Melee Spear +4 (1d8+2)
Statistics
Attributes Str +1
Abilities
Nature's Call: Communes with beasts.
Items
Equipped Spear, Wooden Breastplate
Loot Wooden Breastplate (5%), Panacea (20%), Spear
(50%), Elfwort (95%), and 500gp
Steal Alchemy Kit, (20%), Medical Kit (50%),
Elfwort (95%)
*Includes 2 points from Elf Heritage.
The Thalassian Circle
This group is devoted to the protection of the Vallerian Faewood.

Pack Alpha
CR 8
Neutral Large Lycan 8
XP 2,000
Defence
Ref 20
Items
Equipment Metal Jerkin, 2 Mythril Blades
Loot Moondust (5%), Metal Jerkin (20%), and 4,700gp
Steal Moondust (5%), 2d4 Wooden Arrows (95%)
Undead
Reanimated corpses and disembodied spirits are dark forces.

Naga
CR 5
Neutral Large Beast 6
XP 1,200
Defence
Ref 17
Items
Equip Dancer’s Mail, Dancing Sabre
Loot Dancing Sabre (5%), Dancer’s Mail (20%)
Steal Moondust (5%), Nothing (20%)
"""
    monsters = monsterParser(sample).parse()
    assert [m["name"] for m in monsters] == ["Animist", "Pack Alpha", "Naga"]

    animist = monsters[0]
    assert animist["items"] == {
        "equipped": [
            {"name": "Spear"},
            {"name": "Wooden Breastplate"},
        ],
        "loot": [
            {"name": "Wooden Breastplate", "drop_rate": "5%"},
            {"name": "Panacea", "drop_rate": "20%"},
            {"name": "Spear", "drop_rate": "50%"},
            {"name": "Elfwort", "drop_rate": "95%"},
            {"name": "500gp", "quantity": "500gp"},
        ],
        "steal": [
            {"name": "Alchemy Kit", "drop_rate": "20%"},
            {"name": "Medical Kit", "drop_rate": "50%"},
            {"name": "Elfwort", "drop_rate": "95%"},
        ],
    }

    alpha = monsters[1]
    assert alpha["items"] == {
        "equipped": [
            {"name": "Metal Jerkin"},
            {"name": "Mythril Blades", "quantity": "2"},
        ],
        "loot": [
            {"name": "Moondust", "drop_rate": "5%"},
            {"name": "Metal Jerkin", "drop_rate": "20%"},
            {"name": "4,700gp", "quantity": "4,700gp"},
        ],
        "steal": [
            {"name": "Moondust", "drop_rate": "5%"},
            {"name": "Wooden Arrows", "quantity": "2d4", "drop_rate": "95%"},
        ],
    }

    naga = monsters[2]
    assert naga["items"] == {
        "equipped": [
            {"name": "Dancer’s Mail"},
            {"name": "Dancing Sabre"},
        ],
        "loot": [
            {"name": "Dancing Sabre", "drop_rate": "5%"},
            {"name": "Dancer’s Mail", "drop_rate": "20%"},
        ],
        "steal": [
            {"name": "Moondust", "drop_rate": "5%"},
            {"name": "Nothing", "drop_rate": "20%"},
        ],
    }


def test_monster_parser_handles_pdf_typos_and_none_loot() -> None:
    """Known PDF typos in drop rates, commas, gold, and None drops are normalized."""

    sample = """
Edge Boss
CR 10
Neutral Medium Human 10
XP 3,200
Defence
Ref 22
Items
Equipped Gilded Armour**, Tyrfing
Loot Jade Amulet (95*), Beast Horn (50%, Beast Mane (95%), Unicorn Horn 20%, Tyrfing and Cursed Soulstone, & 4.700gp
Steal Remedy (50%) 2d4 Sapping Bolts (95%), Ammonia Salt (505%), Dragon Bone (5)%), 2,000 (50%)

Vouivre
CR 7
Neutral Large Dragon 8
XP 1,800
Defence
Ref 19
Items
Loot None
Steal None
"""
    monsters = monsterParser(sample).parse()
    assert len(monsters) == 2

    boss = monsters[0]
    assert boss["items"]["equipped"] == [
        {"name": "Gilded Armour", "notes": "**"},
        {"name": "Tyrfing"},
    ]
    assert boss["items"]["loot"] == [
        {"name": "Jade Amulet", "drop_rate": "95%"},
        {"name": "Beast Horn", "drop_rate": "50%"},
        {"name": "Beast Mane", "drop_rate": "95%"},
        {"name": "Unicorn Horn", "drop_rate": "20%"},
        {"name": "Tyrfing"},
        {"name": "Cursed Soulstone"},
        {"name": "4,700gp", "quantity": "4,700gp"},
    ]
    assert boss["items"]["steal"] == [
        {"name": "Remedy", "drop_rate": "50%"},
        {"name": "Sapping Bolts", "quantity": "2d4", "drop_rate": "95%"},
        {"name": "Ammonia Salt", "drop_rate": "50%"},
        {"name": "Dragon Bone", "drop_rate": "5%"},
        {"name": "2,000gp", "quantity": "2,000gp", "drop_rate": "50%"},
    ]

    # Vouivre has Loot None / Steal None -> no items emitted.
    assert "items" not in monsters[1]


def test_monster_loot_links_to_equipage_across_books_in_any_import_order() -> None:
    """MonsterLoot rows resolve canonical Equipage IDs regardless of book import order."""

    test_engine = configure_database("sqlite://")
    init_db(test_engine)

    # Import supplement monsters FIRST (before corebook Equipage exists)
    supp_book = populate_database(
        {
            "monsters": [
                {
                    "name": "Goblin Trapper",
                    "header": {"cr": "5"},
                    "items": {
                        "equipped": [
                            {"name": "2 Mythril Blades", "quantity": "2"},
                            {"name": "Thieve's Gloves"},
                        ],
                        "loot": [
                            {"name": "Poisoner’s Stilletto", "drop_rate": "5%"},
                            {"name": "Beast Scales", "drop_rate": "50%"},
                            {"name": "Fire Crystal", "drop_rate": "95%"},
                            {"name": "Wooden Arrows", "quantity": "2d4", "drop_rate": "95%"},
                            {"name": "1,500gp", "quantity": "1,500gp"},
                        ],
                        "steal": [
                            {"name": "Mega Ether", "drop_rate": "20%"},
                            {"name": "Nothing", "drop_rate": "50%"},
                            {"name": "Mystery Relic", "drop_rate": "95%"},
                        ],
                    },
                }
            ]
        },
        source_name="Atlas and Gazetteer",
    )

    # Now import corebook Equipage SECOND -> populate_database should back-link monster_loot!
    core_book = populate_database(
        {
            "equipage": [
                {"name": "Mythril Blade", "category": "Swords", "cost": "1000"},
                {"name": "Thieves' Gloves", "category": "Accessories", "cost": "800"},
                {"name": "Poisoner's Stiletto", "category": "Knives", "cost": "600"},
                {"name": "Scale, Beast", "category": "Resources", "cost": "50"},
                {"name": "Crystal, Fire", "category": "Resources", "cost": "100"},
                {"name": "Wooden Arrows (10)", "category": "Arrows", "cost": "20"},
                {"name": "Mega-Ether", "category": "Potions", "cost": "400"},
            ]
        },
        source_name="Rules Cyclopedia",
    )

    with get_session() as session:
        monsters = get_monsters(session, source_id=supp_book.uuid)
        assert len(monsters) == 1
        payload = monster_to_dict(monsters[0])
        assert "items" in payload

        # Currency, Nothing, and uncatalogued Mystery Relic remain unlinked; real gear links to core_book Equipage!
        equipped_by_name = {
            e["name"]: e for e in payload["items"]["equipped"]
        }
        assert equipped_by_name["Thieve's Gloves"]["equipage_name"] == "Thieves' Gloves"
        assert equipped_by_name["Thieve's Gloves"]["equipage_category"] == "Accessories"
        assert equipped_by_name["Thieve's Gloves"]["equipage_source_id"] == str(core_book.uuid)

        loot_by_name = {e["name"]: e for e in payload["items"]["loot"]}
        assert loot_by_name["Poisoner’s Stilletto"]["equipage_name"] == "Poisoner's Stiletto"
        assert loot_by_name["Beast Scales"]["equipage_name"] == "Scale, Beast"
        assert loot_by_name["Fire Crystal"]["equipage_name"] == "Crystal, Fire"
        assert loot_by_name["Wooden Arrows"]["equipage_name"] == "Wooden Arrows (10)"
        assert "equipage_id" not in loot_by_name["1,500gp"]

        steal_by_name = {e["name"]: e for e in payload["items"]["steal"]}
        assert steal_by_name["Mega Ether"]["equipage_name"] == "Mega-Ether"
        assert "equipage_id" not in steal_by_name["Nothing"]
        assert "equipage_id" not in steal_by_name["Mystery Relic"]

        # Verify FastAPI Compendium endpoint exposes the serialized items payload
        goblin = get_monster_by_name(session, "Goblin Trapper")
        assert goblin is not None
        goblin_id = goblin.id

    client = TestClient(create_app())
    resp = client.get(f"/v1/api/compendium/monsters/{goblin_id}")
    assert resp.status_code == 200
    detail = resp.json()
    assert detail["item"]["items"]["loot"][0]["equipage_name"] == "Poisoner's Stiletto"
