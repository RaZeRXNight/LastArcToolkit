# Encounter Builder

## Web Interface

- Split-pane tactical builder and live tracker inspired by AideDD and Redcap.press.
- **Builder Mode**: Filterable Bestiary browser (`cr`, `monster_type`, `size`, `alignment`, `level`, `source_id`), party configuration (`player_count`, `player_levels` or linked campaign party), monster quantity steppers, and real-time Last Arc difficulty & XP gauge.
- **Tracker Mode**: Initiative-sorted turn order, round/turn progression, HP & MP adjustment controls, condition tags, and inline monster statblock drawer.

## Backend Logic

- Query and balance calculation helpers live in `src/lastarctoolkit/database/query/encounter.py` (`calculate_encounter_difficulty`, `create_encounter`, `get_encounter_by_id`, `list_encounters`, `update_encounter`, `delete_encounter`, `set_encounter_monsters`, `upsert_encounter_monster`, `get_or_create_encounter_state`, `initialize_encounter_state_from_roster`, `update_encounter_state`, `encounter_to_dict`).
- **Last Arc Balance Rules**:
  - `base_apl = avg(player_levels)`; `effective_apl = base_apl + (player_count - 4)`.
  - `encounter_score = sum(monster_cr * count) / 3`.
  - Balanced when `encounter_score <= effective_apl + 3` and no enemy level exceeds `effective_apl + 5`.
  - A parseable explicit XP value in a monster statblock takes precedence over CR-based XP; the `CR * 200` formula and fractional-CR table (`1/8 -> 25`, `1/4 -> 50`, `1/3 -> 65`, `1/2 -> 100`) apply only when the calculator cannot parse an explicit XP value.
  - Party resolution: difficulty calculation uses the encounter's stored `player_count` and `player_levels`, while starting the live combat tracker (`include_campaign_characters=True`) prioritizes active characters from linked campaigns before falling back to the encounter's explicit `player_count` and `player_levels` (seeding unlinked encounters with the creator's characters first).

### API

`src/lastarctoolkit/web/backend/apis/encounters.py` (prefix `/v1/api/encounters`)

- `GET /v1/api/encounters/monsters` — Query bestiary monsters with `id` and `source_id` for the builder.
- `POST /v1/api/encounters/calculate` — Stateless difficulty & XP calculation for any party and monster list.
- `GET /v1/api/encounters` — List encounters (filterable by `campaign_id`).
- `POST /v1/api/encounters` — Create an encounter, monster roster, and initial state.
- `GET /v1/api/encounters/{encounter_id}` — Fetch encounter, monster statblocks, difficulty breakdown, and state.
- `PUT /v1/api/encounters/{encounter_id}` — Update encounter metadata, party levels, and monster counts.
- `DELETE /v1/api/encounters/{encounter_id}` — Delete an encounter.
- `POST /v1/api/encounters/{encounter_id}/state/start` — Build combatant instances from roster and start tracker.
- `PUT /v1/api/encounters/{encounter_id}/state` — Update round, turn, HP/MP, conditions, and combat log.

### Models

`src/lastarctoolkit/database/models/web_models/encounters.py`

- **`Encounter` (`encounters`)**: `id (UUID PK)`, `creator_id (FK -> users.id, nullable)`, `name`, `summary`, `player_count`, `player_levels (JSON)`, `created_at`, `updated_at`.
- **`EncounterMonster` (`encounter_monsters`)**: `(encounter_id, monster_id) PK`, `creator_id (FK -> users.id, nullable)`, `count`, `custom_name`, `notes`, `created_at`, `updated_at`.
- **`EncounterState` (`encounter_states`)**: `encounter_id (UUID PK, FK -> encounters.id)`, `status`, `round_number`, `active_turn_index`, `combatants (JSON)`, `log (JSON)`, `created_at`, `updated_at`.

### Encounter State

- 1:1 record (`encounter_states`) tracking live combat progress (`building | active | paused | completed`).
- Expands `EncounterMonster` counts into individual numbered combatants (`monster-<id>-<index>`) alongside active campaign characters (`character-<uuid>`), storing `initiative`, `hp_current`, `hp_max`, `mp_current`, `mp_max`, `defences`, `conditions`, `notes`, and `is_defeated`.
