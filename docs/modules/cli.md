# Command Line Interface

The Command Line Interface (CLI) is built with Typer in [`src/lastarctoolkit/cli/`](../../src/lastarctoolkit/cli/__init__.py) with command modules under [`src/lastarctoolkit/cli/commands/`](../../src/lastarctoolkit/cli/commands/__init__.py).

## Entrypoint & Command Registration

- [`src/lastarctoolkit/cli/__init__.py`](../../src/lastarctoolkit/cli/__init__.py) — Root Typer application (`lastarctoolkit`), mounting `query`, `database`, and `web`.
- [`src/lastarctoolkit/cli/commands/__init__.py`](../../src/lastarctoolkit/cli/commands/__init__.py) — Exports `database_app`, `query_command`, and `web_app`.

## Query Command

Queries the database (or parses a PDF directly with `--path/-p`) by `ElementType` with optional search, field filters, sorting, pagination, and `--json` output. Supported element types:

- `monsters`
- `races`
- `classes`
- `equipage`
- `skills`
- `technicks`
- `magick`
- `magick_schools`
- `high_arcana`
- `performances`

Uses the shared query dispatcher to keep CLI and FastAPI query semantics aligned. See [Database Query Layer](../database/queries.md) and [Shared Module](./shared.md#query-dispatcher-and-constants).

- **Source Files**:
  - [`src/lastarctoolkit/cli/commands/query.py`](../../src/lastarctoolkit/cli/commands/query.py)
  - [`src/lastarctoolkit/shared/database_query.py`](../../src/lastarctoolkit/shared/database_query.py)
  - [`src/lastarctoolkit/shared/constants.py`](../../src/lastarctoolkit/shared/constants.py)

## Database Commands

Manages PDF ingestion and database schema lifecycle. See [Database Overview](../database/README.md) and [Data Extractors](./dataExtractors.md).

- **`database populate <path>`**: Runs [`pdfParserV1`](../../src/lastarctoolkit/dataExtractors/__init__.py) across all supported sections and persists them into the database via [`populate_database()`](../../src/lastarctoolkit/database/__init__.py).
- **`database reset [--yes]`**: Drops and recreates all tables via [`reset_database()`](../../src/lastarctoolkit/database/__init__.py).

- **Source Files**:
  - [`src/lastarctoolkit/cli/commands/database.py`](../../src/lastarctoolkit/cli/commands/database.py)
  - [`src/lastarctoolkit/database/__init__.py`](../../src/lastarctoolkit/database/__init__.py)

## Web Commands

Exposes `fastapi-cli` server commands configured with `app_host` / `app_port` defaults from settings, plus a frontend build helper. See [Web Module](./web.md).

- **`web dev`**: Run FastAPI development server with reload.
- **`web run`**: Run FastAPI production server.
- **`web build`**: Run `npm run build` in `src/lastarctoolkit/web/frontend/` to produce the static SPA bundle.

- **Source Files**:
  - [`src/lastarctoolkit/cli/commands/web.py`](../../src/lastarctoolkit/cli/commands/web.py)
  - [`src/lastarctoolkit/shared/settings.py`](../../src/lastarctoolkit/shared/settings.py)
