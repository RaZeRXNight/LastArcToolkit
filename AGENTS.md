# AGENTS.md

## Commands

### Python (Backend, CLI, Parser, Database)

Requires Python `>=3.14` managed via `uv`. Run from repository root:

- **Run all tests**: `uv run pytest`
- **Run a single test file / test**: `uv run pytest tests/parser/tests_classParser.py -k test_name`
  - Note: Test files use both `test_*.py` (root `tests/`) and `tests_*.py` (`tests/parser/tests_*Parser.py`), configured in `pyproject.toml`.
- **Run CLI**: `uv run main --help` (or `uv run lastarctoolkit --help`)
  - Import a PDF into SQLite: `uv run main parse populate <path/to/book.pdf>`
  - Query DB (or PDF directly with `-p`): `uv run main query <element_type> [--json] [-q <text>] [-p <pdf>]`
  - Reset local DB: `uv run main database reset --yes`
- **Run FastAPI server**: `uv run main web dev` (development) or `uv run main web run` (production)

### Frontend (`src/lastarctoolkit/web/frontend`)

Requires Node `22.17.0` (`.nvmrc`, enforced via `engine-strict=true` in `.npmrc`). Run from `src/lastarctoolkit/web/frontend/`:

- **Dev server**: `npm run dev` (runs on `http://localhost:5173`; backend CORS allows `:5173`)
- **Build SPA for FastAPI**: `npm run build` (outputs static bundle to `src/lastarctoolkit/web/frontend/dist/`)
- **Typecheck**: `npm run check`
- **Lint & Format check**: `npm run lint` (`prettier --check . && eslint .`)
- **Unit tests**: `npm run test:unit -- --run`
  - Vitest defines two projects in `vite.config.ts`: `server` (Node environment for `src/**/*.{test,spec}.{js,ts}`) and `client` (Playwright Chromium headless browser for `src/**/*.svelte.{test,spec}.{js,ts}`).
- **E2E tests**: `npm run test:e2e`

## Architecture & Data Flow

1. **PDF Extraction (`src/lastarctoolkit/dataExtractors/`)**
   - `pdfParserV1` (`dataExtractors/__init__.py`) resolves chapter page ranges from the PDF table of contents (`doc.get_toc()`), strips purchaser watermarks/PII and page furniture via `sanitize()`, and delegates to chapter parsers in `dataExtractors/parsers/*Parser.py` paired with label constants in `dataExtractors/labels/*.py`.
   - Pass `preserve_numbers=True` to `sanitize()` when extracting chapters where standalone numbers are table data rather than page numbers (e.g., Chapter 3 classes, Chapter 5 skills, Chapter 7 equipage).
   - Shared text normalization and parenthetical-aware comma splitting (`clean_lines`, `join_lines`, `split_comma_values`) live in `src/lastarctoolkit/shared/parser.py`.

2. **Database & Persistence (`src/lastarctoolkit/database/`)**
   - SQLAlchemy 2.x ORM models live in `database/models/` (schema spec in `docs/modules/database.md`). Default database is `sqlite:///lastarctoolkit.db`, overridable via `LASTARC_DATABASE_URL` or `configure_database(url)`.
   - All entities are scoped to a source `Book` (`source_id -> books.uuid`). Names are unique per `(source_id, name)` (or `(source_id, category, name)` for `Equipage`), not globally.
   - `populate_database()` (`database/__init__.py`) inserts records in strict dependency order: foundational records (`skills`, `technicks`, `magick`, `performances`) before dependent records (`races`, `classes`, `equipage`, `monsters`) so foreign-key and many-to-many relationships link to canonical rows.
   - Each `database/query/<entity>.py` module implements `create_*`, `get_*`, and `<entity>_to_dict` functions that round-trip the exact dictionary shape produced by the PDF parsers.

3. **Shared Query Dispatcher (`src/lastarctoolkit/shared/database_query.py`)**
   - `query_elements()` and `get_element_query_registry()` back both the CLI (`lastarctoolkit query`) and FastAPI (`GET /v1/api/query` and `GET /v1/api/query/schema`).
   - Supported `ElementType` values: `monsters`, `races`, `classes`, `equipage`, `skills`, `technicks`, `magick`, `magick_schools`, `high_arcana`, `performances` (plus aliases in `_ELEMENT_TYPE_ALIASES`).
   - When adding or modifying filters/sort fields for an element type, update:
     1. `src/lastarctoolkit/database/query/<entity>.py`
     2. `src/lastarctoolkit/shared/database_query.py` (`get_element_query_registry`)
     3. `src/lastarctoolkit/cli/commands/query.py`
     4. `src/lastarctoolkit/web/backend/apis/compendium.py`
     5. `src/lastarctoolkit/web/frontend/src/lib/compendium/types.ts`

4. **Web Backend & Frontend (`src/lastarctoolkit/web/`)**
   - FastAPI (`web/backend/app.py`) mounts `/v1/api` routes first, then serves `src/lastarctoolkit/web/frontend/dist/` with SPA fallback to `index.html`. Unknown `/api/*` or `/v1/api/*` paths return 404; if `dist/` is absent, `/` returns a JSON health status.
   - Frontend uses Svelte 5 (runes mode forced in `vite.config.ts`), SvelteKit with `ssr = false` (`+layout.ts`) and `@sveltejs/adapter-static`, Tailwind CSS v4, DaisyUI v5, and `shadcn-svelte` (`maia` style, `@hugeicons/svelte`).

## Gotchas & Conventions

- **In-memory DB in tests**: `lastarctoolkit.database` holds a module-level `engine` and `SessionLocal`. Before invoking CLI commands, FastAPI `TestClient`, or `populate_database()` without an explicit session in tests, call `configure_database("sqlite://")` so tests use an in-memory SQLite database instead of mutating `./lastarctoolkit.db`.
- **`--path` vs DB query options**: In `lastarctoolkit query`, passing `--path/-p <pdf>` parses the PDF directly and rejects any DB filter, sort, or pagination flags.
- **Frontend import alias**: Use `#lib/...` (configured in `package.json` `imports` and `components.json`), not SvelteKit's default `$lib/...`.
