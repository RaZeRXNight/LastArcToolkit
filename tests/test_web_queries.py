"""Tests for Phase 2 database query modules (auth, character, campaign, encounter, book)."""

from __future__ import annotations

from datetime import timedelta

import pytest

from lastarctoolkit.database import (
    configure_database,
    get_session,
    init_db,
    populate_database,
)
from lastarctoolkit.database.query import (
    attach_campaign_encounter,
    auth_session_to_dict,
    authenticate_user,
    book_to_dict,
    calculate_encounter_difficulty,
    campaign_to_dict,
    character_to_dict,
    consume_verification_token,
    create_auth_session,
    create_book,
    create_campaign,
    create_character,
    create_encounter,
    create_user_with_password,
    create_verification_token,
    delete_campaign,
    delete_character,
    delete_encounter,
    detach_campaign_encounter,
    encounter_to_dict,
    extract_agi_score,
    get_books,
    get_campaign_by_id,
    get_character_by_id,
    get_class_by_name,
    get_encounter_by_id,
    get_monster_by_name,
    get_race_by_name,
    get_session_by_token,
    get_user_by_email,
    get_user_by_id,
    get_user_characters,
    hash_password,
    initialize_encounter_state_from_roster,
    join_combat,
    list_campaigns,
    list_encounters,
    parse_cr_value,
    parse_init_die,
    parse_stat_int,
    parse_xp_value,
    remove_campaign_character,
    revoke_auth_session,
    revoke_user_sessions,
    roll_all_initiatives,
    set_campaign_sources,
    set_encounter_monsters,
    sort_combatants_by_initiative,
    update_campaign,
    update_character,
    update_encounter,
    update_encounter_state,
    upsert_campaign_character,
    upsert_encounter_monster,
    user_can_edit_campaign,
    user_can_edit_encounter,
    user_can_view_campaign,
    user_can_view_encounter,
    user_to_dict,
    verify_password,
)


def _setup_in_memory_db():
    test_engine = configure_database("sqlite://")
    init_db(test_engine, force=True)
    return test_engine


def test_auth_queries_user_sessions_and_verifications() -> None:
    """Auth query helpers create users, hash/verify passwords, manage sessions, and consume tokens."""

    _setup_in_memory_db()

    hashed = hash_password("super-secret-password")
    assert hashed.startswith("scrypt$")
    assert verify_password("super-secret-password", hashed) is True
    assert verify_password("wrong-password", hashed) is False
    assert verify_password("super-secret-password", "invalid$hash") is False
    assert verify_password("", hashed) is False

    with get_session() as session:
        user = create_user_with_password(
            session,
            email="  Ramza.Beoulve@Ivalice.org ",
            password="lions-war-password",
            name="Ramza Beoulve",
        )
        session.commit()

        assert user.email == "ramza.beoulve@ivalice.org"
        assert user.name == "Ramza Beoulve"
        assert user.email_verified is False

        # Duplicate email fails
        with pytest.raises(ValueError, match="already exists"):
            create_user_with_password(
                session,
                email="RAMZA.BEOULVE@ivalice.org",
                password="another-password",
            )

        # Invalid email / short password validation
        with pytest.raises(ValueError, match="valid email"):
            create_user_with_password(
                session, email="not-an-email", password="secret-password"
            )
        with pytest.raises(ValueError, match="at least 6 characters"):
            create_user_with_password(
                session, email="short@ivalice.org", password="123"
            )

        # Lookups and authentication
        assert get_user_by_id(session, user.id) == user
        assert get_user_by_id(session, str(user.id)) == user
        assert get_user_by_id(session, "not-a-uuid") is None
        assert get_user_by_email(session, "RAMZA.BEOULVE@IVALICE.ORG") == user

        assert (
            authenticate_user(
                session, "ramza.beoulve@ivalice.org", "lions-war-password"
            )
            == user
        )
        assert (
            authenticate_user(
                session, "ramza.beoulve@ivalice.org", "wrong-password"
            )
            is None
        )
        assert (
            authenticate_user(
                session, "missing@ivalice.org", "lions-war-password"
            )
            is None
        )

        # Active and expired sessions
        active_session = create_auth_session(
            session,
            user,
            ip_address="127.0.0.1",
            user_agent="pytest-agent",
        )
        expired_session = create_auth_session(
            session,
            user,
            expires_delta=timedelta(seconds=-10),
        )
        session.commit()

        fetched_active = get_session_by_token(session, active_session.token)
        assert fetched_active is not None
        assert fetched_active.id == active_session.id

        session_dict = auth_session_to_dict(fetched_active, include_user=True)
        assert session_dict["token"] == active_session.token
        assert session_dict["user"]["email"] == "ramza.beoulve@ivalice.org"
        assert user_to_dict(user)["name"] == "Ramza Beoulve"

        # Expired session is automatically pruned on lookup
        assert get_session_by_token(session, expired_session.token) is None

        # Revoke single session and all user sessions
        assert revoke_auth_session(session, active_session.token) is True
        assert revoke_auth_session(session, active_session.token) is False
        assert get_session_by_token(session, active_session.token) is None

        create_auth_session(session, user)
        create_auth_session(session, user)
        session.commit()
        assert revoke_user_sessions(session, user.id) == 2

        # Verification tokens
        v_token = create_verification_token(
            session, "ramza.beoulve@ivalice.org", "code-999"
        )
        session.commit()
        assert v_token.value == "code-999"
        assert (
            consume_verification_token(
                session, "ramza.beoulve@ivalice.org", "code-999"
            )
            is True
        )
        assert (
            consume_verification_token(
                session, "ramza.beoulve@ivalice.org", "code-999"
            )
            is False
        )


def test_character_and_campaign_queries() -> None:
    """Character and Campaign query helpers manage books, sources, characters, and permissions."""

    _setup_in_memory_db()

    book1 = populate_database(
        {
            "races": [{"name": "Hume"}],
            "classes": [{"name": "Squire"}],
        },
        source_name="Core Rulebook",
    )

    with get_session() as session:
        book2 = create_book(session, "Expansion Compendium")
        gm = create_user_with_password(
            session, email="gm@ivalice.org", password="password123", name="GM"
        )
        player = create_user_with_password(
            session,
            email="agrias@ivalice.org",
            password="password123",
            name="Agrias",
        )
        outsider = create_user_with_password(
            session,
            email="gafgarion@ivalice.org",
            password="password123",
            name="Gafgarion",
        )

        hume = get_race_by_name(session, "Hume", source_id=book1.uuid)
        squire = get_class_by_name(session, "Squire", source_id=book1.uuid)
        assert hume is not None
        assert squire is not None

        all_books = get_books(session)
        assert len(all_books) == 2
        assert book_to_dict(all_books[0])["name"] in {
            "Core Rulebook",
            "Expansion Compendium",
        }

        # Character CRUD
        char = create_character(
            session,
            player,
            {
                "name": "Agrias Oaks",
                "level": 4,
                "race_id": hume.id,
                "class_id": squire.id,
                "max_hp": 42,
                "max_mp": 15,
                "init_bonus": "+3",
                "data": {"title": "Holy Knight"},
            },
        )
        session.commit()

        assert get_character_by_id(session, char.id) == char
        assert len(get_user_characters(session, player.id)) == 1
        c_dict = character_to_dict(char)
        assert c_dict["name"] == "Agrias Oaks"
        assert c_dict["race_name"] == "Hume"
        assert c_dict["class_name"] == "Squire"
        assert c_dict["data"] == {"title": "Holy Knight"}

        update_character(
            session,
            char,
            {"name": "Lady Agrias Oaks", "level": 5, "max_hp": 50},
        )
        assert char.name == "Lady Agrias Oaks"
        assert char.level == 5
        assert char.max_hp == 50

        # Campaign creation defaults to enabling all existing books
        campaign = create_campaign(
            session,
            gm,
            {
                "name": "Lions War",
                "description": "Save Princess Ovelia.",
                "public": False,
            },
        )
        session.commit()

        assert get_campaign_by_id(session, campaign.campaign_id) == campaign
        assert len(campaign.campaign_sources) == 2
        assert all(cs.enabled for cs in campaign.campaign_sources)

        # Permissions before player joins
        assert user_can_view_campaign(campaign, gm.id) is True
        assert user_can_edit_campaign(campaign, gm.id) is True
        assert user_can_view_campaign(campaign, player.id) is False
        assert user_can_edit_campaign(campaign, player.id) is False
        assert user_can_view_campaign(campaign, None) is False

        # Add character to campaign
        cc = upsert_campaign_character(session, campaign, char, active=True)
        session.commit()
        assert cc.user_id == player.id
        assert cc.active is True
        assert user_can_view_campaign(campaign, player.id) is True
        assert user_can_view_campaign(campaign, outsider.id) is False

        # Visibility in list_campaigns
        assert [
            c.name for c in list_campaigns(session, user_id=player.id)
        ] == ["Lions War"]
        assert list_campaigns(session, user_id=outsider.id) == []

        # Toggle sources (enable only book1) and handle duplicate book entries in dict list
        set_campaign_sources(
            session,
            campaign,
            [
                {"book_id": book1.uuid, "enabled": False},
                {"book_id": book1.uuid, "enabled": True},
                {"book_id": book2.uuid, "enabled": False},
            ],
        )
        session.commit()
        enabled_map = {
            cs.book_id: cs.enabled for cs in campaign.campaign_sources
        }
        assert enabled_map[book1.uuid] is True
        assert enabled_map[book2.uuid] is False

        # Update campaign to public
        update_campaign(
            session,
            campaign,
            {"name": "War of the Lions", "public": True},
        )
        session.commit()
        assert user_can_view_campaign(campaign, outsider.id) is True
        assert user_can_view_campaign(campaign, None) is True

        camp_dict = campaign_to_dict(campaign, include_details=True)
        assert camp_dict["name"] == "War of the Lions"
        assert len(camp_dict["characters"]) == 1
        assert camp_dict["characters"][0]["character"]["name"] == "Lady Agrias Oaks"

        # Remove character and delete records
        assert remove_campaign_character(session, campaign, char.id) is True
        assert remove_campaign_character(session, campaign, char.id) is False
        assert delete_character(session, char.id) is True
        assert delete_campaign(session, campaign.campaign_id) is True


def test_encounter_queries_difficulty_and_combat_tracker_state() -> None:
    """Encounter query helpers compute difficulty, manage monster counts, and run combat tracker state."""

    _setup_in_memory_db()

    populate_database(
        {
            "monsters": [
                {
                    "name": "Goblin Scout",
                    "header": {
                        "cr": "1/2",
                        "xp": "200",
                        "hp": "12",
                        "mp": "0",
                        "init": "d10",
                        "size": "Small",
                        "type": "humanoid",
                        "level": "1",
                    },
                    "defence": {
                        "ref": "+3",
                        "fort": "+1",
                        "will": "+0",
                        "dr": "1/-",
                    },
                    "statistics": {
                        "attributes": {"str": "10", "agi": "14"},
                    },
                },
                {
                    "name": "Owlbear",
                    "header": {
                        "cr": "4",
                        "xp": "1,200",
                        "hp": "52",
                        "mp": "10",
                        "init": "d6",
                        "size": "Large",
                        "type": "magical beast",
                        "level": "5",
                    },
                    "defence": {
                        "ref": "+4",
                        "fort": "+8",
                        "will": "+3",
                    },
                    "statistics": {
                        "attributes": {"str": "18", "agi": "12"},
                    },
                },
            ]
        },
        source_name="Bestiary",
    )

    assert parse_cr_value("1/2") == 0.5
    assert parse_cr_value("1/4") == 0.25
    assert parse_cr_value("4") == 4.0
    assert parse_xp_value("1,200") == 1200
    assert parse_xp_value(None, "1") == 200
    assert parse_xp_value(None, "4") == 800
    assert parse_xp_value(None, "5") == 1000
    assert parse_xp_value(None, "25") == 5000
    assert parse_xp_value(None, "1/2") == 100
    assert parse_xp_value(None, 0.5) == 100
    assert parse_xp_value(None, "1/3") == 65
    assert parse_xp_value(None, 1 / 3) == 65
    assert parse_xp_value(None, "1/4") == 50
    assert parse_xp_value(None, 0.25) == 50
    assert parse_xp_value(None, "1/8") == 25
    assert parse_xp_value(None, 0.125) == 25
    assert parse_stat_int("+5") == 5
    assert parse_stat_int("52 (8d8+16)") == 52
    assert parse_init_die("d6") == 6
    assert parse_init_die("1d8.") == 8
    assert parse_init_die("d10") == 10
    assert parse_init_die("d12") == 12
    assert parse_init_die("d20") == 12
    assert extract_agi_score({"data": {"agi": 0, "attributes": {"agi": 14}}}) == 0
    assert extract_agi_score({"data": {"attributes": {"agi": 14}}}) == 14

    # Underlevel warning evaluates every positive-count roster entry, not deduplicated names
    mixed_same_name_diff = calculate_encounter_difficulty(
        [
            ({"name": "Bandit", "header": {"cr": "1", "level": "1"}}, 1),
            ({"name": "Bandit", "header": {"cr": "5", "level": "5"}}, 1),
        ],
        player_count=4,
        player_levels=[6, 6, 6, 6],
    )
    assert mixed_same_name_diff["underleveled_enemies"] == ["Bandit"]
    assert not any("significantly below" in w for w in mixed_same_name_diff["warnings"])

    all_underleveled_diff = calculate_encounter_difficulty(
        [
            ({"name": "Bandit", "header": {"cr": "1", "level": "1"}}, 1),
            ({"name": "Bandit", "header": {"cr": "1", "level": "2"}}, 1),
        ],
        player_count=4,
        player_levels=[6, 6, 6, 6],
    )
    assert all_underleveled_diff["underleveled_enemies"] == ["Bandit"]
    assert any("significantly below" in w for w in all_underleveled_diff["warnings"])

    with get_session() as session:
        gm = create_user_with_password(
            session, email="gm@ivalice.org", password="password123"
        )
        char = create_character(
            session,
            gm,
            {
                "name": "Delita Heiral",
                "level": 3,
                "max_hp": 36,
                "max_mp": 12,
                "init_bonus": "d8",
                "data": {"agi": 16},
            },
        )
        campaign = create_campaign(session, gm, {"name": "Chapter 1"})
        upsert_campaign_character(session, campaign, char, active=True)

        goblin = get_monster_by_name(session, "Goblin Scout")
        owlbear = get_monster_by_name(session, "Owlbear")
        assert goblin is not None
        assert owlbear is not None

        encounter = create_encounter(
            session,
            {
                "name": "Forest Ambush",
                "summary": "Goblins and an Owlbear block the road.",
                "player_count": 4,
                "player_levels": [3, 3, 3, 3],
                "monsters": [
                    {"monster_id": goblin.id, "count": 2},
                    {"monster_id": owlbear.id, "count": 1},
                ],
            },
            creator=gm,
            campaign=campaign,
        )
        session.commit()

        assert get_encounter_by_id(session, encounter.id) == encounter
        assert user_can_edit_encounter(encounter, gm.id) is True
        assert user_can_view_encounter(encounter, gm.id) is True
        assert user_can_edit_encounter(encounter, None) is False
        assert user_can_view_encounter(encounter, None) is False
        assert [
            e.name
            for e in list_encounters(session, campaign_id=campaign.campaign_id)
        ] == ["Forest Ambush"]

        enc_dict = encounter_to_dict(encounter)
        assert enc_dict["name"] == "Forest Ambush"
        assert enc_dict["difficulty"]["total_monsters"] == 3
        assert enc_dict["difficulty"]["total_cr"] == 5.0  # 2 * 0.5 + 4
        assert enc_dict["difficulty"]["encounter_score"] == 1.67  # 5.0 / 3
        assert enc_dict["difficulty"]["average_party_level"] == 3.0
        assert enc_dict["difficulty"]["effective_apl"] == 3.0
        assert enc_dict["difficulty"]["is_balanced"] is True
        assert enc_dict["difficulty"]["total_xp"] == 1600  # 2*200 + 1200
        assert enc_dict["difficulty"]["xp_per_player"] == 400
        assert enc_dict["difficulty"]["difficulty"] == "trivial"
        assert len(enc_dict["monsters"]) == 2
        assert enc_dict["state"]["status"] == "building"

        # Party size scaling: 2 players at level 3 -> effective_apl = 3 - 2 = 1.0
        small_party_diff = calculate_encounter_difficulty(
            [(em.monster, em.count) for em in encounter.encounter_monsters],
            player_count=2,
            player_levels=[3, 3],
        )
        assert small_party_diff["average_party_level"] == 3.0
        assert small_party_diff["party_size_adjustment"] == -2
        assert small_party_diff["effective_apl"] == 1.0
        assert small_party_diff["encounter_score"] == 1.67
        assert small_party_diff["difficulty"] == "moderate"

        # Larger party scaling: 6 players at level 3 -> effective_apl = 3 + 2 = 5.0
        large_party_diff = calculate_encounter_difficulty(
            [(em.monster, em.count) for em in encounter.encounter_monsters],
            player_count=6,
            player_levels=[3, 3, 3, 3, 3, 3],
        )
        assert large_party_diff["party_size_adjustment"] == 2
        assert large_party_diff["effective_apl"] == 5.0

        # Overleveled single enemy (> effective_apl + 5) triggers warning & deadly
        overleveled_diff = calculate_encounter_difficulty(
            [({"name": "Ancient Wyrm", "header": {"cr": "8", "level": "9"}}, 1)],
            player_count=4,
            player_levels=[3, 3, 3, 3],
        )
        assert overleveled_diff["overleveled_enemies"] == ["Ancient Wyrm"]
        assert overleveled_diff["is_balanced"] is False
        assert overleveled_diff["difficulty"] == "deadly"
        assert any("APL + 5" in w for w in overleveled_diff["warnings"])

        # Combined CR / 3 > APL + 3 triggers unbalanced / deadly
        swarm_diff = calculate_encounter_difficulty(
            [(owlbear, 5)],  # total_cr = 20, score = 6.67 > 3.0 + 3
            player_count=4,
            player_levels=[3, 3, 3, 3],
        )
        assert swarm_diff["encounter_score"] == 6.67
        assert swarm_diff["is_balanced"] is False
        assert swarm_diff["difficulty"] == "deadly"

        # Upsert single monster count & remove when count <= 0
        upsert_encounter_monster(session, encounter, goblin.id, count=3)
        assert (
            calculate_encounter_difficulty(
                [(em.monster, em.count) for em in encounter.encounter_monsters],
                player_count=4,
                player_levels=[3, 3, 3, 3],
            )["total_monsters"]
            == 4
        )

        # Initialize combat tracker state from roster + active campaign characters
        state = initialize_encounter_state_from_roster(
            session,
            encounter,
            include_campaign_characters=True,
            roll_initiative=False,
        )
        session.commit()

        assert state.status == "active"
        assert state.round_number == 1
        assert state.active_turn_index == 0
        # 1 character (Delita) + 3 Goblin Scouts + 1 Owlbear = 5 combatants
        assert len(state.combatants) == 5
        names = [c["name"] for c in state.combatants]
        assert "Delita Heiral" in names
        assert "Owlbear" in names
        assert "Goblin Scout #1" in names
        assert "Goblin Scout #3" in names
        # Owlbear (d6 -> 3) is lowest so it acts before Delita (d8 -> 4) and Goblins (d10 -> 5)
        assert state.combatants[0]["name"] == "Owlbear"
        assert state.combatants[0]["initiative"] == 3
        assert state.combatants[0]["init_die"] == "d6"
        assert state.combatants[1]["name"] == "Delita Heiral"
        assert state.combatants[1]["initiative"] == 4
        assert state.combatants[1]["init_die"] == "d8"
        assert all(1 <= c["initiative"] <= 12 for c in state.combatants)

        # Group initiative uses the creature with the largest initiative die (Goblin d10 -> 5)
        group_state = initialize_encounter_state_from_roster(
            session,
            encounter,
            include_campaign_characters=True,
            roll_initiative=False,
            group_initiative=True,
        )
        # Delita (d8 -> 4) acts before the monster group (largest die d10 -> 5);
        # within the monster group (all init 5), Goblin Scout (Agi 14) acts before Owlbear (Agi 12)
        assert group_state.combatants[0]["name"] == "Delita Heiral"
        assert group_state.combatants[1]["name"] == "Goblin Scout #1"
        assert group_state.combatants[-1]["name"] == "Owlbear"

        # Joining combat rolls initiative die and marks active 1/encounter abilities as used
        joined_combatants = join_combat(
            group_state.combatants,
            {
                "instance_id": "ally-1",
                "type": "character",
                "name": "Olan Durai",
                "init_die": "d4",
                "agi": 15,
                "active_encounter_abilities": ["Galaxy Stop"],
            },
            roll_initiative=False,
        )
        olan = next(c for c in joined_combatants if c["name"] == "Olan Durai")
        assert olan["initiative"] == 2
        assert olan["joined_mid_round"] is True
        assert olan["used_encounter_abilities"] == ["Galaxy Stop"]
        assert olan["active_encounter_abilities"] == []

        # Rolled initiatives stay strictly within 1..12 (never 20+)
        rolled = roll_all_initiatives(state.combatants)
        assert all(1 <= c["initiative"] <= 12 for c in rolled)
        assert len(sort_combatants_by_initiative(rolled)) == len(rolled)

        # Update combat state (advance round / turn) and verify active_turn_index clamping
        update_encounter_state(
            session,
            encounter,
            {
                "round_number": 2,
                "active_turn_index": 99,
                "status": "paused",
                "log": [{"round": 2, "text": "Paused"}],
            },
        )
        assert state.round_number == 2
        assert state.active_turn_index == len(state.combatants) - 1
        assert state.status == "paused"
        assert len(state.log) == 1

        update_encounter_state(
            session,
            encounter,
            {"active_turn_index": 1},
        )
        assert state.active_turn_index == 1

        # Update encounter roster and metadata
        update_encounter(
            session,
            encounter,
            {
                "name": "Cleared Forest Road",
                "monsters": [{"monster_id": goblin.id, "count": 1}],
            },
        )
        assert encounter.name == "Cleared Forest Road"
        assert len(encounter.encounter_monsters) == 1

        # Detach and re-attach encounter to campaign
        assert (
            detach_campaign_encounter(session, campaign, encounter.id) is True
        )
        assert list_encounters(session, campaign_id=campaign.campaign_id) == []

        # Standalone encounter (no linked campaign) populates creator's characters + standalone party slots and resets log
        standalone_state = initialize_encounter_state_from_roster(
            session,
            encounter,
            include_campaign_characters=True,
            roll_initiative=False,
        )
        assert standalone_state.log == []
        standalone_char_names = [
            c["name"]
            for c in standalone_state.combatants
            if c["type"] == "character"
        ]
        assert "Delita Heiral" in standalone_char_names
        assert "Player 2" in standalone_char_names
        assert len(standalone_char_names) == 4

        attach_campaign_encounter(session, campaign, encounter)
        assert len(
            list_encounters(session, campaign_id=campaign.campaign_id)
        ) == 1

        assert delete_encounter(session, encounter.id) is True
        assert get_encounter_by_id(session, encounter.id) is None


def test_character_logic_rules_and_sheet_calculation() -> None:
    """Character creation rules calculate attribute modifiers, point buy, 2d6 pairs, defences, skills, and prerequisites."""

    from lastarctoolkit.shared.character_logic import (
        calculate_attribute_modifier,
        calculate_character_sheet,
        calculate_hero_points,
        calculate_point_buy_cost,
        evaluate_prerequisites,
        roll_attribute_pairs,
        validate_standard_array,
    )

    # Attribute Modifier Table verification
    assert calculate_attribute_modifier(1) == -5
    assert calculate_attribute_modifier(2) == -4
    assert calculate_attribute_modifier(3) == -4
    assert calculate_attribute_modifier(6) == -2
    assert calculate_attribute_modifier(7) == -2
    assert calculate_attribute_modifier(8) == -1
    assert calculate_attribute_modifier(9) == -1
    assert calculate_attribute_modifier(10) == 0
    assert calculate_attribute_modifier(11) == 0
    assert calculate_attribute_modifier(12) == 1
    assert calculate_attribute_modifier(13) == 1
    assert calculate_attribute_modifier(16) == 3
    assert calculate_attribute_modifier(18) == 4
    assert calculate_attribute_modifier(20) == 5
    assert calculate_attribute_modifier(22) == 6

    # Rolling 2d6 pair rule (example from PDF: base numbers 2, 6, 10 -> 8, 17, 12, 13, 16, 9)
    rolled = roll_attribute_pairs(base_rolls=[2, 6, 10])
    assert rolled["base_rolls"] == [2, 6, 10]
    assert rolled["scores"] == [8, 17, 12, 13, 16, 9]

    # Point buy cost validation (35 points starting at 7)
    pb = calculate_point_buy_cost(
        {"str": 16, "vit": 14, "agi": 14, "int": 10, "mnd": 11, "chr": 7}
    )
    # 12 + 8 + 8 + 3 + 4 + 0 = 35
    assert pb["spent"] == 35
    assert pb["remaining"] == 0
    assert pb["is_valid"] is True

    over_pb = calculate_point_buy_cost(
        {"str": 18, "vit": 18, "agi": 10, "int": 10, "mnd": 10, "chr": 10}
    )
    assert over_pb["spent"] == 18 + 18 + 3 * 4
    assert over_pb["is_valid"] is False

    # Standard array validation (16, 14, 12, 10, 10, 8)
    assert (
        validate_standard_array(
            {"str": 16, "vit": 14, "agi": 12, "int": 10, "mnd": 10, "chr": 8}
        )
        is True
    )
    assert (
        validate_standard_array(
            {"str": 16, "vit": 14, "agi": 12, "int": 12, "mnd": 10, "chr": 8}
        )
        is False
    )

    # Hero points progression (1 at Lv 1, +1 at Lv 6, 11, 16; max 4 + Heroic)
    assert calculate_hero_points(1) == 1
    assert calculate_hero_points(5) == 1
    assert calculate_hero_points(6) == 2
    assert calculate_hero_points(10) == 2
    assert calculate_hero_points(11) == 3
    assert calculate_hero_points(16) == 4
    assert calculate_hero_points(20) == 4
    assert calculate_hero_points(16, has_heroic=True) == 5

    # Full Character Sheet calculation (Human Bard Level 4)
    human_race = {
        "name": "Human",
        "metadata": {
            "attribute_adjustments": "Add +2 to any one attribute.",
            "attribute_caps": "Str 20, Agi 20, Vit 20, Int 20, Mnd 20, Chr 20",
            "speed": "Human base speed is 6 squares.",
        },
        "traits": [
            {"name": "Medium Size", "description": "No size bonuses."},
            {
                "name": "Skilled",
                "description": "Select one additional trained skill at 1st level.",
            },
            {
                "name": "Versatile",
                "description": "Gaining one bonus technick at 1st level.",
            },
            {"name": "Known Languages", "description": "Common."},
        ],
    }
    bard_class = {
        "name": "Bard",
        "hit_points": "Bards begin play at 1st level with a number of HP equal to 24+Vit modifier. At every level thereafter, bards gain HP equal to 5+Vit.",
        "mana_points": "Bards begin play at 1st level with a number of mana points equal to 6+Mnd modifier. At every level thereafter, bards gain mana points equal to 2+Mnd.",
        "defence_bonuses": "At 1st level, bards gain a +2 bonus to their Ref Defence and a +1 bonus to their Will Defence.",
        "initiative": "Bards have an initiative of 1d6.",
        "starting_gold": "A 1st level bard begins play with 750 gold pieces.",
        "class_skills": {
            "trained": "6+Int modifier",
            "skills": [
                "Acrobatics",
                "Lore (taken individually)",
                "Perform (taken individually)",
                "Persuasion",
            ],
        },
        "starting_technicks": ["Armour Proficiency (light)", "Bardic Study*"],
    }

    sheet = calculate_character_sheet(
        {
            "level": 4,
            "attribute_method": "standard_array",
            "base_attributes": {
                "chr": 16,
                "agi": 14,
                "int": 12,
                "vit": 10,
                "mnd": 10,
                "str": 8,
            },
            "racial_attribute_choice": "chr",
            "level_attribute_increases": {"4": ["chr", "int"]},
            "trained_skills": [
                "Acrobatics",
                "Perform (Instrument)",
                "Persuasion",
                "Lore (Arcane)",
                "Lore (Social)",
            ],
            "focused_skills": ["Perform (Instrument)"],
            "character_technicks": ["Improved Initiative", "Skill Focus", "Threshold Up"],
            "class_bonus_technicks": ["Dodge", "Skill Training"],
            "talents": ["Educated", "Tenuto"],
            "equipment": [
                {
                    "name": "Brigandine",
                    "category": "Light Armour",
                    "cost": "300",
                    "availability": "Common",
                    "reflex_bonus": "3",
                    "max_agility_bonus": "+3",
                    "armour_check_penalty": "-5",
                    "damage_reduction": "6",
                    "bulk": "Takes up 1 bulk",
                    "equipped": True,
                    "quantity": 1,
                }
            ],
        },
        race_dict=human_race,
        class_dict=bard_class,
    )

    # Chr: 16 base + 2 racial + 1 (Lv 4) = 19 (mod +4)
    # Int: 12 base + 1 (Lv 4) = 13 (mod +1)
    assert sheet["attributes"]["chr"] == 19
    assert sheet["attribute_modifiers"]["chr"] == 4
    assert sheet["attributes"]["int"] == 13
    assert sheet["attribute_modifiers"]["int"] == 1
    assert sheet["attributes"]["agi"] == 14
    assert sheet["attribute_modifiers"]["agi"] == 2

    # HP: Lv1 (24+0) + 3 * (5+0) = 39; MP: Lv1 (6+0) + 3 * (2+0) = 12
    assert sheet["stats"]["max_hp"] == 39
    assert sheet["stats"]["max_mp"] == 12
    # Defences:
    # Ref = 10 + 4(lv) + 2(agi) + 2(bard) + 3(brigandine) = 21
    # Fort = 10 + 4(lv) + 0(vit) = 14
    # Will = 10 + 4(lv) + 0(mnd) + 1(bard) = 15
    assert sheet["stats"]["defences"]["ref"] == 21
    assert sheet["stats"]["defences"]["fort"] == 14
    assert sheet["stats"]["defences"]["will"] == 15
    # Break Threshold = Fort (14) + 5 (Threshold Up) = 19
    assert sheet["stats"]["break_threshold"] == 19
    # Improved Initiative reduces Bard d6 -> d4
    assert sheet["stats"]["init_die"] == "d4"
    # Trained skill slots: 6 (Bard) + 1 (Int) + 1 (Human Skilled) + 1 (Skill Training) = 9
    assert sheet["skills"]["slots_total"] == 9
    # Perform (Instrument) modifier: floor(4/2)=2 + 4(Chr) + 5(trained) + 5(Skill Focus) - 0(proficient in Light Armour!) = 16
    perf_skill = next(
        s for s in sheet["skills"]["list"] if s["name"] == "Perform (Instrument)"
    )
    assert perf_skill["modifier"] == 16
    # Untrained Lore (Mystic) gets +5 from Bard Educated talent: 2(half lv) + 1(Int) + 5(Educated) = 8
    lore_mystic = next(
        s for s in sheet["skills"]["list"] if s["name"] == "Lore (Mystic)"
    )
    assert lore_mystic["can_use"] is True
    assert lore_mystic["modifier"] == 8

    # Prerequisite evaluator check
    prereq_res = evaluate_prerequisites(
        ["Int 13", "Educated", "Trained in any one Performance skill"],
        level=sheet["level"],
        final_attributes=sheet["attributes"],
        trained_skills=sheet["skills"]["trained_skills"],
        active_technicks=sheet["technicks"]["all"],
        selected_talents=sheet["talents"]["selected"],
    )
    assert prereq_res["met"] is True

