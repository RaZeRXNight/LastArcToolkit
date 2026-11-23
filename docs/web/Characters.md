# Characters

## Web Interface

- Lightweight character roster manager allowing users to create, edit, and delete characters (`name`, `level`, `race`, `class`, `max_hp`, `max_mp`, `init_bonus`).
- Characters can be assigned to campaigns and toggled active/inactive for encounter scaling and combat tracking.

## Backend Logic

- Query helpers live in `src/lastarctoolkit/database/query/character.py` (`create_character`, `get_character_by_id`, `get_user_characters`, `update_character`, `delete_character`, `character_to_dict`).

### API

`src/lastarctoolkit/web/backend/apis/characters.py` (prefix `/v1/api/characters`)

- `GET /v1/api/characters` — List authenticated user's characters.
- `POST /v1/api/characters` — Create a character.
- `GET /v1/api/characters/{character_id}` — Get character details.
- `PATCH /v1/api/characters/{character_id}` — Update character stats or metadata.
- `DELETE /v1/api/characters/{character_id}` — Delete a character.

### Models

`src/lastarctoolkit/database/models/web_models/characters.py`

- **`Character` (`characters`)**: `id (UUID PK)`, `user_id (FK -> users.id)`, `name`, `level`, `race_id (FK -> races.id, nullable)`, `class_id (FK -> base_classes.id, nullable)`, `max_hp`, `max_mp`, `init_bonus`, `data (JSON)`, `created_at`, `updated_at`.

### Encounter State

- When an encounter linked to a campaign starts combat (`initialize_encounter_state_from_roster`), each active `Character` in the campaign is added to `EncounterState.combatants` with `instance_id: "character-<uuid>"`, `level`, `hp_current`/`hp_max`, `mp_current`/`mp_max`, and rolled or passive `initiative`.
