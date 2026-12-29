# Shared Module

Stub reference mapping shared domain logic, configuration, and utilities in [`src/lastarctoolkit/shared/`](../../src/lastarctoolkit/shared/__init__.py) reused across the CLI, data extractors, database layer, and web backend.

## Configuration and Settings

Typed `pydantic-settings` configuration sourced from environment variables and `.env` (server host/port, debug/OpenAPI toggles, `LASTARC_DATABASE_URL`, and SQLAlchemy pool settings).

- **Source**: [`src/lastarctoolkit/shared/settings.py`](../../src/lastarctoolkit/shared/settings.py)
- **Used By**: [Database Overview](../database/README.md), [CLI Module](./cli.md), [Web Module](./web.md)

## Query Dispatcher and Constants

Canonical `ElementType` definitions, aliases, allowed filter/sort field registries, strict pagination bounds (`MIN_QUERY_LIMIT = 1`, `DEFAULT_QUERY_LIMIT = 10`, `MAX_QUERY_LIMIT = 15`), and unified `query_elements()` routing for both database and direct-PDF queries.

- **Source**:
  - [`src/lastarctoolkit/shared/constants.py`](../../src/lastarctoolkit/shared/constants.py)
  - [`src/lastarctoolkit/shared/database_query.py`](../../src/lastarctoolkit/shared/database_query.py)
- **Used By**: [Database Query Layer](../database/queries.md), [CLI Module](./cli.md), [Compendium](../web/Compendium.md)

## Parser Utilities

Text normalization, line cleanup, and parenthetical/bracket-aware comma splitting shared across PDF chapter parsers.

- **Source**: [`src/lastarctoolkit/shared/parser.py`](../../src/lastarctoolkit/shared/parser.py)
- **Used By**: [Data Extractors Module](./dataExtractors.md)

## Character Rules and Effects Engine

Last Arc character creation, progression (Levels 1–20), derived statistic formulas (HP, MP, defences, Break Threshold, initiative die, skills, oversized `15+ Str` weapon/shield handedness, shield sizing/bulk/blocking), and two-layer Technick/Talent effect evaluation (explicit rule registry + keyword pattern extractor).

- **Source**:
  - [`src/lastarctoolkit/shared/character_logic.py`](../../src/lastarctoolkit/shared/character_logic.py)
  - [`src/lastarctoolkit/shared/effects_engine.py`](../../src/lastarctoolkit/shared/effects_engine.py)
- **Used By**: [Characters](../web/Characters.md), [Database Queries](../database/queries.md#web-entity-queries)

## Encounter Rules and Initiative

Last Arc encounter balance math (`effective_apl`, `encounter_score`), CR-to-XP progression tables, and lowest-die initiative resolution (`d4` fastest through `d12` slowest, tie-broken by `agi`).

- **Source**: [`src/lastarctoolkit/shared/encounter_logic.py`](../../src/lastarctoolkit/shared/encounter_logic.py)
- **Used By**: [Encounter Builder](../web/EncounterBuilder.md), [Database Queries](../database/queries.md#web-entity-queries)

## High Arcana Compatibility

Rule evaluation determining whether a High Arcana modifier can apply to a given Magick spell based on range, area, target, damage dice, and scaling duration text.

- **Source**: [`src/lastarctoolkit/shared/high_arcana_logic.py`](../../src/lastarctoolkit/shared/high_arcana_logic.py)
- **Used By**: [Compendium](../web/Compendium.md), [Database Queries](../database/queries.md#compendium-detail-and-cross-reference-queries)

## Package Entrypoint

- **Source**: [`src/lastarctoolkit/shared/__init__.py`](../../src/lastarctoolkit/shared/__init__.py)
