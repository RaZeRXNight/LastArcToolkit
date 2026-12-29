# Documentation

Central documentation index for **LastArcToolkit** ([`src/lastarctoolkit/__init__.py`](../src/lastarctoolkit/__init__.py)), organized by module, database layer, and web feature system.

## Modules (`docs/modules/`)

System maps linking each package's source files to its responsibilities:

- [CLI](./modules/cli.md) — Typer command-line interface (`query`, `database`, `web`).
- [Data Extractors](./modules/dataExtractors.md) — `pymupdf`-based PDF extraction pipeline (`pdfParserV1`, chapter parsers, and label definitions).
- [Shared](./modules/shared.md) — Settings, query dispatcher/constants, parser helpers, character/effects math, encounter rules, and High Arcana compatibility.
- [Web](./modules/web.md) — System-by-system index of the FastAPI backend and Svelte 5 SPA frontend.

## Database (`docs/database/`)

Relational schema, persistence order, and query helpers powered by SQLAlchemy 2.x:

- [Database Overview](./database/README.md) — Engine configuration, session lifecycle, `init_db`/`reset_database`/`populate_database`, and high-level relationships.
- [Book Models](./database/book-models.md) — Canonical parsed rulebook tables (`books`, `races`, `base_classes`, `monsters`, `skills`, `technicks`, `magicks`, `performances`, `equipage`).
- [Web Models](./database/web-models.md) — User-owned web application tables (`users`, `auth_*`, `campaigns`, `characters`, `encounters`, `encounter_states`).
- [Query & Persistence Layer](./database/queries.md) — CRUD, serialization, stub filtering, and shared query dispatchers.

## Web Systems (`docs/web/`)

Feature-level and layer-level documentation for the web application:

- [Auth](./web/Auth.md) — BetterAuth-compatible email/password sessions and frontend auth store.
- [Campaigns](./web/Campaign.md) — Source-book toggles, party rosters, and linked encounters.
- [Characters](./web/Characters.md) — Hero directory, 10-step Character Builder, and living Character Sheet.
- [Compendium](./web/Compendium.md) — Multi-book reference browser, item dossiers, and High Arcana compatibility.
- [Encounter Builder](./web/EncounterBuilder.md) — Tactical encounter planner, APL/CR difficulty math, and live combat tracker.
- [Offline Storage & Caching](./web/OfflineStorage.md) — Local-first IndexedDB/localStorage character vault, query cache, and HTTP ETag caching.
- [Backend API](./web/backend/api.md) — FastAPI `/v1/api` router catalog and SPA static serving.
- [Frontend Layouts](./web/frontend/Layouts.md) — Root SPA layout, navigation menu, theme toggle, and global sheets.
- [Frontend Pages](./web/frontend/pages/Pages.md) — Route-to-component and endpoint reference.

## Key Dependencies

- [SQLAlchemy](https://docs.sqlalchemy.org/en/20/orm/quickstart.html)
- [FastAPI](https://fastapi.tiangolo.com/)
- [Typer](https://typer.tiangolo.com/)
- [PyMuPDF](https://pymupdf.readthedocs.io/)
- [Svelte 5 / SvelteKit](https://svelte.dev/docs)
