# Characters

## Web Interface

- **Characters Directory (`/characters`)**: Searchable and filterable character roster displaying each hero's race, base class, level, ethos, core attributes (`STR`, `VIT`, `AGI`, `INT`, `MND`, `CHR`), vitals (`HP`, `MP`), defences (`Ref`, `Fort`, `Will`), Break Threshold, Initiative Die, and linked campaigns.
- **Guided 10-Step Character Builder (`/characters/builder`)**: Step-by-step character creator and editor (`?id=<character_id>&campaign_id=<campaign_id>`) implementing the Last Arc core rulebook walkthrough for Levels 1–20:
  1. **Generate Attributes**: Standard Array (`16, 14, 12, 10, 10, 8`), 35-Point Buy (starting at `7`, costs up to `18`), or Balanced `2d6` Pair Rolling (`b + 6` and `19 - b` repeated 3 times).
  2. **Select Your Race**: Playable races with fixed or flexible (`+2 Any`) attribute adjustments, racial attribute caps, size, speed, known languages, and racial traits (including Half-Elven `Elven Heritage` defence choice).
  3. **Choose Your Class**: Base classes (`Bard`, `Initiate`, `Mage`, `Ranger`, `Rogue`, `Warrior`) with HP/MP scaling, defence bonuses, initiative die, starting gold, class skills, starting technicks, and talent trees.
  4. **Assign Attributes**: Allocate generated scores to the 6 attributes plus permanent `+1 / +1` milestone increases at levels 4, 8, 12, 16, and 20 (capped at racial maximums).
  5. **Calculate Character Statistics**: Automatic calculation of Hit Points, Mana Points, Reflex/Fortitude/Will Defences, Break Threshold, Movement Speed, Initiative Die, Second Wind, and daily Hero Points.
  6. **Select Skills**: Train class skills (including individual `Lore` fields and `Perform` categories) with automatic skill check modifier math (`floor(level / 2) + attr_mod + 5`) and `Skill Focus` (+5) support.
  7. **Select Technicks**: Automatic starting class technicks plus prerequisite-validated Character Technicks (odd levels + Human `Versatile`) and Class Bonus Technicks (even levels).
  8. **Select a Talent**: Class talent tree browser with prerequisite validation (`1` at Lv 1, `+1` every odd level).
  9. **Purchase Starting Equipment**: Class starting gold budget, Level 1 Common gear filter, equipment loadout with live Bulk, Reflex, DR, and Armour Check Penalty updates, plus `Arcane Study` spells and `Bardic Study` performances.
  10. **Finishing Touches**: Character name, ethos, bonus languages (`Int` + `Linguist`), physical appearance, background notes, and campaign assignment.
- **Interactive Living Character Sheet (`/characters/sheet?id=<uuid>`)**: Full character sheet with live play trackers for Current HP, Second Wind, Current MP, 6-step Break Gauge track (`0` down to `-5`), daily Hero Point pips, Gold pouch, equipped gear toggles, weapon attack/damage summaries, skills table, talents, technicks, and spellbook.
- **Campaign Character Listing (`/campaigns`)**: Campaign party tab displaying each assigned character's race, class, level, HP/MP, defences, initiative die, active status toggle, and direct links to view their Character Sheet or launch the Character Builder for that campaign.

## Backend Logic

- Shared Last Arc character creation and progression math lives in `src/lastarctoolkit/shared/character_logic.py` (mirrored on the frontend in `src/lastarctoolkit/web/frontend/src/lib/characters/calculator.ts`).
- Database query helpers live in `src/lastarctoolkit/database/query/character.py` (`create_character`, `get_character_by_id`, `get_user_characters`, `get_character_builder_options`, `update_character`, `delete_character`, `user_can_view_character`, `user_can_edit_character`, `character_to_dict`).

### API

`src/lastarctoolkit/web/backend/apis/characters.py` (prefix `/v1/api/characters`)

- `GET /v1/api/characters/options` — Fetch races, base classes, canonical skills, technicks, magick spells, performances, and equipage (optionally scoped by `campaign_id` or `source_id`).
- `POST /v1/api/characters/calculate` — Statelessly compute derived character statistics, skill modifiers, and rule validation warnings.
- `POST /v1/api/characters/roll-attributes` — Roll 6 attribute scores using the Last Arc `2d6` balanced pair method (`b + 6` and `19 - b`).
- `GET /v1/api/characters` — List authenticated user's characters (or characters in a specific campaign via `?campaign_id=<uuid>`).
- `POST /v1/api/characters` — Create a character (with optional `campaign_id` to immediately assign to a campaign).
- `GET /v1/api/characters/{character_id}` — Get character details and computed sheet (accessible to the character owner and members/GM of any shared campaign).
- `PATCH /v1/api/characters/{character_id}` — Update character build, stats, or live play state (owner only).
- `DELETE /v1/api/characters/{character_id}` — Delete a character (owner only).

### Models

`src/lastarctoolkit/database/models/web_models/characters.py`

- **`Character` (`characters`)**: `id (UUID PK)`, `user_id (FK -> users.id)`, `name`, `level`, `race_id (FK -> races.id, nullable)`, `class_id (FK -> base_classes.id, nullable)`, `max_hp`, `max_mp`, `init_bonus`, `data (JSON)`, `created_at`, `updated_at`.

### Encounter State

- When an encounter linked to a campaign starts combat (`initialize_encounter_state_from_roster`), each active `Character` in the campaign is added to `EncounterState.combatants` with `instance_id: "character-<uuid>"`, `level`, `hp_current`/`hp_max`, `mp_current`/`mp_max`, `agi` tie-breaker score, and rolled or passive `initiative` die.
