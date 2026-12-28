# Data Extractors

The data-extraction pipeline ([`src/lastarctoolkit/dataExtractors/`](../../src/lastarctoolkit/dataExtractors/__init__.py)) uses `pymupdf` via `pdfParserV1` to resolve chapter page ranges, strip purchaser watermarks/PII and page furniture with `sanitize()`, and delegate each chapter to a dedicated parser paired with label constants in `dataExtractors/labels/`.

Supported source layouts include the **Demo Version**, **Rules Cyclopedia**, and **Atlas & Gazetteer** supplement PDFs (resolving chapters from PDF bookmarks with an uppercase chapter-opener heading fallback).

## Pipeline Entrypoint & Shared Utilities

- [`src/lastarctoolkit/dataExtractors/__init__.py`](../../src/lastarctoolkit/dataExtractors/__init__.py) — `pdfParserV1`, TOC chapter resolution, and `sanitize()`.
- [`src/lastarctoolkit/shared/parser.py`](../../src/lastarctoolkit/shared/parser.py) — Shared line cleanup (`clean_lines`, `join_lines`) and parenthetical-aware comma splitting (`split_comma_values`).

## Supported Sections

| Method | Chapter Titles | Parser Source | Labels Source |
| --- | --- | --- | --- |
| `parseRaces()` | `Races` | [`raceParser.py`](../../src/lastarctoolkit/dataExtractors/parsers/raceParser.py) | [`race.py`](../../src/lastarctoolkit/dataExtractors/labels/race.py) |
| `parseClasses()` | `Base Classes` | [`classParser.py`](../../src/lastarctoolkit/dataExtractors/parsers/classParser.py) | [`class_.py`](../../src/lastarctoolkit/dataExtractors/labels/class_.py) |
| `parseSkills()` | `Skills` | [`skillParser.py`](../../src/lastarctoolkit/dataExtractors/parsers/skillParser.py) | [`skill.py`](../../src/lastarctoolkit/dataExtractors/labels/skill.py) |
| `parseTechnicks()` | `Technicks` | [`technickParser.py`](../../src/lastarctoolkit/dataExtractors/parsers/technickParser.py) | [`technick.py`](../../src/lastarctoolkit/dataExtractors/labels/technick.py) |
| `parseEquipage()` | `Equipage` | [`equipageParser.py`](../../src/lastarctoolkit/dataExtractors/parsers/equipageParser.py) | [`equipage.py`](../../src/lastarctoolkit/dataExtractors/labels/equipage.py) |
| `parseMagick()` | `Magick` | [`magickParser.py`](../../src/lastarctoolkit/dataExtractors/parsers/magickParser.py) | [`magick.py`](../../src/lastarctoolkit/dataExtractors/labels/magick.py) |
| `parsePerformances()` | `Performances` | [`performanceParser.py`](../../src/lastarctoolkit/dataExtractors/parsers/performanceParser.py) | [`performance.py`](../../src/lastarctoolkit/dataExtractors/labels/performance.py) |
| `parseMonsters()` | `Allies and Adversaries`, `NPC Codex`, `Bestiary` | [`monsterParser.py`](../../src/lastarctoolkit/dataExtractors/parsers/monsterParser.py) | [`monster.py`](../../src/lastarctoolkit/dataExtractors/labels/monster.py) |

## Parsers

- **[`monsterParser`](../../src/lastarctoolkit/dataExtractors/parsers/monsterParser.py)**: Extracts stat blocks (`header`, `defence`, `offence`, `statistics`, `abilities`), including:
  - Semicolon behaviors (`; Aggressive`), parenthetical behaviors (`(aggressive)`, `(territorial/ aggressive*)`), and bare trailing behaviors (`Dragon 12 Defensive`), normalized into `header["behavior"]`.
  - Trailing NPC zodiac parentheticals (e.g. `(Cancer)`, `(Ophiuchus*)`) stripped cleanly without corrupting `type` or `level`.
  - Multiclass NPC lines (`Class N/Class M/...`), preserving the normalized class breakdown in `header["type"]` and summing class levels into `header["level"]`.
  - Both `Init` and `Initiative` header labels mapped to `header["init"]`, and multi-page `(Continued)` legendary stat blocks merged into a single record.
- **[`skillParser`](../../src/lastarctoolkit/dataExtractors/parsers/skillParser.py)**, **[`technickParser`](../../src/lastarctoolkit/dataExtractors/parsers/technickParser.py)**, **[`magickParser`](../../src/lastarctoolkit/dataExtractors/parsers/magickParser.py)**, and **[`performanceParser`](../../src/lastarctoolkit/dataExtractors/parsers/performanceParser.py)**:
  - Drop bare/empty heading matches while preserving entries that carry real mechanical content (e.g. spells with `time`/`target`/`check`/`dc_effects`/`special`, performances with `check`/`dc_effects`/`special`, and skills with `actions`/`additional`/`time`/`retry`).
  - `technickParser` avoids splitting wrapped `Prerequisites:` continuation lines that match another technick's canonical name.
  - `magickParser` resets active spell capture on school heading transitions so intervening prose does not bleed across schools.
- **Database Reference Stubs** (see [Database Overview](../database/README.md) and [Book Models](../database/book-models.md)):
  - When persisting monsters, classes, races, or equipage that reference skills, technicks, spells, or performances not defined in the same source book, [`database/query/`](../database/queries.md#book-entity-queries) creates placeholder FK rows so relationships stay intact.
  - Default catalog queries (`get_skills`, `get_technicks`, `get_magicks`, `get_magick_schools`, `get_high_arcana`, `get_performances`) and `get_character_builder_options()` exclude these empty reference stubs (`include_stubs=False` by default) so Compendium, CLI, and character-builder results only surface real entries.
