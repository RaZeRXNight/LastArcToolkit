# Book Models

This document defines the relational schema implemented in [`src/lastarctoolkit/database/models/book_models/`](../../src/lastarctoolkit/database/models/book_models/__init__.py). It describes canonical parsed game data extracted from rulebook PDFs; see [Web Models](./web-models.md) for user, campaign, character, and encounter tables, and [Database Overview](./README.md) for engine/session configuration.

## Conventions

- Table and column names use lowercase `snake_case` and plural table names.
- Every extracted record belongs to a source book through `source_id -> books.uuid`. A name is unique **within its source book**, not globally.
- Entity tables use an integer `id` primary key unless noted otherwise.
- Association tables use the related IDs as a composite primary key. When an association has its own data (for example, a monster's skill modifier), it is a mapped association entity.
- Preserve rule text as `TEXT`. Values that may include dice notation, fractions, signs, or annotations remain text rather than becoming numbers.
- Use `JSON` only for variable-shaped source data that has no stable relational form. Prefer a child table for repeatable, queryable values.
- Content foreign keys use `ON DELETE CASCADE`; `books` is the import boundary.

## Shared Tables

### `books`

- **Model**: [`books.py`](../../src/lastarctoolkit/database/models/book_models/books.py) (`Book`)
- **Queries**: [`query/book.py`](../../src/lastarctoolkit/database/query/book.py)

The PDF or other source from which data was extracted.

| Column | Type | Notes |
| --- | --- | --- |
| `uuid` | UUID, PK | Generated when the book is imported. |
| `name` | `VARCHAR(255)` | Display/source name; indexed. |
| `created_at` | timezone-aware datetime | Import creation timestamp. |
| `last_updated` | timezone-aware datetime | Updated when the import changes. |

Every content table below includes an indexed `source_id UUID NOT NULL` foreign key to `books.uuid`, unless it is purely an association table.

### Reusable Rule Structures

| Table | Model Source | Columns beyond keys | Parent |
| --- | --- | --- | --- |
| `magick_dc_effects` | [`magick.py`](../../src/lastarctoolkit/database/models/book_models/magick.py) | `dc INTEGER`, `description TEXT`, `sort_order INTEGER` | `magicks` |
| `performance_dc_effects` | [`performances.py`](../../src/lastarctoolkit/database/models/book_models/performances.py) | `dc INTEGER`, `description TEXT`, `sort_order INTEGER` | `performances` |
| `skill_actions` | [`skills.py`](../../src/lastarctoolkit/database/models/book_models/skills.py) | `name`, `trained_only BOOLEAN`, `description TEXT`, `sort_order INTEGER` | `skills` |

Each child has an integer `id` primary key and a required foreign key to its parent. `UNIQUE(parent_id, sort_order)` preserves source ordering.

## Races

- **Models**: [`races.py`](../../src/lastarctoolkit/database/models/book_models/races.py) (`Race`, `RacialTrait`)
- **Queries**: [`query/race.py`](../../src/lastarctoolkit/database/query/race.py)

### `races`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | integer, PK | |
| `source_id` | UUID, FK | |
| `name` | `VARCHAR(255)` | Required; unique with `source_id`. |
| `metadata` | JSON | Labelled race metadata, such as attribute adjustments. |

### `racial_traits`

Named traits belonging to a race, including source-defined entries such as known languages.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | integer, PK | |
| `race_id` | integer, FK | Required; cascade delete. |
| `name` | `VARCHAR(255)` | |
| `description` | TEXT | |
| `sort_order` | integer | Preserves printed order. |

Constraint: `UNIQUE(race_id, name)`.

## Classes

- **Models**: [`classes.py`](../../src/lastarctoolkit/database/models/book_models/classes.py) (`BaseClass`, `ClassLevelPerk`, `ClassSkill`, `ClassTalentTree`, `ClassTalent`, `ClassTechnick`)
- **Queries**: [`query/class_.py`](../../src/lastarctoolkit/database/query/class_.py)

### `base_classes`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | integer, PK | |
| `source_id` | UUID, FK | |
| `name` | `VARCHAR(255)` | Required; unique with `source_id`. |
| `description` | TEXT | |
| `hit_points` | TEXT | Source progression prose. |
| `mana_points` | TEXT | Source progression prose. |
| `defence_bonuses` | TEXT | |
| `initiative` | TEXT | |
| `starting_gold` | TEXT | |

### `class_level_perks`

The features gained at one class level.

| Column | Type | Notes |
| --- | --- | --- |
| `class_id` | integer, FK | Composite PK with `level`. |
| `level` | small integer | Levels 1–20 in the current source. |
| `features` | JSON | Ordered list of printed feature names. |

### `class_skills`

| Column | Type | Notes |
| --- | --- | --- |
| `class_id` | integer, FK | Composite PK with `skill_id`. |
| `skill_id` | integer, FK | References `skills.id`. |
| `trained` | TEXT | The class's training/proficiency rule. |

`trained` belongs on this association because the parser emits it with the class skill section, rather than as a property of a skill.

### Class Talents and Technicks

- `class_talent_trees`: `id`, `class_id`, `name`, `description`, `sort_order`; unique on `(class_id, name)`.
- `class_talents`: `id`, `tree_id`, `name`, `description`, `prerequisites JSON`, `sort_order`; unique on `(tree_id, name)`.
- `class_technicks`: `class_id`, `technick_id`, `grant_type`, `sort_order`. Composite key: `(class_id, technick_id, grant_type)`. `grant_type` is `starting` or `bonus`.

## Monsters

- **Models**: [`monsters.py`](../../src/lastarctoolkit/database/models/book_models/monsters.py) (`Monster`, `Ability`, `Behavior`), [`skills.py`](../../src/lastarctoolkit/database/models/book_models/skills.py) (`MonsterSkill`)
- **Queries**: [`query/monster.py`](../../src/lastarctoolkit/database/query/monster.py)

### `monsters`

| Group | Columns |
| --- | --- |
| Identity | `id`, `source_id`, `name` (unique with `source_id`) |
| Header | `cr`, `xp`, `hp`, `mp`, `init`, `speed`, `senses`, `alignment`, `size`, `type`, `level`, `description` |
| Defence | `ref`, `fort`, `will`, `dr`, `immunities JSON`, `weaknesses JSON`, `defence_data JSON` |
| Offence | `attacks JSON`, `space`, `reach`, `offence_data JSON` |
| Statistics | `attributes JSON` |

`defence_data` and `offence_data` retain unrecognised labels from variable source layouts; they should not duplicate named columns.

### `abilities` and `behaviors`

Reusable named rule text. Both have `id`, `source_id`, `name`, and `description`, with `UNIQUE(source_id, name)`.

- `monster_abilities`: composite key `(monster_id, ability_id)`.
- `monster_behaviors`: composite key `(monster_id, behavior_id)`.

### Monster Links

- `monster_skills`: `(monster_id, skill_id)` composite PK, `source_id`, and `modifier TEXT`. The modifier varies per monster.
- `monster_technicks`: composite key `(monster_id, technick_id)`.
- `monster_magicks`: composite key `(monster_id, magick_id)`.
- `monster_performances`: composite key `(monster_id, performance_id)`.

## Skills

- **Models**: [`skills.py`](../../src/lastarctoolkit/database/models/book_models/skills.py) (`Skill`, `SkillAction`, `MonsterSkill`)
- **Queries**: [`query/skill.py`](../../src/lastarctoolkit/database/query/skill.py)

### `skills`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | integer, PK | |
| `source_id` | UUID, FK | |
| `name` | `VARCHAR(255)` | Unique with `source_id`. |
| `attribute` | `VARCHAR(64)` | Governing attribute. |
| `trained_only` | boolean | |
| `armour_check_penalty` | boolean | |
| `description` | TEXT | |
| `additional` | TEXT | Additional/source notes. |
| `time` | TEXT | |
| `retry` | TEXT | |

`skill_actions` is defined in [Reusable Rule Structures](#reusable-rule-structures).

## Technicks

- **Models**: [`technicks.py`](../../src/lastarctoolkit/database/models/book_models/technicks.py) (`Technick`)
- **Queries**: [`query/technick.py`](../../src/lastarctoolkit/database/query/technick.py)

### `technicks`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | integer, PK | |
| `source_id` | UUID, FK | |
| `name` | `VARCHAR(255)` | Unique with `source_id`. |
| `description` | TEXT | |
| `prerequisites` | JSON | Ordered source list until prerequisites have stable semantics. |
| `special` | TEXT | |

Technicks may be granted by a race, class, or monster:

- `racial_technicks`: composite key `(race_id, technick_id)`.
- `class_technicks`: described in [Classes](#classes) because it records grant type/order.
- `monster_technicks`: described in [Monsters](#monsters).

## Magick

- **Models**: [`magick.py`](../../src/lastarctoolkit/database/models/book_models/magick.py) (`MagickSchool`, `Magick`, `MagickDCEffect`, `HighArcana`)
- **Queries**: [`query/magick.py`](../../src/lastarctoolkit/database/query/magick.py)

### `magick_schools`

`id`, `source_id`, `name`, and `description`; unique on `(source_id, name)`.

### `magicks`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | integer, PK | |
| `source_id` | UUID, FK | |
| `school_id` | integer, FK | References `magick_schools.id`; nullable only for source exceptions. |
| `name` | `VARCHAR(255)` | Unique with `source_id`. |
| `mp_cost` | integer | |
| `description` | TEXT | |
| `time` | TEXT | |
| `target` | TEXT | |
| `check` | TEXT | |
| `special` | TEXT | |

`magick_dc_effects` stores DC outcomes. `high_arcana` uses `id`, `source_id`, `name`, and `description`, with `UNIQUE(source_id, name)`.

## Performances

- **Models**: [`performances.py`](../../src/lastarctoolkit/database/models/book_models/performances.py) (`Performance`, `PerformanceDCEffect`)
- **Queries**: [`query/performance.py`](../../src/lastarctoolkit/database/query/performance.py)

### `performances`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | integer, PK | |
| `source_id` | UUID, FK | |
| `name` | `VARCHAR(255)` | Unique with `source_id`. |
| `description` | TEXT | |
| `check` | TEXT | |
| `special` | TEXT | |

`performance_dc_effects` holds DC outcomes. Monsters use `monster_performances` to reference available performances.

## Equipage

- **Models**: [`equipage.py`](../../src/lastarctoolkit/database/models/book_models/equipage.py) (`Equipage`, `MagickEquipage`)
- **Queries**: [`query/equipage.py`](../../src/lastarctoolkit/database/query/equipage.py)

### `equipage`

All equipment is one table because the parser produces a shared item identity plus category-specific statistics. Store common fields as columns and the category-dependent remainder in `properties`.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | integer, PK | |
| `source_id` | UUID, FK | |
| `name` | `VARCHAR(255)` | Unique with `(source_id, category, name)`. |
| `category` | `VARCHAR(64)` | Parser table/category name; indexed. |
| `cost` | TEXT | Preserves source formatting. |
| `availability` | `VARCHAR(64)` | Nullable; not every category has it. |
| `description` | TEXT | Nullable. |
| `crafting` | TEXT | Nullable. |
| `cursed_item` | TEXT | Nullable. |
| `bulk` | TEXT | Nullable. |
| `properties` | JSON | Category fields such as damage, size, slot, poison type, gather, or craft. |

### `magick_equipage`

Links an item to magick when it grants, stores, modifies, or otherwise references a spell. Composite key: `(equipage_id, magick_id)`. Includes nullable `relationship_type VARCHAR(64)` and `description TEXT` for source wording.

## Relationship Overview

```text
books
 ├─ races ── racial_traits
 ├─ base_classes ── class_level_perks / class_talent_trees ── class_talents
 ├─ skills ── skill_actions
 ├─ technicks
 ├─ magick_schools ── magicks ── magick_dc_effects
 ├─ performances ── performance_dc_effects
 ├─ equipage
 └─ monsters ── abilities / behaviors / monster_skills

races, base_classes, and monsters ──< technicks
monsters ──< magicks and performances
equipage ──< magicks
base_classes ──< skills
```

The `──<` lines are many-to-many relationships implemented by the association tables named in each section.
