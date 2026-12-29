# AGENTS.md

## Commands

### Python (Backend, CLI, Parser, Database)

Requires Python `>=3.14` managed via `uv`. Run from repository root:

- **Run all tests**: `uv run pytest`
- **Run a single test file / test**: `uv run pytest tests/parser/tests_classParser.py -k test_name`
  - Note: Test files use both `test_*.py` (root `tests/`) and `tests_*.py` (`tests/parser/tests_*Parser.py`), configured in `pyproject.toml`.
- **Run CLI**: `uv run main --help` (or `uv run lastarctoolkit --help`)
  - Import a PDF into DB: `uv run main database populate <path/to/book.pdf>`
  - Query DB (or PDF directly with `-p`): `uv run main query <element_type> [--json] [-q <text>] [-p <pdf>]`
  - Reset local DB: `uv run main database reset --yes`
- **Run FastAPI server**: `uv run main web dev` (development), `uv run main web run` (production), or `uv run main web build` (builds the Svelte frontend)

### Frontend (`src/lastarctoolkit/web/frontend`)

Requires Node `22.17.0` (`.nvmrc`, enforced via `engine-strict=true` in `.npmrc`). Run from `src/lastarctoolkit/web/frontend/`:

- **Dev server**: `npm run dev` (runs on `http://localhost:5173` and proxies `/v1/api` to `http://127.0.0.1:${APP_PORT:-8000}`; backend CORS allows `:5173`)
- **Build SPA for FastAPI**: `npm run build` (outputs static bundle to `src/lastarctoolkit/web/frontend/dist/`)
- **Typecheck**: `npm run check`
- **Lint & Format**: `npm run lint` (`prettier --check . && eslint .`) / `npm run format` (`prettier --write .`)
- **Unit tests**: `npm test` (or single file: `npm run test:unit -- --run src/lib/encounters/calculator.spec.ts`)
  - Vitest runs in a Node environment (`server` project in `vite.config.ts`) for `src/**/*.{test,spec}.{js,ts}` (excluding `*.svelte.{test,spec}.*`).

## Documentation (`docs/`)

Start at `docs/README.md` for full system maps before exploring large subsystems:

- **Modules (`docs/modules/`)**: Source-to-responsibility maps for `cli.md`, `dataExtractors.md`, `shared.md`, and `web.md`.
- **Database (`docs/database/`)**: Engine/lifecycle (`README.md`), rulebook schema (`book-models.md`), user/web schema (`web-models.md`), and CRUD/serializers (`queries.md`).
- **Web (`docs/web/`)**: Feature docs (`Auth.md`, `Campaign.md`, `Characters.md`, `Compendium.md`, `EncounterBuilder.md`, `OfflineStorage.md`), FastAPI catalog (`backend/api.md`), and SvelteKit layout/route maps (`frontend/Layouts.md`, `frontend/pages/Pages.md`).

## Architecture & Data Flow

1. **PDF Extraction (`src/lastarctoolkit/dataExtractors/`, `docs/modules/dataExtractors.md`)**
   - `pdfParserV1` (`dataExtractors/__init__.py`) resolves chapter page ranges from the PDF table of contents (`doc.get_toc()`), strips purchaser watermarks/PII and page furniture via `sanitize()`, and delegates to chapter parsers in `dataExtractors/parsers/*Parser.py` paired with label constants in `dataExtractors/labels/*.py`.
   - Pass `preserve_numbers=True` to `sanitize()` when extracting chapters where standalone numbers are table data rather than page numbers (e.g., Chapter 3 classes, Chapter 5 skills, Chapter 7 equipage).
   - Shared text normalization and parenthetical-aware comma splitting (`clean_lines`, `join_lines`, `split_comma_values`) live in `src/lastarctoolkit/shared/parser.py`.

2. **Database & Persistence (`src/lastarctoolkit/database/`, `docs/database/README.md`)**
   - Settings load from environment / `.env` via `pydantic-settings` (`src/lastarctoolkit/shared/settings.py`). Default database is `sqlite:///lastarctoolkit.db` when `LASTARC_DATABASE_URL` is unset, overridable via `LASTARC_DATABASE_URL` or `configure_database(url)`.
   - SQLAlchemy 2.x ORM models live in `database/models/`:
     - `book_models/` (`docs/database/book-models.md`): Rulebook entities scoped to a source `Book` (`source_id -> books.uuid`). Names are unique per `(source_id, name)` (or `(source_id, category, name)` for `Equipage`), not globally.
     - `web_models/` (`docs/database/web-models.md`): Web app entities (`User`, `AuthAccount`, `AuthSession`, `AuthVerification`, `Campaign`, `CampaignSource`, `CampaignCharacter`, `CampaignEncounter`, `Character`, `Encounter`, `EncounterMonster`, `EncounterState`).
   - `populate_database()` (`database/__init__.py`) inserts book records in strict dependency order: foundational records (`skills`, `technicks`, `magick`, `performances`) before dependent records (`races`, `classes`, `equipage`, `monsters`) so foreign-key and many-to-many relationships link to canonical rows.
   - Each `database/query/<entity>.py` module (`docs/database/queries.md`) implements `create_*`, `get_*`, and `<entity>_to_dict` functions; book entity serializers round-trip the exact dictionary shape produced by the PDF parsers.

3. **Shared Query Dispatcher (`src/lastarctoolkit/shared/constants.py`, `database_query.py`, `docs/modules/shared.md`)**
   - `query_elements()` and `get_element_query_registry()` back both the CLI (`lastarctoolkit query`) and FastAPI (`GET /v1/api/query` and `GET /v1/api/query/schema`).
   - Supported `ElementType` values: `monsters`, `races`, `classes`, `equipage`, `skills`, `technicks`, `magick`, `magick_schools`, `high_arcana`, `performances` (plus aliases in `ELEMENT_TYPE_ALIASES`).
   - Compendium queries enforce strict pagination bounds (`MIN_QUERY_LIMIT = 1`, `DEFAULT_QUERY_LIMIT = 10`, `MAX_QUERY_LIMIT = 15`); passing `limit > 15` raises `ValueError` (HTTP 400).
   - When adding or modifying filters/sort fields for an element type, update:
     1. `src/lastarctoolkit/database/query/<entity>.py`
     2. `src/lastarctoolkit/shared/constants.py` (`ELEMENT_ALLOWED_FILTERS`, `ELEMENT_SORT_FIELDS`) and `src/lastarctoolkit/shared/database_query.py` (`get_element_query_registry`)
     3. `src/lastarctoolkit/cli/commands/query.py`
     4. `src/lastarctoolkit/web/backend/apis/compendium.py`
     5. `src/lastarctoolkit/web/frontend/src/lib/constants.ts` (`COMPENDIUM_CATEGORIES`) and `src/lastarctoolkit/web/frontend/src/lib/compendium/types.ts`

4. **Shared Domain Rules (Backend ↔ Frontend Parity)**
   - **Character & effects math** (`docs/web/Characters.md`): Keep `shared/character_logic.py` and `shared/effects_engine.py` in sync with `#lib/characters/calculator.ts` and `#lib/characters/effects.ts`.
   - **Encounter & combat tracker** (`shared/encounter_logic.py`, `#lib/encounters/calculator.ts`, `#lib/constants.ts`, `docs/web/EncounterBuilder.md`): Last Arc rules differ from D&D 5e:
     - **Initiative**: Lowest roll acts first using die sizes (`d4` fastest through `d12` slowest, default `d8`), tie-broken by higher `agi` score descending, then coin flip / name.
     - **Difficulty**: `base_apl = avg(player_levels)`, `effective_apl = base_apl + (player_count - 4)`, `encounter_score = sum(cr * count) / 3`. Balanced when `encounter_score <= effective_apl + 3` and no enemy level exceeds `effective_apl + 5`.
     - **Tracker state concurrency**: `EncounterState` mutations check an optimistic `revision` counter (`EncounterStateConflictError` -> HTTP 409 on mismatch).

5. **Web Backend & Frontend (`src/lastarctoolkit/web/`, `docs/modules/web.md`, `docs/web/backend/api.md`)**
   - FastAPI (`web/backend/app.py`) mounts `/v1/api` routers (`compendium`, `auth`, `campaigns`, `characters`, `encounters`) first, then serves `src/lastarctoolkit/web/frontend/dist/` with SPA fallback to `index.html`. Unknown `/api/*` or `/v1/api/*` paths return 404; if `dist/` is absent, `/` returns a JSON health status.
   - OpenAPI routes (`/docs`, `/redoc`, `/openapi.json`) are disabled and return 404 unless `APP_DEBUG=true`, `FASTAPI_ENV` is `development`/`dev`/`debug`, or `create_app(debug=True)`.
   - Auth (`docs/web/Auth.md`) uses `better-auth.session_token` HTTP-only cookies (or `Authorization: Bearer <token>`); frontend API calls use `authFetch` from `#lib/auth/client.svelte.ts`.
   - Frontend uses Svelte 5 (runes mode forced in `vite.config.ts`), SvelteKit with `ssr = false` (`+layout.ts`) and `@sveltejs/adapter-static`, Tailwind CSS v4, DaisyUI v5, and `shadcn-svelte` (`maia` style, `@hugeicons/svelte`). Character persistence and query caching also use a local-first browser vault and ETag caching (`docs/web/OfflineStorage.md`).

## Gotchas & Conventions

- **In-memory DB in tests**: `lastarctoolkit.database` holds a module-level `engine` and `SessionLocal`. Before invoking CLI commands, FastAPI `TestClient`, or `populate_database()` without an explicit session in tests, call `configure_database("sqlite://")` so tests use an in-memory SQLite database instead of mutating `./lastarctoolkit.db`.
- **`--path` vs DB query options**: In `lastarctoolkit query`, passing `--path/-p <pdf>` parses the PDF directly and rejects any DB filter, sort, or pagination flags.
- **Frontend import alias**: Use `#lib/...` (configured in `package.json` `imports` and `components.json`), not SvelteKit's default `$lib/...`.
