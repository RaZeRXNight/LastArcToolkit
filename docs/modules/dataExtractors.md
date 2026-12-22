# Data Extractors

The data-extraction pipeline (`src/lastarctoolkit/dataExtractors/`) uses `pymupdf` via `pdfParserV1` to resolve chapter page ranges, strip purchaser watermarks/PII and page furniture with `sanitize()`, and delegate each chapter to a dedicated parser paired with label constants in `dataExtractors/labels/`.

Supported source layouts include the **Demo Version**, **Rules Cyclopedia**, and **Atlas & Gazetteer** supplement PDFs (resolving chapters from PDF bookmarks with an uppercase chapter-opener heading fallback).

## Supported Sections

| Method | Chapter Titles | Parser |
| --- | --- | --- |
| `parseRaces()` | `Races` | `raceParser` |
| `parseClasses()` | `Base Classes` | `classParser` |
| `parseSkills()` | `Skills` | `skillParser` |
| `parseTechnicks()` | `Technicks` | `technickParser` |
| `parseEquipage()` | `Equipage` | `equipageParser` |
| `parseMagick()` | `Magick` | `magickParser` |
| `parsePerformances()` | `Performances` | `performanceParser` |
| `parseMonsters()` | `Allies and Adversaries`, `NPC Codex`, `Bestiary` | `monsterParser` |

## Parsers

- **`monsterParser`**: Extracts stat blocks (`header`, `defence`, `offence`, `statistics`, `abilities`), including:
  - Semicolon behaviors (`; Aggressive`), parenthetical behaviors (`(aggressive)`, `(territorial/ aggressive*)`), and bare trailing behaviors (`Dragon 12 Defensive`), normalized into `header["behavior"]`.
  - Trailing NPC zodiac parentheticals (e.g. `(Cancer)`, `(Ophiuchus*)`) stripped cleanly without corrupting `type` or `level`.
  - Multiclass NPC lines (`Class N/Class M/...`), preserving the normalized class breakdown in `header["type"]` and summing class levels into `header["level"]`.
  - Both `Init` and `Initiative` header labels mapped to `header["init"]`, and multi-page `(Continued)` legendary stat blocks merged into a single record.
- **`skillParser`**, **`technickParser`**, **`magickParser`**, and **`performanceParser`**:
  - Drop bare/empty heading matches while preserving entries that carry real mechanical content (e.g. spells with `time`/`target`/`check`/`dc_effects`/`special`, performances with `check`/`dc_effects`/`special`, and skills with `actions`/`additional`/`time`/`retry`).
  - `technickParser` avoids splitting wrapped `Prerequisites:` continuation lines that match another technick's canonical name.
  - `magickParser` resets active spell capture on school heading transitions so intervening prose does not bleed across schools.
- **Database Reference Stubs**:
  - When persisting monsters, classes, races, or equipage that reference skills, technicks, spells, or performances not defined in the same source book, `database/query/*` creates placeholder FK rows so relationships stay intact.
  - Default catalog queries (`get_skills`, `get_technicks`, `get_magicks`, `get_magick_schools`, `get_high_arcana`, `get_performances`) and `get_character_builder_options()` exclude these empty reference stubs (`include_stubs=False` by default) so Compendium, CLI, and character-builder results only surface real entries.
