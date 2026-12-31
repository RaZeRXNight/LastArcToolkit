# Characters

## Web Interface

- **Characters Directory (`/characters`)**: Searchable and filterable character roster displaying each hero's race, base class, level, ethos, core attributes (`STR`, `VIT`, `AGI`, `INT`, `MND`, `CHR`), vitals (`HP`, `MP`), defences (`Ref`, `Fort`, `Will`), Break Threshold, Initiative Die, linked campaigns, and deletion dialog with optional JSON backup.
- **Guided 10-Step Character Builder (`/characters/builder`)**: Step-by-step character creator and editor (`?id=<character_id>&campaign_id=<campaign_id>`) implementing the Last Arc core rulebook walkthrough for Levels 1–20 (including multiclass level allocation):
  1. **Generate Attributes**: Standard Array (`16, 14, 12, 10, 10, 8`), 35-Point Buy (starting at `7`, costs up to `18`), or Balanced `2d6` Pair Rolling (`b + 6` and `19 - b` repeated 3 times).
  2. **Select Your Race**: Playable races with fixed or flexible (`+2 Any`) attribute adjustments, racial attribute caps, size, speed, known languages, and racial traits (including Half-Elven `Elven Heritage` defence choice).
  3. **Choose Your Class**: Base classes (`Bard`, `Initiate`, `Mage`, `Ranger`, `Rogue`, `Warrior`) and Advanced Classes (`class_tier: "advanced"`) with prerequisite filtering/sorting, prior-level `min_level` enforcement, and an explicit **GM Waiver** toggle.
  4. **Assign Attributes**: Allocate generated scores to the 6 attributes plus permanent `+1 / +1` milestone increases at levels 4, 8, 12, 16, and 20 (capped at racial maximums).
  5. **Calculate Character Statistics**: Automatic calculation of Hit Points, Mana Points, Reflex/Fortitude/Will Defences, Break Threshold, Movement Speed, Initiative Die, Second Wind, and daily Hero Points.
  6. **Select Skills**: Train class skills (including individual `Lore` fields and `Perform` categories) with automatic skill check modifier math (`floor(level / 2) + attr_mod + 5`) and `Skill Focus` (+5) support.
  7. **Select Technicks**: Automatic starting class technicks plus prerequisite-validated Character Technicks (odd levels + Human `Versatile`) and Class Bonus Technicks (even levels).
  8. **Select a Talent**: Class talent tree browser (including supplemental trees and shared base trees) with prerequisite validation, 1-talent-tree-per-class locking, and `Skill Focus` / `Skill Training` redirects to Step 6.
  9. **Purchase Starting Equipment**: Class starting gold budget (`base + floor(xp_for_level / 2)` above Lv 1), Level 1 Common gear filter, equipment loadout with live Bulk, `Arcane Study` spells, `Bardic Study` performances, optional **Aeons / Primals** pact binding (`GM Aeon Pact`), and confirmation prompts.
  10. **Finishing Touches**: Character name, ethos, bonus languages (`Int` + `Linguist`), physical appearance, background notes, and campaign assignment.
- **Interactive Living Character Sheet (`/characters/sheet?id=<uuid>`)**: Full character sheet with desktop sidebar and mobile header/bottom nav, live play trackers for Current HP, Second Wind, Current MP, 6-step Break Gauge track (`0` down to `-5`), daily Hero Point pips, Gold pouch, equipped gear toggles (with slot replacement and deletion confirmation dialogs), weapon attack/damage & range band summaries, shared `15+ Str` one-handed wielding for larger weapons (including crossbows, with bows as the only 2-handed outlier) and heavy shields, active Shield Block reaction tracking (Light/Standard/Heavy sizing, Light Shield `Light Weapon`/`1-Handed` skill switching, cumulative `-5`/`-10` block penalties), per-empty-hand **Unarmed Strike** slots (up to two when both hands are free), searchable/filterable Equipage tab (auto-filtering from empty Armour/Tome/Accessory slots and Buy Equipment), General & Extra Actions tabs, skills table, talents, technicks, and spellbook.
- **Campaign Character Listing (`/campaigns`)**: Campaign party tab displaying each assigned character's race, class, level, HP/MP, defences, initiative die, active status toggle, and direct links to view their Character Sheet or launch the Character Builder for that campaign.

### Frontend Source Files

- **Routes**:
  - [`src/lastarctoolkit/web/frontend/src/routes/characters/+page.svelte`](../../src/lastarctoolkit/web/frontend/src/routes/characters/+page.svelte)
  - [`src/lastarctoolkit/web/frontend/src/routes/characters/+page.ts`](../../src/lastarctoolkit/web/frontend/src/routes/characters/+page.ts)
  - [`src/lastarctoolkit/web/frontend/src/routes/characters/builder/+page.svelte`](../../src/lastarctoolkit/web/frontend/src/routes/characters/builder/+page.svelte)
  - [`src/lastarctoolkit/web/frontend/src/routes/characters/builder/+page.ts`](../../src/lastarctoolkit/web/frontend/src/routes/characters/builder/+page.ts)
  - [`src/lastarctoolkit/web/frontend/src/routes/characters/sheet/+page.svelte`](../../src/lastarctoolkit/web/frontend/src/routes/characters/sheet/+page.svelte)
  - [`src/lastarctoolkit/web/frontend/src/routes/characters/sheet/+page.ts`](../../src/lastarctoolkit/web/frontend/src/routes/characters/sheet/+page.ts)
- **Directory, Dialogs & Client Rules**:
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/CharactersPage.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/CharactersPage.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/CompendiumEntrySheet.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/CompendiumEntrySheet.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/DeleteCharacterDialog.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/DeleteCharacterDialog.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/EquipSlotReplaceDialog.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/EquipSlotReplaceDialog.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/LearnSpellDialog.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/LearnSpellDialog.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/calculator.ts`](../../src/lastarctoolkit/web/frontend/src/lib/characters/calculator.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/effects.ts`](../../src/lastarctoolkit/web/frontend/src/lib/characters/effects.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/equipSlots.ts`](../../src/lastarctoolkit/web/frontend/src/lib/characters/equipSlots.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/extraActions.ts`](../../src/lastarctoolkit/web/frontend/src/lib/characters/extraActions.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/features.ts`](../../src/lastarctoolkit/web/frontend/src/lib/characters/features.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sourceScope.ts`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sourceScope.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/types.ts`](../../src/lastarctoolkit/web/frontend/src/lib/characters/types.ts)
- **Character Builder**:
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/builder/CharacterBuilderPage.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/builder/CharacterBuilderPage.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderMobileControls.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderMobileControls.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderStepRail.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderStepRail.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderSummarySidebar.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderSummarySidebar.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderStepGenerateAssign.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderStepGenerateAssign.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderStepRaceClass.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderStepRaceClass.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderStepStatsSkills.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderStepStatsSkills.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderStepTechnicksTalents.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderStepTechnicksTalents.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderStepEquipmentBio.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderStepEquipmentBio.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/builder/ClassLevelControls.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/builder/ClassLevelControls.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/builder/classAllocation.ts`](../../src/lastarctoolkit/web/frontend/src/lib/characters/builder/classAllocation.ts)
- **Living Character Sheet**:
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/CharacterSheetPage.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/CharacterSheetPage.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetSidebar.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetSidebar.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetMobileHeader.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetMobileHeader.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetMobileBottomNav.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetMobileBottomNav.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetVitalsDrawers.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetVitalsDrawers.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetCombatTab.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetCombatTab.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetExtraActionsTab.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetExtraActionsTab.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetEquipageTab.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetEquipageTab.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetMagickTab.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetMagickTab.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetAeonsTab.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetAeonsTab.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetTalentsTechnicksTab.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetTalentsTechnicksTab.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetBioTab.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetBioTab.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/BuyEquipmentSheet.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/BuyEquipmentSheet.svelte)
- **Shared Frontend Helpers & Dialogs**:
  - [`src/lastarctoolkit/web/frontend/src/lib/shared/weaponRanges.ts`](../../src/lastarctoolkit/web/frontend/src/lib/shared/weaponRanges.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/shared/WeaponRangeDisplay.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/shared/WeaponRangeDisplay.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/shared/equipageFilters.ts`](../../src/lastarctoolkit/web/frontend/src/lib/shared/equipageFilters.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/shared/ShieldRulesDisplay.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/shared/ShieldRulesDisplay.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/shared/ConfirmActionDialog.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/shared/ConfirmActionDialog.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/shared/scrollLinks.ts`](../../src/lastarctoolkit/web/frontend/src/lib/shared/scrollLinks.ts)

## Backend Logic

- Shared Last Arc character creation, progression math, and Technick/Talent effects evaluation live in [`src/lastarctoolkit/shared/character_logic.py`](../../src/lastarctoolkit/shared/character_logic.py) and [`src/lastarctoolkit/shared/effects_engine.py`](../../src/lastarctoolkit/shared/effects_engine.py) (mirrored on the frontend in [`calculator.ts`](../../src/lastarctoolkit/web/frontend/src/lib/characters/calculator.ts) and [`effects.ts`](../../src/lastarctoolkit/web/frontend/src/lib/characters/effects.ts)).
- Database query helpers live in [`src/lastarctoolkit/database/query/character.py`](../../src/lastarctoolkit/database/query/character.py) (`create_character`, `get_character_by_id`, `get_user_characters`, `get_character_builder_options`, `update_character`, `delete_character`, `user_can_view_character`, `user_can_edit_character`, `character_to_dict`).

### API

[`src/lastarctoolkit/web/backend/apis/characters.py`](../../src/lastarctoolkit/web/backend/apis/characters.py) (prefix `/v1/api/characters`)

- `GET /v1/api/characters/options` — Fetch races, base classes, canonical skills, technicks, magick spells, performances, and equipage (optionally scoped by `campaign_id` or `source_id`).
- `POST /v1/api/characters/calculate` — Statelessly compute derived character statistics, skill modifiers, and rule validation warnings.
- `POST /v1/api/characters/roll-attributes` — Roll 6 attribute scores using the Last Arc `2d6` balanced pair method (`b + 6` and `19 - b`).
- `GET /v1/api/characters` — List authenticated user's characters (or characters in a specific campaign via `?campaign_id=<uuid>`).
- `POST /v1/api/characters` — Create a character (with optional `campaign_id` to immediately assign to a campaign).
- `GET /v1/api/characters/{character_id}` — Get character details and computed sheet (accessible to the character owner and members/GM of any shared campaign).
- `PATCH /v1/api/characters/{character_id}` — Update character build, stats, or live play state (owner only).
- `DELETE /v1/api/characters/{character_id}` — Delete a character (owner only).

### Encounter State

- When an encounter linked to a campaign starts combat (`initialize_encounter_state_from_roster`), each active `Character` in the campaign is added to `EncounterState.combatants` with `instance_id: "character-<uuid>"`, `level`, `hp_current`/`hp_max`, `mp_current`/`mp_max`, `agi` tie-breaker score, and rolled or passive `initiative` die.

## Database Dependencies

Character persistence (`characters`) and its foreign keys to canonical `races` and `base_classes` are documented in the dedicated database docs:

- Schema: [Web Models — Characters](../database/web-models.md#characters) | [Book Models](../database/book-models.md)
- Queries: [Database Query Layer — Web Entity Queries](../database/queries.md#web-entity-queries)
- Offline Mirror: [Offline Storage & Caching](./OfflineStorage.md)
