# Encounter Builder

## Web Interface

- Split-pane tactical builder and live tracker inspired by AideDD and Redcap.press.
- **Builder Mode**: Filterable Bestiary browser (`cr`, `monster_type`, `size`, `alignment`, `level`, `source_id`), party configuration (`player_count`, `player_levels` or linked campaign party), monster quantity steppers, confirmation dialogs for deleting encounters or removing roster entries, and real-time Last Arc difficulty & XP gauge.
- **Tracker Mode**: Initiative-sorted turn order, round/turn progression, HP & MP adjustment controls, condition tags, weapon range reference popover (`Ranges`), inline monster statblock drawer (with ranged/thrown attack range bands), and confirmation dialogs for removing combatants or resetting the tracker roster.

### Frontend Source Files

- [`src/lastarctoolkit/web/frontend/src/routes/encounters/+page.svelte`](../../src/lastarctoolkit/web/frontend/src/routes/encounters/+page.svelte)
- [`src/lastarctoolkit/web/frontend/src/routes/encounters/+page.ts`](../../src/lastarctoolkit/web/frontend/src/routes/encounters/+page.ts)
- [`src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterBuilderPage.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterBuilderPage.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterBestiaryBrowser.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterBestiaryBrowser.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterDetails.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterDetails.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterDifficultyBanner.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterDifficultyBanner.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterRosterPanel.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterRosterPanel.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterTracker.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterTracker.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/encounters/tracker/CombatantCard.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/encounters/tracker/CombatantCard.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/encounters/calculator.ts`](../../src/lastarctoolkit/web/frontend/src/lib/encounters/calculator.ts)
- [`src/lastarctoolkit/web/frontend/src/lib/encounters/types.ts`](../../src/lastarctoolkit/web/frontend/src/lib/encounters/types.ts)
- [`src/lastarctoolkit/web/frontend/src/lib/shared/weaponRanges.ts`](../../src/lastarctoolkit/web/frontend/src/lib/shared/weaponRanges.ts)
- [`src/lastarctoolkit/web/frontend/src/lib/shared/WeaponRangeDisplay.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/shared/WeaponRangeDisplay.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/shared/WeaponRangeReferenceTable.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/shared/WeaponRangeReferenceTable.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/shared/ConfirmActionDialog.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/shared/ConfirmActionDialog.svelte)

## Backend Logic

- Shared balance, CR/XP, and initiative rules live in [`src/lastarctoolkit/shared/encounter_logic.py`](../../src/lastarctoolkit/shared/encounter_logic.py).
- Query and persistence helpers live in [`src/lastarctoolkit/database/query/encounter.py`](../../src/lastarctoolkit/database/query/encounter.py) (`create_encounter`, `get_encounter_by_id`, `list_encounters`, `update_encounter`, `delete_encounter`, `set_encounter_monsters`, `upsert_encounter_monster`, `get_or_create_encounter_state`, `initialize_encounter_state_from_roster`, `update_encounter_state`, `encounter_to_dict`).
- **Last Arc Balance Rules**:
  - `base_apl = avg(player_levels)`; `effective_apl = base_apl + (player_count - 4)`.
  - `encounter_score = sum(monster_cr * count) / 3`.
  - Balanced when `encounter_score <= effective_apl + 3` and no enemy level exceeds `effective_apl + 5`.
  - A parseable explicit XP value in a monster statblock takes precedence over CR-based XP; the `CR * 200` formula and fractional-CR table (`1/8 -> 25`, `1/4 -> 50`, `1/3 -> 65`, `1/2 -> 100`) apply only when the calculator cannot parse an explicit XP value.
  - Party resolution: difficulty calculation uses the encounter's stored `player_count` and `player_levels`, while starting the live combat tracker (`include_campaign_characters=True`) prioritizes active characters from linked campaigns before falling back to the encounter's explicit `player_count` and `player_levels` (seeding unlinked encounters with the creator's characters first).

### API

[`src/lastarctoolkit/web/backend/apis/encounters.py`](../../src/lastarctoolkit/web/backend/apis/encounters.py) (prefix `/v1/api/encounters`)

- `GET /v1/api/encounters/monsters` — Query bestiary monsters with `id` and `source_id` for the builder.
- `POST /v1/api/encounters/calculate` — Stateless difficulty & XP calculation for any party and monster list.
- `GET /v1/api/encounters` — List encounters (filterable by `campaign_id`).
- `POST /v1/api/encounters` — Create an encounter, monster roster, and initial state.
- `GET /v1/api/encounters/{encounter_id}` — Fetch encounter, monster statblocks, difficulty breakdown, and state.
- `PUT /v1/api/encounters/{encounter_id}` — Update encounter metadata, party levels, and monster counts.
- `DELETE /v1/api/encounters/{encounter_id}` — Delete an encounter.
- `GET /v1/api/encounters/{encounter_id}/state` — Fetch live combat tracker state.
- `POST /v1/api/encounters/{encounter_id}/state/start` — Build combatant instances from roster and start tracker.
- `PUT /v1/api/encounters/{encounter_id}/state` — Update round, turn, HP/MP, conditions, and combat log (optimistic `revision` concurrency check returning HTTP 409 on conflict).

### Encounter State

- 1:1 record (`encounter_states`) tracking live combat progress (`building | active | paused | completed`) with an optimistic `revision` counter.
- Expands `EncounterMonster` counts into individual numbered combatants (`monster-<id>-<index>`) alongside active campaign characters (`character-<uuid>`), storing `initiative`, `hp_current`, `hp_max`, `mp_current`, `mp_max`, `defences`, `conditions`, `notes`, and `is_defeated`.

## Database Dependencies

Encounter tables (`encounters`, `encounter_monsters`, `encounter_states`) and bestiary links are documented in the dedicated database docs:

- Schema: [Web Models — Encounters](../database/web-models.md#encounters) | [Book Models — Monsters](../database/book-models.md#monsters)
- Queries: [Database Query Layer — Web Entity Queries](../database/queries.md#web-entity-queries)
