"""Integration tests verifying compatibility between legacy `main` (v1.0.0) prod data and new features."""

from __future__ import annotations

import hashlib
import secrets
from typing import Any

from fastapi.testclient import TestClient

from lastarctoolkit.database import configure_database, get_session, populate_database
from lastarctoolkit.database.models.book_models import BaseClass, Race
from lastarctoolkit.database.models.web_models import (
    AuthAccount,
    Character,
    User,
)
from lastarctoolkit.database.query.auth import create_auth_session, verify_password
from lastarctoolkit.database.query.campaign import (
    attach_campaign_encounter,
    create_campaign,
    upsert_campaign_character,
)
from lastarctoolkit.database.query.encounter import (
    create_encounter,
    set_encounter_monsters,
)
from lastarctoolkit.web.backend import app


def _seed_prod_like_db() -> dict[str, Any]:
    """Seed an in-memory DB mimicking a v1.0.0 (`main`) production database."""

    configure_database("sqlite://")
    book = populate_database(
        {
            "monsters": [
                {
                    "name": "Goblin Archer",
                    "header": {
                        "cr": "1/2",
                        "size": "Small",
                        "type": "humanoid",
                        "alignment": "chaotic evil",
                        "level": "1",
                        "hp": "12",
                        "mp": "0",
                        "init": "d6",
                        "description": "A nimble goblin skirmisher.",
                    },
                    "offence": {
                        "ranged": ["Shortbow +4 (1d6 Piercing)"],
                    },
                },
                {
                    "name": "Iron Golem",
                    "header": {
                        "cr": "5",
                        "size": "Large",
                        "type": "construct",
                        "alignment": "neutral",
                        "level": "6",
                        "hp": "60",
                        "mp": "0",
                        "init": "d10",
                        "description": "A towering metal guardian.",
                    },
                },
            ],
            "races": [
                {
                    "name": "Hume",
                    "metadata": {
                        "size": "Medium",
                        "speed": "6 squares",
                        "attribute_adjustments": "+2 Any",
                        "languages": "Common",
                    },
                    "traits": [{"name": "Versatile", "description": "Extra character technick."}],
                },
                {
                    "name": "Moogle",
                    "metadata": {
                        "size": "Small",
                        "speed": "5 squares",
                        "attribute_adjustments": "+2 Agi, -2 Str",
                        "languages": "Common, Moogle",
                    },
                    "traits": [],
                },
            ],
            "classes": [
                {
                    "name": "Warrior",
                    "description": "Frontline martial fighter.",
                    "hit_points": "30+Vit modifier.",
                    "mana_points": "2+Mnd modifier.",
                    "initiative": "1d8.",
                    "starting_gold": "1,000 gil",
                    "starting_technicks": ["Armour Proficiency", "Shield Proficiency"],
                    "bonus_technicks": ["Weapon Focus"],
                },
                {
                    "name": "Mage",
                    "description": "Arcane spellcaster.",
                    "hit_points": "20+Vit modifier.",
                    "mana_points": "10+Mnd modifier.",
                    "initiative": "1d8.",
                    "starting_gold": "600 gil",
                    "starting_technicks": ["Arcane Study"],
                    "bonus_technicks": ["High Arcana"],
                },
            ],
            "equipage": [
                {
                    "name": "War-Door",
                    "category": "Shields",
                    "cost": "7,300",
                    "attack_bonus": "+2",
                    "size": "Large",
                    "availability": "Uncommon",
                    "description": "A massive tower shield.",
                },
                {
                    "name": "Greatsword",
                    "category": "Swords",
                    "cost": "1,200",
                    "damage": "2d6",
                    "damage_type": "Slashing",
                    "size": "Large",
                    "availability": "Common",
                    "description": "A heavy two-handed blade.",
                },
                {
                    "name": "Arbalest",
                    "category": "Crossbows",
                    "cost": "1,800",
                    "damage": "2d8",
                    "damage_type": "Piercing",
                    "size": "Large",
                    "availability": "Uncommon",
                    "description": "A heavy siege crossbow.",
                },
                {
                    "name": "Longbow",
                    "category": "Bows",
                    "cost": "600",
                    "damage": "1d8",
                    "damage_type": "Piercing",
                    "size": "Large",
                    "availability": "Common",
                    "description": "A tall war bow.",
                },
            ],
            "technicks": [
                {
                    "name": "Shield Proficiency",
                    "description": "Use shields without non-proficiency penalties.",
                },
                {
                    "name": "Weapon Finesse",
                    "description": "Use Agility for Light Weapon damage.",
                },
            ],
            "magick": [
                {
                    "name": "Fire",
                    "school": "Elemental",
                    "mp_cost": "2",
                    "time": "Standard",
                    "target": "1 creature",
                    "range": "Short",
                    "description": "Deal 2d6 fire damage.",
                },
                {
                    # Reference-only placeholder stub that existed in older main DB dumps
                    "name": "Stub Spell",
                    "description": "",
                },
            ],
        },
        source_name="Last Arc Core (Main Prod)",
    )

    with get_session() as session:
        # 1. User with legacy `scrypt$<salt>$<hex>` 3-part password hash format
        legacy_salt = secrets.token_hex(16)
        legacy_derived = hashlib.scrypt(
            b"prod-password-123",
            salt=legacy_salt.encode("utf-8"),
            n=16384,
            r=8,
            p=1,
            dklen=64,
        )
        legacy_hash = f"scrypt${legacy_salt}${legacy_derived.hex()}"

        prod_user = User(name="Prod Veteran", email="veteran@example.com")
        session.add(prod_user)
        session.flush()
        session.add(
            AuthAccount(
                user_id=prod_user.id,
                account_id=str(prod_user.id),
                provider_id="credential",
                password=legacy_hash,
            )
        )
        auth_session = create_auth_session(session, prod_user.id)

        race = session.query(Race).filter(Race.name == "Hume").one()
        warrior = session.query(BaseClass).filter(BaseClass.name == "Warrior").one()

        # 2. Legacy `main` builder character: single-class (no `classes[]`), no `enabled_source_ids`,
        # no `xp_current`, equipment saved before `attack_bonus` / `bulk_value` were always persisted
        legacy_builder_char = Character(
            user_id=prod_user.id,
            name="Alden (Main Prod)",
            level=4,
            race_id=race.id,
            class_id=warrior.id,
            max_hp=42,
            max_mp=4,
            init_bonus="d8",
            data={
                "attribute_method": "manual",
                "base_attributes": {
                    "str": 16,
                    "vit": 12,
                    "agi": 10,
                    "int": 10,
                    "mnd": 10,
                    "chr": 8,
                },
                "trained_skills": ["1-Handed", "Athletics"],
                "character_technicks": ["Shield Proficiency"],
                "equipment": [
                    {
                        "name": "Greatsword",
                        "category": "Swords",
                        "size": "Large",
                        "damage": "2d6",
                        "damage_type": "Slashing",
                        "quantity": 1,
                        "equipped": True,
                    },
                    {
                        "name": "War-Door",
                        "category": "Shields",
                        "size": "Large",
                        "attack_bonus": "+2",
                        "quantity": 1,
                        "equipped": True,
                    },
                ],
                "play_state": {
                    "hp_current": 31,
                    "mp_current": 2,
                    "break_gauge": -2,
                },
            },
        )

        # 3. Legacy `main` Quick-Create character (no builder keys in `data`)
        legacy_quick_char = Character(
            user_id=prod_user.id,
            name="Quick Ally (Main Prod)",
            level=3,
            race_id=None,
            class_id=None,
            max_hp=45,
            max_mp=18,
            init_bonus="d6",
            data={
                "play_state": {
                    "hp_current": 38,
                    "mp_current": 12,
                }
            },
        )
        session.add_all([legacy_builder_char, legacy_quick_char])
        session.flush()

        # 4. Legacy `main` campaign + linked characters + encounter
        camp = create_campaign(
            session,
            prod_user.id,
            name="Main Prod Campaign",
            description="Created on v1.0.0",
            public=False,
        )
        upsert_campaign_character(session, camp.campaign_id, legacy_builder_char.id, active=True)
        upsert_campaign_character(session, camp.campaign_id, legacy_quick_char.id, active=True)

        enc = create_encounter(
            session,
            {
                "name": "Ambush on Main",
                "summary": "Legacy encounter",
                "player_count": 2,
                "player_levels": [4, 3],
            },
            creator=prod_user.id,
            campaign=camp.campaign_id,
        )
        from lastarctoolkit.database.models.book_models import Monster

        goblin = session.query(Monster).filter(Monster.name == "Goblin Archer").one()
        set_encounter_monsters(session, enc.id, [{"monster_id": goblin.id, "count": 2}])
        attach_campaign_encounter(session, camp.campaign_id, enc.id)

        session.commit()
        return {
            "book_id": str(book.uuid),
            "user_id": str(prod_user.id),
            "session_token": auth_session.token,
            "legacy_hash": legacy_hash,
            "builder_char_id": str(legacy_builder_char.id),
            "quick_char_id": str(legacy_quick_char.id),
            "campaign_id": str(camp.campaign_id),
            "encounter_id": str(enc.id),
        }


def test_main_prod_auth_cookie_and_legacy_scrypt_hash_remain_valid() -> None:
    seeded = _seed_prod_like_db()
    assert verify_password("prod-password-123", seeded["legacy_hash"]) is True

    client = TestClient(app)

    # Existing prod session cookie is accepted by get-session without re-login
    client.cookies.set("better-auth.session_token", seeded["session_token"])
    sess_res = client.get("/v1/api/auth/get-session")
    assert sess_res.status_code == 200
    assert sess_res.json()["user"]["id"] == seeded["user_id"]

    # Signing in again with the legacy 3-part scrypt hash succeeds
    fresh_client = TestClient(app)
    login_res = fresh_client.post(
        "/v1/api/auth/sign-in/email",
        json={"email": "veteran@example.com", "password": "prod-password-123"},
    )
    assert login_res.status_code == 200
    assert login_res.json()["user"]["email"] == "veteran@example.com"


def test_main_prod_characters_roundtrip_with_new_shield_and_oversized_rules() -> None:
    seeded = _seed_prod_like_db()
    client = TestClient(app)
    client.cookies.set("better-auth.session_token", seeded["session_token"])

    # 1. List characters returns both legacy main records with computed sheets
    list_res = client.get("/v1/api/characters")
    assert list_res.status_code == 200
    by_id = {c["id"]: c for c in list_res.json()["results"]}
    assert seeded["builder_char_id"] in by_id
    assert seeded["quick_char_id"] in by_id

    # 2. Legacy builder character (STR 16 + Large Greatsword + Large War-Door)
    builder_res = client.get(f"/v1/api/characters/{seeded['builder_char_id']}")
    assert builder_res.status_code == 200
    builder_char = builder_res.json()
    computed = builder_char["computed"]
    assert computed["play_state"]["hp_current"] == 31
    assert computed["play_state"]["break_gauge"] == -2
    # Heavy Shield auto-bulk (2.0) and STR 15+ 1-handed War-Door block summary
    assert computed["equipment"]["shield_proficient"] is True
    shield_block = computed["equipment"]["equipped_shield_block"]
    assert shield_block is not None
    assert shield_block["size_class"] == "heavy"
    assert shield_block["can_use_one_handed_with_str"] is True
    assert shield_block["hands_required"] == 1
    assert shield_block["allowed_skills"] == ["1-Handed", "2-Handed"]
    # New init_bonus derivation uses computed init_die for builder payloads
    assert builder_char["init_bonus"] == "d8"

    # 3. Legacy Quick-Create character retains custom max_hp/max_mp/init_bonus after PATCH
    quick_res = client.get(f"/v1/api/characters/{seeded['quick_char_id']}")
    assert quick_res.status_code == 200
    quick_char = quick_res.json()
    assert quick_char["max_hp"] == 45
    assert quick_char["max_mp"] == 18
    assert quick_char["init_bonus"] == "d6"
    assert quick_char["computed"]["stats"]["max_hp"] == 45
    assert quick_char["computed"]["play_state"]["hp_current"] == 38

    # Simulating a local-first vault sync PATCH from the updated Character Sheet on a quick-create hero
    patch_res = client.patch(
        f"/v1/api/characters/{seeded['quick_char_id']}",
        json={
            "name": quick_char["name"],
            "level": quick_char["level"],
            "max_hp": quick_char["max_hp"],
            "max_mp": quick_char["max_mp"],
            "init_bonus": quick_char["init_bonus"],
            "data": {
                **quick_char["data"],
                "play_state": {"hp_current": 25, "mp_current": 10},
            },
        },
    )
    assert patch_res.status_code == 200
    patched_quick = patch_res.json()
    assert patched_quick["max_hp"] == 45
    assert patched_quick["max_mp"] == 18
    assert patched_quick["init_bonus"] == "d6"
    assert patched_quick["computed"]["stats"]["max_hp"] == 45
    assert patched_quick["computed"]["play_state"]["hp_current"] == 25


def test_main_prod_campaigns_encounters_and_cached_options_endpoints() -> None:
    seeded = _seed_prod_like_db()
    client = TestClient(app)
    client.cookies.set("better-auth.session_token", seeded["session_token"])

    # 1. Books endpoint returns weak ETag and responds 304 on matching If-None-Match
    books_res = client.get("/v1/api/books")
    assert books_res.status_code == 200
    etag = books_res.headers.get("etag")
    assert etag is not None
    not_mod = client.get("/v1/api/books", headers={"If-None-Match": etag})
    assert not_mod.status_code == 304

    # 2. Character options endpoint supports both legacy single source_id and new sources=none / stub filtering
    opts_res = client.get(
        "/v1/api/characters/options",
        params={"source_id": seeded["book_id"], "sections": "all"},
    )
    assert opts_res.status_code == 200
    opts = opts_res.json()
    magick_names = [m["name"] for m in opts["magick"]]
    assert "Fire" in magick_names
    assert "Stub Spell" not in magick_names  # placeholder stub filtered out

    empty_opts = client.get("/v1/api/characters/options", params={"sources": "none"})
    assert empty_opts.status_code == 200
    assert empty_opts.json()["races"] == []

    # 3. Campaign-scoped options mark private no-cache
    camp_opts = client.get(
        "/v1/api/characters/options",
        params={"campaign_id": seeded["campaign_id"], "sections": "core"},
    )
    assert camp_opts.status_code == 200
    assert "no-store" in camp_opts.headers.get("cache-control", "") or "private" in camp_opts.headers.get("cache-control", "")

    # 4. Existing main encounter starts live combat using both legacy campaign characters
    start_res = client.post(
        f"/v1/api/encounters/{seeded['encounter_id']}/state/start",
        json={"include_campaign_characters": True, "roll_initiative": False},
    )
    assert start_res.status_code == 200
    state = start_res.json()
    char_names = {c["name"] for c in state["combatants"] if c["type"] == "character"}
    assert {"Alden (Main Prod)", "Quick Ally (Main Prod)"}.issubset(char_names)

    # Advancing revision succeeds, while submitting a stale lower revision returns HTTP 409
    next_rev = int(state.get("revision") or 1) + 1
    ok_res = client.put(
        f"/v1/api/encounters/{seeded['encounter_id']}/state",
        json={**state, "revision": next_rev},
    )
    assert ok_res.status_code == 200
    stale_res = client.put(
        f"/v1/api/encounters/{seeded['encounter_id']}/state",
        json={**state, "revision": 1},
    )
    assert stale_res.status_code == 409
