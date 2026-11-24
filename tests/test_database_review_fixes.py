"""Regression tests for database & shared query code-review fixes."""

from __future__ import annotations

import hashlib
from datetime import timedelta

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from lastarctoolkit.database import (
    _initialized_engines,
    configure_database,
    get_session,
    init_db,
    populate_database,
)
from lastarctoolkit.database.models.book_models import Book, Monster, Race
from lastarctoolkit.database.models.web_models import AuthSession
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
    create_user_with_password,
    create_verification_token,
    get_session_by_token,
    hash_password,
    prune_expired_sessions,
    update_encounter_state,
    upsert_campaign_character,
    verify_password,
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
