# Database Documentation

The database layer persists both canonical rulebook data extracted from Last Arc PDFs and user-owned web application state (authentication, campaigns, characters, and encounters) using SQLAlchemy 2.x ORM models.

## Overview

- **Engine & Session Lifecycle**: Configured via [`settings.py`](../../src/lastarctoolkit/shared/settings.py) (`LASTARC_DATABASE_URL`, defaulting to `sqlite:///lastarctoolkit.db`) and managed by [`database/__init__.py`](../../src/lastarctoolkit/database/__init__.py). Supports SQLite (with `PRAGMA foreign_keys=ON` and explicit transaction boundaries) as well as PostgreSQL (`psycopg` / `psycopg2` with `QueuePool`, `statement_timeout`, `idle_in_transaction_session_timeout`, and optional `NullPool` + `prepare_threshold=None` for PgBouncer / Supabase Transaction Mode).
- **Schema Initialization & Postgres Hardening**: `init_db()` creates all declared tables on [`Base`](../../src/lastarctoolkit/database/models/base.py) (compiling `JSONBVariant` columns to `JSONB` on PostgreSQL and `JSON` on SQLite, plus functional `lower(name)` indexes, composite monster filter indexes, session expiry indexes, and a partial index on public campaigns) and applies lightweight additive upgrades (such as `encounter_states.revision`). For PostgreSQL / Supabase production deployments, `apply_postgres_trgm_indexes()` installs `pg_trgm` GIN search indexes concurrently and `apply_supabase_rls_lockdown()` enables Row-Level Security and revokes PostgREST `anon`/`authenticated` table privileges (`lastarctoolkit database harden-postgres --dry-run`). `reset_database()` drops and recreates all tables.
- **Book Population Order**: `populate_database()` writes extracted PDF sections in dependency order — foundational definitions (`skills`, `technicks`, `magick`, `performances`) before dependent entities (`races`, `classes`, `equipage`, `monsters`) — so foreign keys and association tables resolve to canonical records.

## Documentation Index

| Document | Scope |
| --- | --- |
| [Book Models](./book-models.md) | Relational schema for parsed rulebook entities (`books`, `races`, `base_classes`, `monsters`, `skills`, `technicks`, `magicks`, `performances`, `equipage`). |
| [Web Models](./web-models.md) | Relational schema for web application entities (`users`, `auth_*`, `campaigns`, `characters`, `encounters`, `encounter_states`). |
| [Query & Persistence Layer](./queries.md) | CRUD, serialization, stub filtering, and shared query dispatchers backing the CLI and REST API. |

## High-Level Relationships

```text
books (Book Models)
 ├─ races ───────────────────────────< characters (Web Models)
 ├─ base_classes ────────────────────< characters
 ├─ monsters ────────────────────────< encounter_monsters >── encounters ── encounter_states
 ├─ skills / technicks / magicks / performances / equipage
 └─ campaign_sources >── campaigns ──< campaign_characters >── characters
                                   └─< campaign_encounters >── encounters

users ──< auth_sessions / auth_accounts
      ──< campaigns / characters / encounters
```

## Core Source Files

- **Database Engine & Population**: [`src/lastarctoolkit/database/__init__.py`](../../src/lastarctoolkit/database/__init__.py)
- **Declarative Base**: [`src/lastarctoolkit/database/models/base.py`](../../src/lastarctoolkit/database/models/base.py)
- **Model Registry**: [`src/lastarctoolkit/database/models/__init__.py`](../../src/lastarctoolkit/database/models/__init__.py)
- **Book Models Package**: [`src/lastarctoolkit/database/models/book_models/__init__.py`](../../src/lastarctoolkit/database/models/book_models/__init__.py)
- **Web Models Package**: [`src/lastarctoolkit/database/models/web_models/__init__.py`](../../src/lastarctoolkit/database/models/web_models/__init__.py)
- **Query Package**: [`src/lastarctoolkit/database/query/__init__.py`](../../src/lastarctoolkit/database/query/__init__.py)
- **Database Settings**: [`src/lastarctoolkit/shared/settings.py`](../../src/lastarctoolkit/shared/settings.py)

## Related Documentation

- [CLI Module](../modules/cli.md) — `database populate`, `database reset`, and `query` commands.
- [Data Extractors Module](../modules/dataExtractors.md) — PDF parsers producing the dictionaries persisted into Book Models.
- [Shared Module](../modules/shared.md) — Shared query dispatcher, pagination rules, and domain calculators.
- [Web Module](../modules/web.md) — Backend APIs and frontend features backed by the database.
