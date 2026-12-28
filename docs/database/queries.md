# Database Query & Persistence Layer

Stub reference linking query, persistence, and serialization modules in [`src/lastarctoolkit/database/query/`](../../src/lastarctoolkit/database/query/__init__.py) and the shared query dispatcher in [`src/lastarctoolkit/shared/database_query.py`](../../src/lastarctoolkit/shared/database_query.py).

## Shared Query Dispatcher

Provides unified validation, pagination (`MIN_QUERY_LIMIT = 1`, `DEFAULT_QUERY_LIMIT = 10`, `MAX_QUERY_LIMIT = 15`), sorting, filtering, and element-type routing for both the CLI ([`cli/commands/query.py`](../../src/lastarctoolkit/cli/commands/query.py)) and REST API ([`web/backend/apis/compendium.py`](../../src/lastarctoolkit/web/backend/apis/compendium.py)).

- [`src/lastarctoolkit/shared/database_query.py`](../../src/lastarctoolkit/shared/database_query.py) — `query_elements`, `get_element_query_registry`, `get_element_query_spec`, `resolve_element_type`, `resolve_pagination`, `resolve_uuid`.
- [`src/lastarctoolkit/shared/constants.py`](../../src/lastarctoolkit/shared/constants.py) — `ElementType`, `ELEMENT_TYPE_ALIASES`, `ELEMENT_ALLOWED_FILTERS`, `ELEMENT_SORT_FIELDS`.

## Book Entity Queries

Each book query module provides `create_*`, `get_*`, and `<entity>_to_dict` helpers that round-trip the dictionary shapes produced by the PDF extractors. Default catalog queries exclude empty placeholder reference stubs (`include_stubs=False`). See [Book Models](./book-models.md).

| Domain | Query Module | Primary Entities |
| --- | --- | --- |
| Package Exports | [`query/__init__.py`](../../src/lastarctoolkit/database/query/__init__.py) | Public query re-exports |
| Books | [`query/book.py`](../../src/lastarctoolkit/database/query/book.py) | `Book` |
| Races | [`query/race.py`](../../src/lastarctoolkit/database/query/race.py) | `Race`, `RacialTrait` |
| Classes | [`query/class_.py`](../../src/lastarctoolkit/database/query/class_.py) | `BaseClass`, `ClassLevelPerk`, `ClassSkill`, `ClassTalentTree`, `ClassTalent`, `ClassTechnick` |
| Monsters | [`query/monster.py`](../../src/lastarctoolkit/database/query/monster.py) | `Monster`, `Ability`, `Behavior`, `MonsterSkill` |
| Skills | [`query/skill.py`](../../src/lastarctoolkit/database/query/skill.py) | `Skill`, `SkillAction` |
| Technicks | [`query/technick.py`](../../src/lastarctoolkit/database/query/technick.py) | `Technick` |
| Magick | [`query/magick.py`](../../src/lastarctoolkit/database/query/magick.py) | `Magick`, `MagickSchool`, `MagickDCEffect`, `HighArcana` |
| Performances | [`query/performance.py`](../../src/lastarctoolkit/database/query/performance.py) | `Performance`, `PerformanceDCEffect` |
| Equipage | [`query/equipage.py`](../../src/lastarctoolkit/database/query/equipage.py) | `Equipage`, `MagickEquipage` |

## Compendium Detail and Cross-Reference Queries

- [`src/lastarctoolkit/database/query/compendium_item.py`](../../src/lastarctoolkit/database/query/compendium_item.py) — Single-entry slug/ID lookup (`get_compendium_item_detail`), related item resolution, and High Arcana spell compatibility payloads (`get_high_arcana_compatibility_payload`). See [Compendium](../web/Compendium.md).

## Web Entity Queries

CRUD, permission checks, and serialization helpers for web application models. See [Web Models](./web-models.md).

| System | Query Module | Key Helpers |
| --- | --- | --- |
| Auth | [`query/auth.py`](../../src/lastarctoolkit/database/query/auth.py) | `create_user_with_password`, `authenticate_user`, `create_auth_session`, `get_session_by_token`, `revoke_auth_session`, `create_verification_token`, `consume_verification_token` |
| Campaigns | [`query/campaign.py`](../../src/lastarctoolkit/database/query/campaign.py) | `create_campaign`, `list_campaigns`, `set_campaign_sources`, `upsert_campaign_character`, `attach_campaign_encounter`, `user_can_view_campaign`, `user_can_edit_campaign` |
| Characters | [`query/character.py`](../../src/lastarctoolkit/database/query/character.py) | `create_character`, `update_character`, `delete_character`, `get_user_characters`, `get_campaign_characters`, `get_character_builder_options`, `clear_character_builder_options_cache` |
| Encounters | [`query/encounter.py`](../../src/lastarctoolkit/database/query/encounter.py) | `create_encounter`, `update_encounter`, `set_encounter_monsters`, `get_or_create_encounter_state`, `initialize_encounter_state_from_roster`, `update_encounter_state` (optimistic `revision` locking) |
