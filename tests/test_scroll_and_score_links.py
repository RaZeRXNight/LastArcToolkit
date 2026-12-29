"""Tests for Magick Scroll and Orchestral Score Compendium linking."""

from __future__ import annotations

from fastapi.testclient import TestClient

from lastarctoolkit.database import configure_database, get_session, populate_database
from lastarctoolkit.database.query.compendium_item import get_compendium_item_detail
from lastarctoolkit.database.query.equipage import (
    equipage_to_dict,
    extract_scroll_or_score_target,
    get_equipage_by_name,
    is_magick_scroll_category,
    is_orchestral_score_category,
)
from lastarctoolkit.web.backend import app


def _seed_scrolls_and_scores():
    configure_database("sqlite://")
    return populate_database(
        {
            "magick": {
                "schools": [
                    {"name": "Black Magick", "description": "Dark magick."},
                    {"name": "Blue Magick", "description": "Arcane control magick."},
                ],
                "spells": [
                    {
                        "name": "Aphasia",
                        "school": "Black Magick",
                        "mp_cost": 4,
                        "description": "Suppresses the target's speech.",
                        "time": "Primary Action",
                        "target": "One creature within 12 squares",
                    },
                    {
                        "name": "Haste",
                        "school": "Blue Magick",
                        "mp_cost": 10,
                        "description": "Accelerates an ally.",
                        "time": "Primary Action",
                        "target": "One ally",
                    },
                ],
                "high_arcana": [],
            },
            "performances": [
                {
                    "name": "Beau Capriccio",
                    "description": "An elegant tune boosting Will Defence.",
                    "check": "Make a Perform check.",
                    "dc_effects": [],
                    "special": "",
                }
            ],
            "equipage": [
                {
                    "name": "Aphasia",
                    "category": "Black Magick Scrolls",
                    "cost": "200",
                    "effect": "Learn Aphasia.",
                    "description": "Learn Aphasia.",
                    "availability": "Common",
                },
                {
                    "name": "Haste",
                    "category": "Blue Magick Scrolls",
                    "cost": "500",
                    "effect": "Learn Haste.",
                    "description": "Learn Haste.",
                    "availability": "Uncommon",
                },
                {
                    "name": "Beau Capriccio",
                    "category": "Orchestral Scores",
                    "cost": "300",
                    "effect": "Learn Beau Capriccio.",
                    "description": "Learn Beau Capriccio.",
                    "availability": "Common",
                },
                {
                    "name": "Potion",
                    "category": "Potions",
                    "cost": "100",
                    "effect": "Restores 2d6 HP.",
                    "description": "Restores 2d6 HP.",
                    "availability": "Common",
                },
            ],
        },
        source_name="Core Rulebook",
    )


def test_scroll_and_score_category_helpers() -> None:
    assert is_magick_scroll_category("Black Magick Scrolls") is True
    assert is_magick_scroll_category("White Magick Scrolls") is True
    assert is_magick_scroll_category("Orchestral Scores") is False
    assert is_orchestral_score_category("Orchestral Scores") is True
    assert is_orchestral_score_category("Potions") is False

    assert extract_scroll_or_score_target(
        "Aphasia", "Black Magick Scrolls", description="Learn Aphasia."
    ) == ("magick", "Aphasia")
    assert extract_scroll_or_score_target(
        "Scroll of Haste", "Blue Magick Scrolls", description="A dusty scroll."
    ) == ("magick", "Haste")
    assert extract_scroll_or_score_target(
        "Beau Capriccio", "Orchestral Scores", effect="Learn Beau Capriccio."
    ) == ("performances", "Beau Capriccio")
    assert (
        extract_scroll_or_score_target("Potion", "Potions", description="Heals HP.")
        is None
    )


def test_equipage_to_dict_and_compendium_detail_link_scrolls_and_scores() -> None:
    book = _seed_scrolls_and_scores()

    with get_session() as session:
        aphasia_scroll = get_equipage_by_name(
            session, "Aphasia", source_id=book.uuid, category="Black Magick Scrolls"
        )
        assert aphasia_scroll is not None
        scroll_dict = equipage_to_dict(aphasia_scroll)
        assert scroll_dict["magicks"] == ["Aphasia"]
        assert "performances" not in scroll_dict

        score = get_equipage_by_name(
            session, "Beau Capriccio", source_id=book.uuid, category="Orchestral Scores"
        )
        assert score is not None
        score_dict = equipage_to_dict(score)
        assert score_dict["performances"] == ["Beau Capriccio"]
        assert "magicks" not in score_dict

        potion = get_equipage_by_name(
            session, "Potion", source_id=book.uuid, category="Potions"
        )
        assert potion is not None
        potion_dict = equipage_to_dict(potion)
        assert "magicks" not in potion_dict
        assert "performances" not in potion_dict

        scroll_detail = get_compendium_item_detail(
            session, "equipage", str(aphasia_scroll.id)
        )
        assert scroll_detail is not None
        assert scroll_detail["linked_entry"]["type"] == "magick"
        assert scroll_detail["linked_entry"]["name"] == "Aphasia"
        assert scroll_detail["linked_entry"]["school"] == "Black Magick"
        assert scroll_detail["linked_entry"]["mp_cost"] == 4
        assert scroll_detail["linked_entry"]["slug"].endswith("-aphasia")

        score_detail = get_compendium_item_detail(session, "equipage", str(score.id))
        assert score_detail is not None
        assert score_detail["linked_entry"]["type"] == "performances"
        assert score_detail["linked_entry"]["name"] == "Beau Capriccio"
        assert score_detail["linked_entry"]["check"] == "Make a Perform check."
        assert score_detail["linked_entry"]["slug"].endswith("-beau-capriccio")

        potion_detail = get_compendium_item_detail(session, "equipage", str(potion.id))
        assert potion_detail is not None
        assert "linked_entry" not in potion_detail


def test_compendium_api_exposes_scroll_and_score_links() -> None:
    _seed_scrolls_and_scores()
    client = TestClient(app)

    query_res = client.get("/v1/api/query", params={"type": "equipage", "category": "Black Magick Scrolls"})
    assert query_res.status_code == 200
    scroll_row = query_res.json()["results"][0]
    assert scroll_row["magicks"] == ["Aphasia"]

    detail_res = client.get(f"/v1/api/compendium/equipage/{scroll_row['id']}-aphasia")
    assert detail_res.status_code == 200
    detail_json = detail_res.json()
    assert detail_json["linked_entry"]["type"] == "magick"
    assert detail_json["linked_entry"]["name"] == "Aphasia"

    score_query = client.get("/v1/api/query", params={"type": "equipage", "category": "Orchestral Scores"})
    assert score_query.status_code == 200
    score_row = score_query.json()["results"][0]
    assert score_row["performances"] == ["Beau Capriccio"]

    score_detail_res = client.get(
        f"/v1/api/compendium/equipage/{score_row['id']}-beau-capriccio"
    )
    assert score_detail_res.status_code == 200
    score_detail_json = score_detail_res.json()
    assert score_detail_json["linked_entry"]["type"] == "performances"
    assert score_detail_json["linked_entry"]["name"] == "Beau Capriccio"
