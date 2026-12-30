"""Regression tests for PostgreSQL & Supabase best-practices hardening."""

from __future__ import annotations

import gc
from uuid import uuid4

import pytest
from sqlalchemy import event
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.exc import IntegrityError
from sqlalchemy.pool import NullPool, QueuePool
from sqlalchemy.schema import CreateIndex, CreateTable

import lastarctoolkit.database as db_module
from lastarctoolkit.database import (
    _build_engine,
    _build_postgres_connect_args,
    apply_postgres_trgm_indexes,
    apply_supabase_rls_lockdown,
    build_postgres_trgm_index_ddl,
    build_supabase_rls_lockdown_ddl,
    configure_database,
    get_session,
    init_db,
    populate_database,
)
from lastarctoolkit.database.models.base import Base
from lastarctoolkit.database.models.book_models import Book
from lastarctoolkit.database.query import (
    create_book,
    create_encounter,
    create_user_with_password,
    get_monsters,
    set_encounter_monsters,
)
from lastarctoolkit.shared.settings import Settings
from lastarctoolkit.web.backend.apis.encounters import (
    _ENCOUNTER_STATE_LOCKS,
    _get_encounter_state_lock,
)


def _setup_sqlite_db():
    eng = configure_database("sqlite://")
    init_db(eng, force=True)
    return eng


# ---------------------------------------------------------------------------
# 1. Schema DDL: JSONB on PostgreSQL, JSON on SQLite, TIMESTAMPTZ, FK indexes
# ---------------------------------------------------------------------------


def test_all_json_columns_compile_to_jsonb_on_postgresql_and_json_on_sqlite() -> None:
    pg_dialect = postgresql.dialect()
    sqlite_dialect = sqlite.dialect()

    expected_json_cols = {
        ("aeons", "spells"),
        ("aeons", "stat_progression"),
        ("aeons", "table_notes"),
        ("aeons", "technicks"),
        ("base_classes", "available_talent_trees"),
        ("base_classes", "class_features"),
        ("base_classes", "extra_sections"),
        ("base_classes", "requirements"),
        ("characters", "data"),
        ("class_level_perks", "features"),
        ("class_talents", "prerequisites"),
        ("encounter_states", "combatants"),
        ("encounter_states", "log"),
        ("encounters", "player_levels"),
        ("equipage", "properties"),
        ("monsters", "immunities"),
        ("monsters", "weaknesses"),
        ("monsters", "defence_data"),
        ("monsters", "attacks"),
        ("monsters", "offence_data"),
        ("monsters", "attributes"),
        ("races", "metadata"),
        ("supplemental_talents", "prerequisites"),
        ("technicks", "prerequisites"),
    }

    found_json_cols: set[tuple[str, str]] = set()
    for table_name, table in Base.metadata.tables.items():
        for col in table.columns:
            if type(col.type).__name__ == "JSON":
                found_json_cols.add((table_name, col.name))
                pg_type = col.type.compile(dialect=pg_dialect)
                sq_type = col.type.compile(dialect=sqlite_dialect)
                assert pg_type == "JSONB", (
                    f"{table_name}.{col.name} compiled to {pg_type!r} on PostgreSQL"
                )
                assert sq_type == "JSON", (
                    f"{table_name}.{col.name} compiled to {sq_type!r} on SQLite"
                )

    assert found_json_cols == expected_json_cols


def test_schema_has_zero_unindexed_foreign_keys_and_zero_naive_datetimes() -> None:
    pg_dialect = postgresql.dialect()

    for table_name, table in Base.metadata.tables.items():
        indexed_leading: set[str] = set()
        pk_cols = [c.name for c in table.primary_key.columns]
        if pk_cols:
            indexed_leading.add(pk_cols[0])
        for idx in table.indexes:
            cols = [c.name for c in idx.columns]
            if cols:
                indexed_leading.add(cols[0])
        for constraint in table.constraints:
            if (
                hasattr(constraint, "columns")
                and constraint.__class__.__name__ == "UniqueConstraint"
            ):
                cols = [c.name for c in constraint.columns]
                if cols:
                    indexed_leading.add(cols[0])

        for fk in table.foreign_keys:
            assert fk.parent.name in indexed_leading, (
                f"Unindexed FK {table_name}.{fk.parent.name} -> {fk.column}"
            )

        for col in table.columns:
            if type(col.type).__name__ == "DateTime":
                assert getattr(col.type, "timezone", False) is True, (
                    f"Naive DateTime column: {table_name}.{col.name}"
                )
                compiled = col.type.compile(dialect=pg_dialect)
                assert "WITH TIME ZONE" in compiled.upper()


# ---------------------------------------------------------------------------
# 2. Functional lower(name) indexes, partial index, expiry & filter indexes
# ---------------------------------------------------------------------------


def test_postgres_functional_partial_and_filter_indexes_compile_cleanly() -> None:
    pg_dialect = postgresql.dialect()
    sqlite_dialect = sqlite.dialect()

    all_index_names = {
        idx.name
        for table in Base.metadata.tables.values()
        for idx in table.indexes
    }

    expected_indexes = {
        "ix_aeons_source_lower_name",
        "ix_aeons_lower_name",
        "ix_aeons_source_category",
        "ix_aeons_source_affinity",
        "ix_base_classes_source_lower_name",
        "ix_base_classes_lower_name",
        "ix_equipage_source_cat_lower_name",
        "ix_equipage_lower_name",
        "ix_eq_craft_mat_equipage_sort",
        "ix_eq_craft_mat_lower_name",
        "ix_magick_schools_source_lower_name",
        "ix_magicks_source_lower_name",
        "ix_magicks_lower_name",
        "ix_high_arcana_source_lower_name",
        "ix_monsters_source_lower_name",
        "ix_monsters_lower_name",
        "ix_monsters_source_cr",
        "ix_monsters_source_type",
        "ix_monsters_source_size",
        "ix_monsters_source_level",
        "ix_monster_loot_monster_drop_sort",
        "ix_monster_loot_lower_raw_name",
        "ix_supp_talent_trees_source_lower_name",
        "ix_supp_talent_trees_lower_name",
        "ix_supp_talent_trees_lower_target_class",
        "ix_abilities_source_lower_name",
        "ix_behaviors_source_lower_name",
        "ix_performances_source_lower_name",
        "ix_performances_lower_name",
        "ix_races_source_lower_name",
        "ix_races_lower_name",
        "ix_skills_source_lower_name",
        "ix_skills_lower_name",
        "ix_technicks_source_lower_name",
        "ix_technicks_lower_name",
        "ix_campaigns_public_created_at",
        "ix_auth_sessions_expires_at",
        "ix_auth_verifications_expires_at",
    }
    assert expected_indexes.issubset(all_index_names)

    # Verify partial index compiles with dialect-appropriate WHERE clauses
    campaigns_table = Base.metadata.tables["campaigns"]
    partial_idx = next(
        idx
        for idx in campaigns_table.indexes
        if idx.name == "ix_campaigns_public_created_at"
    )
    pg_partial_sql = str(CreateIndex(partial_idx).compile(dialect=pg_dialect))
    sq_partial_sql = str(CreateIndex(partial_idx).compile(dialect=sqlite_dialect))
    assert "WHERE public IS TRUE" in pg_partial_sql
    assert "WHERE public = 1" in sq_partial_sql

    # Verify every table and index compiles cleanly for PostgreSQL
    for table in Base.metadata.sorted_tables:
        ddl = str(CreateTable(table).compile(dialect=pg_dialect))
        assert f"CREATE TABLE {table.name}" in ddl
        for idx in table.indexes:
            idx_ddl = str(CreateIndex(idx).compile(dialect=pg_dialect))
            assert "CREATE " in idx_ddl


def test_books_name_unique_constraint_and_race_safe_create_book() -> None:
    _setup_sqlite_db()
    with get_session() as session:
        first = create_book(session, "Core Rulebook")
        second = create_book(session, "Core Rulebook")
        assert first.uuid == second.uuid
        session.commit()

        # Direct duplicate insert must be rejected by the DB unique constraint
        session.add(Book(name="Core Rulebook"))
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()

        # Calling create_book with a new UUID but existing name safely returns existing row
        recovered = create_book(session, "Core Rulebook", book_uuid=uuid4())
        assert recovered.uuid == first.uuid


# ---------------------------------------------------------------------------
# 3. Engine pooling, safety timeouts, and PgBouncer transaction-mode config
# ---------------------------------------------------------------------------


def test_postgres_connect_args_include_timeouts_and_pgbouncer_prepared_stmt_toggle() -> None:
    # Default psycopg2/psycopg URL gets statement & idle-in-transaction timeouts
    args_default = _build_postgres_connect_args(
        "postgresql+psycopg2://user:pass@localhost:5432/db"
    )
    assert "-c statement_timeout=30000" in args_default["options"]
    assert "-c idle_in_transaction_session_timeout=30000" in args_default["options"]
    assert "prepare_threshold" not in args_default

    # Existing caller options are preserved and not duplicated
    args_merged = _build_postgres_connect_args(
        "postgresql+psycopg2://user:pass@localhost:5432/db",
        {"options": "-c search_path=app -c statement_timeout=5000"},
    )
    assert "-c search_path=app" in args_merged["options"]
    assert "-c statement_timeout=5000" in args_merged["options"]
    assert "statement_timeout=30000" not in args_merged["options"]
    assert "-c idle_in_transaction_session_timeout=30000" in args_merged["options"]

    # psycopg3 with disable_prepared_statements=True disables server-side prepares
    args_pgbouncer = _build_postgres_connect_args(
        "postgresql+psycopg://user:pass@pooler.supabase.com:6543/postgres",
        disable_prepared_statements=True,
    )
    assert args_pgbouncer["prepare_threshold"] is None

    # Disabling timeouts with 0 omits timeout options
    args_no_timeout = _build_postgres_connect_args(
        "postgresql+psycopg2://user:pass@localhost:5432/db",
        statement_timeout_ms=0,
        idle_in_transaction_timeout_ms=0,
    )
    assert "options" not in args_no_timeout


def test_build_engine_selects_queue_pool_or_null_pool_correctly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[tuple[str, dict]] = []

    def fake_create_engine(url: str, **kwargs):
        captured.append((url, kwargs))
        return object()

    monkeypatch.setattr(db_module, "create_engine", fake_create_engine)

    # Standard Postgres -> QueuePool + timeouts
    _build_engine("postgresql+psycopg2://user:pass@db:5432/lastarc")
    url1, kwargs1 = captured[-1]
    assert url1.startswith("postgresql+psycopg2://")
    assert kwargs1["poolclass"] is QueuePool
    assert kwargs1["pool_pre_ping"] is True
    assert "-c statement_timeout=30000" in kwargs1["connect_args"]["options"]

    # PgBouncer / Supabase Transaction Mode -> NullPool (no QueuePool-only args) + prepare_threshold=None
    _build_engine(
        "postgresql+psycopg://user:pass@pooler.supabase.com:6543/postgres",
        use_null_pool=True,
    )
    url2, kwargs2 = captured[-1]
    assert url2.startswith("postgresql+psycopg://")
    assert kwargs2["poolclass"] is NullPool
    assert "pool_size" not in kwargs2
    assert "max_overflow" not in kwargs2
    assert kwargs2["connect_args"]["prepare_threshold"] is None


def test_settings_rejects_negative_timeout_values() -> None:
    with pytest.raises(ValueError, match=">= 0"):
        Settings(lastarc_db_statement_timeout_ms=-1)
    with pytest.raises(ValueError, match=">= 0"):
        Settings(lastarc_db_idle_in_transaction_timeout_ms=-5)


# ---------------------------------------------------------------------------
# 4. Write-path N+1 elimination & weak-reference encounter lock cleanup
# ---------------------------------------------------------------------------


def test_set_encounter_monsters_batches_monster_validation_in_single_query() -> None:
    eng = _setup_sqlite_db()
    populate_database(
        {
            "monsters": [
                {"name": f"Slime {i}", "header": {"cr": "1", "level": "1"}}
                for i in range(6)
            ]
        },
        source_name="Batch Test Book",
    )

    with get_session() as session:
        user = create_user_with_password(
            session, email="batch@example.com", password="secret-password"
        )
        encounter = create_encounter(session, {"name": "Slime Wave"}, creator=user)
        monsters = get_monsters(session, limit=10)
        assert len(monsters) == 6
        session.commit()

        monster_selects: list[str] = []

        def _count_queries(_conn, _cursor, statement, _params, _ctx, _many):
            lowered = statement.lower()
            if statement.lstrip().upper().startswith("SELECT") and "from monsters" in lowered:
                monster_selects.append(statement)

        event.listen(eng, "before_cursor_execute", _count_queries)
        try:
            set_encounter_monsters(
                session,
                encounter,
                [{"monster_id": m.id, "count": 1} for m in monsters],
            )
            session.commit()
        finally:
            event.remove(eng, "before_cursor_execute", _count_queries)

        # Single IN(...) batch query instead of 6 per-monster SELECTs
        assert len(monster_selects) == 1
        assert "IN" in monster_selects[0].upper()


def test_encounter_state_locks_are_garbage_collected_when_unreferenced() -> None:
    enc_id = uuid4()
    lock = _get_encounter_state_lock(enc_id)
    assert enc_id in _ENCOUNTER_STATE_LOCKS
    with lock:
        assert _get_encounter_state_lock(enc_id) is lock

    del lock
    gc.collect()
    assert enc_id not in _ENCOUNTER_STATE_LOCKS


# ---------------------------------------------------------------------------
# 5. Concurrent pg_trgm DDL & Supabase RLS lockdown DDL helpers
# ---------------------------------------------------------------------------


def test_postgres_trgm_and_supabase_rls_ddl_helpers() -> None:
    trgm_ddl = build_postgres_trgm_index_ddl()
    assert trgm_ddl[0] == "CREATE EXTENSION IF NOT EXISTS pg_trgm"
    for stmt in trgm_ddl[1:]:
        assert "CREATE INDEX CONCURRENTLY IF NOT EXISTS" in stmt
        assert "USING gin" in stmt
        assert "gin_trgm_ops" in stmt

    rls_ddl = build_supabase_rls_lockdown_ddl()
    joined = "\n".join(rls_ddl)
    for sensitive_table in (
        "users",
        "auth_sessions",
        "auth_accounts",
        "auth_verifications",
        "characters",
        "campaigns",
        "encounters",
        "encounter_states",
    ):
        assert f'ALTER TABLE "{sensitive_table}" ENABLE ROW LEVEL SECURITY' in joined
        assert f'REVOKE ALL ON TABLE "{sensitive_table}" FROM anon' in joined
        assert f'REVOKE ALL ON TABLE "{sensitive_table}" FROM authenticated' in joined

    # Both apply helpers are safe no-ops on SQLite
    eng = _setup_sqlite_db()
    assert apply_postgres_trgm_indexes(eng) == []
    assert apply_supabase_rls_lockdown(eng) == []


def test_cli_database_harden_postgres_dry_run_outputs_ddl() -> None:
    from typer.testing import CliRunner

    from lastarctoolkit.cli.commands.database import database_app

    runner = CliRunner()
    result = runner.invoke(
        database_app, ["harden-postgres", "--trgm", "--rls", "--dry-run"]
    )
    assert result.exit_code == 0, result.output
    assert "CREATE EXTENSION IF NOT EXISTS pg_trgm;" in result.output
    assert "CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_monsters_name_trgm" in result.output
    assert 'ALTER TABLE "users" ENABLE ROW LEVEL SECURITY;' in result.output
    assert 'REVOKE ALL ON TABLE "auth_sessions" FROM anon' in result.output
