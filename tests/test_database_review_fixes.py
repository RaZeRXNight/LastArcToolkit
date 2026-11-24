"""Regression tests for database & shared query code-review fixes."""

from __future__ import annotations

import hashlib
from datetime import timedelta

import pytest
from sqlalchemy import event, inspect, select, text, update
from sqlalchemy.exc import IntegrityError

from lastarctoolkit.database import (
    _initialized_engines,
    _normalize_url,
    configure_database,
    get_session,
    init_db,
    populate_database,
)
from lastarctoolkit.database.models.base import Base, NAMING_CONVENTION
from lastarctoolkit.database.models.book_models import Book, Monster, Race
from lastarctoolkit.database.models.web_models import (
    AuthSession,
    Character,
    EncounterState,
)
from lastarctoolkit.database.query import (
    EncounterStateConflictError,
    authenticate_user,
    campaign_to_dict,
    character_to_dict,
    consume_verification_token,
    create_auth_session,
    create_campaign,
    create_character,
    create_encounter,
    create_equipage_item,
    create_monster,
    create_user_with_password,
    create_verification_token,
    equipage_to_dict,
    get_book_by_id,
    get_campaign_characters,
    get_character_builder_options,
    get_monsters,
    get_session_by_token,
    hash_password,
    monster_to_dict,
    prune_expired_sessions,
    update_encounter_state,
    upsert_campaign_character,
    verify_password,
)
from lastarctoolkit.shared.database_query import (
    query_elements,
    resolve_pagination,
    resolve_uuid,
)


def _setup_db():
    test_engine = configure_database("sqlite://")
    init_db(test_engine, force=True)
    return test_engine


# ---------------------------------------------------------------------------
# High Severity Regression Tests
# ---------------------------------------------------------------------------


def test_character_and_campaign_to_dict_do_not_leak_private_campaigns() -> None:
    """Private campaigns are hidden when viewer_user_id is None, invalid, or an outsider."""

    _setup_db()
    with get_session() as session:
        owner = create_user_with_password(
            session, email="owner@example.com", password="secret-password"
        )
        outsider = create_user_with_password(
            session, email="outsider@example.com", password="secret-password"
        )
        char = create_character(session, owner, {"name": "Delita", "level": 3})

        public_camp = create_campaign(
            session, owner, {"name": "Public Campaign", "public": True}
        )
        private_camp = create_campaign(
            session, owner, {"name": "Secret GM Plot", "public": False}
        )
        upsert_campaign_character(session, public_camp, char, active=True)
        upsert_campaign_character(session, private_camp, char, active=True)
        session.commit()

        # Anonymous / None viewer only sees public campaigns
        anon_char = character_to_dict(char)
        assert [c["name"] for c in anon_char["campaigns"]] == ["Public Campaign"]

        # Invalid viewer UUID fails closed
        invalid_char = character_to_dict(char, viewer_user_id="not-a-uuid")
        assert [c["name"] for c in invalid_char["campaigns"]] == ["Public Campaign"]

        # Outsider viewing public campaign does not see character's private campaign
        outsider_camp = campaign_to_dict(
            public_camp, include_details=True, viewer_user_id=outsider.id
        )
        nested_campaigns = outsider_camp["characters"][0]["character"]["campaigns"]
        assert [c["name"] for c in nested_campaigns] == ["Public Campaign"]

        # Owner sees both campaigns
        owner_char = character_to_dict(char, viewer_user_id=owner.id)
        assert {c["name"] for c in owner_char["campaigns"]} == {
            "Public Campaign",
            "Secret GM Plot",
        }


def test_sqlite_foreign_keys_enabled_and_book_delete_cascades() -> None:
    """SQLite enforces PRAGMA foreign_keys=ON and deleting a Book cascades cleanly."""

    _setup_db()
    with get_session() as session:
        fk_status = session.execute(text("PRAGMA foreign_keys")).scalar()
        assert fk_status == 1

    book = populate_database(
        {
            "races": [{"name": "Hume", "metadata": {}, "traits": []}],
            "monsters": [{"name": "Goblin", "header": {"cr": "1"}}],
        },
        source_name="Cascade Test Book",
    )

    with get_session() as session:
        stored_book = session.get(Book, book.uuid)
        assert stored_book is not None
        session.delete(stored_book)
        session.commit()

        assert session.scalars(select(Race)).all() == []
        assert session.scalars(select(Monster)).all() == []

        # Inserting a row with a non-existent FK must fail under SQLite FK enforcement
        bad_race = Race(source_id=book.uuid, name="Orphan")
        session.add(bad_race)
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()


def test_configure_database_uses_weakset_and_initializes_fresh_engines() -> None:
    """Repeated configure_database calls dispose old engines and initialize fresh ones."""

    first_engine = configure_database("sqlite://")
    init_db(first_engine)
    assert first_engine in _initialized_engines

    second_engine = configure_database("sqlite://")
    assert first_engine not in _initialized_engines
    init_db(second_engine)
    assert second_engine in _initialized_engines


def test_encounter_state_revision_atomic_bounds_and_conflict() -> None:
    """EncounterState revision updates validate bounds and enforce atomic monotonic checks."""

    _setup_db()
    with get_session() as session:
        user = create_user_with_password(
            session, email="gm@example.com", password="secret-password"
        )
        encounter = create_encounter(session, {"name": "Ambush"}, creator=user)
        session.commit()

        state = update_encounter_state(
            session, encounter, {"status": "active"}, revision=2
        )
        assert state.revision == 2

        with pytest.raises(EncounterStateConflictError):
            update_encounter_state(
                session, encounter, {"status": "active"}, revision=2
            )

        with pytest.raises(ValueError, match="between 0 and"):
            update_encounter_state(
                session, encounter, {"status": "active"}, revision=3_000_000_000
            )

        with pytest.raises(ValueError, match="integer"):
            update_encounter_state(
                session, encounter, {"status": "active"}, revision=True  # type: ignore[arg-type]
            )

        # Auto-increment works cleanly
        next_state = update_encounter_state(
            session, encounter, {"round_number": 2}
        )
        assert next_state.revision == 3

        # Intervening DB write invalidates stale loaded state even when requested_revision > db_revision
        # Loaded encounter.state has revision == 3; simulate concurrent writer advancing DB to 4
        session.execute(
            update(EncounterState)
            .where(EncounterState.encounter_id == encounter.id)
            .values(revision=4),
            execution_options={"synchronize_session": False},
        )
        session.flush()
        assert encounter.state is not None
        assert encounter.state.revision == 3
        # encounter.state still holds stale revision=3 in memory; requesting revision=5 must conflict
        with pytest.raises(EncounterStateConflictError):
            update_encounter_state(
                session, encounter, {"round_number": 9}, revision=5
            )


def test_sqlite_savepoint_rollback_undoes_create_user_with_password() -> None:
    """Releasing the savepoint in create_user_with_password does not commit independently on SQLite."""

    _setup_db()
    with get_session() as session:
        create_user_with_password(
            session, email="rollback@example.com", password="secret-password"
        )
        session.rollback()

    with get_session() as session:
        assert authenticate_user(session, "rollback@example.com", "secret-password") is None


def test_auth_scrypt_self_describing_and_legacy_compat_and_atomic_tokens() -> None:
    """Scrypt embeds params, verifies legacy hashes, and verification/session helpers are safe."""

    new_hash = hash_password("my-password")
    parts = new_hash.split("$")
    assert len(parts) == 6
    assert parts[0] == "scrypt"
    assert verify_password("my-password", new_hash) is True
    assert verify_password("wrong", new_hash) is False

    # Legacy 3-part scrypt$<salt>$<hex> hash remains verifiable
    legacy_salt = "0123456789abcdef0123456789abcdef"
    legacy_derived = hashlib.scrypt(
        b"legacy-pass",
        salt=legacy_salt.encode("utf-8"),
        n=16384,
        r=8,
        p=1,
        dklen=64,
    )
    legacy_hash = f"scrypt${legacy_salt}${legacy_derived.hex()}"
    assert verify_password("legacy-pass", legacy_hash) is True
    assert verify_password("wrong-pass", legacy_hash) is False

    _setup_db()
    with get_session() as session:
        user = create_user_with_password(
            session, email="auth@example.com", password="secret-password"
        )
        expired = create_auth_session(
            session, user, expires_delta=timedelta(seconds=-30)
        )
        active = create_auth_session(session, user)
        session.commit()

        # Non-existent user still returns None cleanly
        assert authenticate_user(session, "nobody@example.com", "secret") is None

        # Read-only lookup does not delete expired row
        assert (
            get_session_by_token(session, expired.token, prune_expired=False)
            is None
        )
        assert session.get(AuthSession, expired.id) is not None

        # Dedicated prune helper deletes only expired sessions
        removed = prune_expired_sessions(session)
        assert removed == 1
        assert session.get(AuthSession, expired.id) is None
        assert session.get(AuthSession, active.id) is not None

        # Verification token is single-use and expired tokens are rejected
        tok = create_verification_token(session, "auth@example.com", "abc123")
        exp_tok = create_verification_token(
            session,
            "auth@example.com",
            "expired123",
            expires_delta=timedelta(seconds=-5),
        )
        session.commit()
        assert consume_verification_token(session, "auth@example.com", tok.value) is True
        assert consume_verification_token(session, "auth@example.com", tok.value) is False
        assert (
            consume_verification_token(session, "auth@example.com", exp_tok.value)
            is False
        )


# ---------------------------------------------------------------------------
# Medium Severity Regression Tests
# ---------------------------------------------------------------------------


def test_apply_query_options_escapes_like_wildcards_and_rejects_bool_pagination() -> None:
    """LIKE wildcards (% and _) are treated literally, whitespace filters ignored, bool limits rejected."""

    _setup_db()
    populate_database(
        {
            "monsters": [
                {"name": "50% Slime", "header": {"cr": "1"}},
                {"name": "500 Slime", "header": {"cr": "2"}},
                {"name": "A_B Golem", "header": {"cr": "3"}},
                {"name": "AXB Golem", "header": {"cr": "4"}},
            ]
        },
        source_name="Wildcard Book",
    )

    with get_session() as session:
        pct_results = query_elements(
            "monsters", filters={"name": "50%"}, session=session
        )
        assert [m["name"] for m in pct_results] == ["50% Slime"]

        underscore_results = query_elements(
            "monsters", filters={"name": "A_B"}, session=session
        )
        assert [m["name"] for m in underscore_results] == ["A_B Golem"]

        # Whitespace-only query/filter is ignored and returns all rows
        ws_results = query_elements(
            "monsters", filters={"query": "   ", "name": "  "}, session=session
        )
        assert len(ws_results) == 4

    with pytest.raises(ValueError, match="integer"):
        resolve_pagination(limit=True)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="integer"):
        resolve_pagination(offset=False)  # type: ignore[arg-type]


def test_monster_duplicate_behaviors_and_clear_on_update_and_equipage_props() -> None:
    """Duplicate behaviors deduplicate, empty lists clear links on update, and equipage canonical keys win."""

    _setup_db()
    with get_session() as session:
        monster = create_monster(
            session,
            "Book A",
            {
                "name": "Chocobo",
                "header": {"behavior": "Aggressive, aggressive, Skittish"},
                "offence": {"spells": ["Fire"], "performances": ["Ballad"]},
            },
        )
        assert len(monster.behaviors) == 2
        assert [m.name for m in monster.magicks] == ["Fire"]
        assert [p.name for p in monster.performances] == ["Ballad"]

        # Updating with explicit empty lists clears stale magicks/performances
        updated = create_monster(
            session,
            "Book A",
            {
                "name": "Chocobo",
                "header": {"behavior": "Docile"},
                "offence": {"spells": [], "performances": []},
            },
        )
        assert [b.name for b in updated.behaviors] == ["Docile"]
        assert updated.magicks == []
        assert updated.performances == []

        # Equipage magick_links clear on empty list and properties cannot clobber canonical fields
        item = create_equipage_item(
            session,
            "Book A",
            {
                "name": "Flame Rod",
                "category": "Weapons",
                "cost": "100g",
                "magicks": ["Fire"],
                "properties": {"name": "Hacked", "category": "Evil", "bonus": "+1"},
            },
        )
        serialized = equipage_to_dict(item)
        assert serialized["name"] == "Flame Rod"
        assert serialized["category"] == "Weapons"
        assert serialized["cost"] == "100g"
        assert serialized["bonus"] == "+1"
        assert serialized["magicks"] == ["Fire"]

        cleared_item = create_equipage_item(
            session,
            "Book A",
            {
                "name": "Flame Rod",
                "category": "Weapons",
                "cost": "100g",
                "magicks": [],
            },
        )
        assert cleared_item.magick_links == []


def test_populate_database_does_not_commit_external_session() -> None:
    """When an external session is passed, populate_database flushes without committing."""

    _setup_db()
    with get_session() as session:
        populate_database(
            {"races": [{"name": "Moogle", "metadata": {}, "traits": []}]},
            source_name="Uncommitted Book",
            session=session,
        )
        session.rollback()

    with get_session() as session:
        assert session.scalars(select(Race)).all() == []


def test_eager_loading_eliminates_n_plus_one_queries() -> None:
    """Serializing monsters and builder options uses bounded eager-loaded queries."""

    test_engine = _setup_db()
    populate_database(
        {
            "skills": [
                {"name": f"Skill {i}", "attribute": "Agi", "actions": [{"name": "Act", "description": "Desc"}]}
                for i in range(5)
            ],
            "monsters": [
                {
                    "name": f"Monster {i}",
                    "header": {"cr": str(i), "behavior": "Bold"},
                    "offence": {"spells": ["Fire"]},
                    "statistics": {"skills": {"Skill 0": "+2", "Skill 1": "+3"}},
                    "abilities": [{"name": f"Abil {i}", "description": "Desc"}],
                }
                for i in range(10)
            ],
        },
        source_name="Perf Book",
    )

    query_count = 0

    def _count_queries(*_args):
        nonlocal query_count
        query_count += 1

    event.listen(test_engine, "before_cursor_execute", _count_queries)
    try:
        with get_session() as session:
            monsters = get_monsters(session, limit=10)
            serialized = [monster_to_dict(m) for m in monsters]
            assert len(serialized) == 10
        # 1 main query + 6 eager-load queries (behaviors, abilities, technicks, magicks, performances, skill_links)
        assert query_count <= 10

        query_count = 0
        with get_session() as session:
            options = get_character_builder_options(session)
            assert len(options["skills"]) >= 5
        assert query_count <= 20
    finally:
        event.remove(test_engine, "before_cursor_execute", _count_queries)


def test_indexes_and_normalize_url_and_campaign_characters() -> None:
    """Redundant source_id indexes are removed, secondary FK indexes exist, and helpers work."""

    test_engine = _setup_db()
    insp = inspect(test_engine)

    # Leading-column redundant index on races.source_id should not exist
    race_indexes = insp.get_indexes("races")
    assert not any(idx["column_names"] == ["source_id"] for idx in race_indexes)

    # Secondary FK index on campaign_characters.character_id should exist
    cc_indexes = insp.get_indexes("campaign_characters")
    assert any(idx["column_names"] == ["character_id"] for idx in cc_indexes)

    # _normalize_url routes postgres:// to explicit driver scheme
    normalized = _normalize_url("postgres://user:pass@localhost/db")
    assert normalized.startswith(("postgresql+psycopg://", "postgresql+psycopg2://"))

    with get_session() as session:
        user = create_user_with_password(
            session, email="c@example.com", password="secret-password"
        )
        camp = create_campaign(session, user, {"name": "Party"})
        char = create_character(session, user, {"name": "Mustadio"})
        upsert_campaign_character(session, camp, char)
        session.commit()
        assert [c.name for c in get_campaign_characters(session, camp.campaign_id)] == [
            "Mustadio"
        ]


# ---------------------------------------------------------------------------
# Low Severity Regression Tests
# ---------------------------------------------------------------------------


def test_metadata_naming_convention_check_constraints_and_uuid_helpers() -> None:
    """Base.metadata defines naming_convention, domain check constraints enforce invariants, and get_book_by_id handles invalid UUIDs."""

    assert Base.metadata.naming_convention == NAMING_CONVENTION

    _setup_db()
    with get_session() as session:
        assert get_book_by_id(session, "not-a-valid-uuid") is None
        user = create_user_with_password(
            session, email="low@example.com", password="secret-password"
        )
        assert resolve_uuid(str(user.id)) == user.id

        # CheckConstraint rejects level < 1
        bad_char = Character(user_id=user.id, name="Invalid", level=0)
        session.add(bad_char)
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()

