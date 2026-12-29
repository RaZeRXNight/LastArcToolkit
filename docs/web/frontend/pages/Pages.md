# Pages

Route and component index for the Svelte 5 frontend. For backend/shared/database mappings by system, see [Web Module](../../../modules/web.md).

## Landing & Error Pages

- **Landing Page (`/`)**: Entry hub linking directly into the Compendium, Characters, Encounter Builder, and Campaigns workspaces.
- **Error / Offline Page**: Handles offline API states and route errors gracefully.

### Landing & Error Files

- [`src/lastarctoolkit/web/frontend/src/routes/+page.svelte`](../../../../src/lastarctoolkit/web/frontend/src/routes/+page.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/landing/LandingPage.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/landing/LandingPage.svelte)
- [`src/lastarctoolkit/web/frontend/src/routes/+error.svelte`](../../../../src/lastarctoolkit/web/frontend/src/routes/+error.svelte)

## Compendium

- **Compendium Browser (`/compendium`)**: Interactive reference browser with a desktop viewport-fit Left Category & Facets Split Rail and matching mobile left slide-over `Sheet` drawer (`Browse & Filters`), search, sorting, endless scrolling, URL state history, table/card views, and a right-hand slide-over detail `Sheet`.
- **Compendium Item Page (`/compendium/[type]/[item]`)**: Standalone dossier page for individual bestiary, magick, and rulebook entries.
- **Feature Doc**: [Compendium](../../Compendium.md)

### Compendium Files

- [`src/lastarctoolkit/web/frontend/src/routes/compendium/+page.svelte`](../../../../src/lastarctoolkit/web/frontend/src/routes/compendium/+page.svelte)
- [`src/lastarctoolkit/web/frontend/src/routes/compendium/+page.ts`](../../../../src/lastarctoolkit/web/frontend/src/routes/compendium/+page.ts)
- [`src/lastarctoolkit/web/frontend/src/routes/compendium/[type]/[item]/+page.svelte`](../../../../src/lastarctoolkit/web/frontend/src/routes/compendium/%5Btype%5D/%5Bitem%5D/+page.svelte)
- [`src/lastarctoolkit/web/frontend/src/routes/compendium/[type]/[item]/+page.ts`](../../../../src/lastarctoolkit/web/frontend/src/routes/compendium/%5Btype%5D/%5Bitem%5D/+page.ts)
- [`src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumPage.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumPage.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumCategoryRail.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumCategoryRail.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumToolbar.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumToolbar.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumSourcesPopover.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumSourcesPopover.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumTable.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumTable.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumCardGrid.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumCardGrid.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumDetail.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumDetail.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumItemLink.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumItemLink.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/compendium/item/CompendiumItemPage.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/compendium/item/CompendiumItemPage.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/compendium/types.ts`](../../../../src/lastarctoolkit/web/frontend/src/lib/compendium/types.ts)
- [`src/lastarctoolkit/web/frontend/src/lib/compendium/url-state.ts`](../../../../src/lastarctoolkit/web/frontend/src/lib/compendium/url-state.ts)

### Compendium Endpoints

- `GET /v1/api/query`
- `GET /v1/api/query/schema`
- `GET /v1/api/compendium/high-arcana/compatibility`
- `GET /v1/api/compendium/{element_type}/{identifier}`

## Encounter Builder

- **Encounter Builder Page (`/encounters`)**: Split-pane encounter builder and live combat tracker supporting party size/level configuration, campaign linking, bestiary search & filtering, Last Arc CR/APL difficulty gauges, monster quantity controls, and round/turn HP/MP/initiative tracking.
- **Feature Doc**: [Encounter Builder](../../EncounterBuilder.md)

### Encounter Builder Files

- [`src/lastarctoolkit/web/frontend/src/routes/encounters/+page.svelte`](../../../../src/lastarctoolkit/web/frontend/src/routes/encounters/+page.svelte)
- [`src/lastarctoolkit/web/frontend/src/routes/encounters/+page.ts`](../../../../src/lastarctoolkit/web/frontend/src/routes/encounters/+page.ts)
- [`src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterBuilderPage.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterBuilderPage.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterBestiaryBrowser.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterBestiaryBrowser.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterDetails.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterDetails.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterDifficultyBanner.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterDifficultyBanner.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterRosterPanel.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterRosterPanel.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterTracker.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterTracker.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/encounters/tracker/CombatantCard.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/encounters/tracker/CombatantCard.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/encounters/calculator.ts`](../../../../src/lastarctoolkit/web/frontend/src/lib/encounters/calculator.ts)
- [`src/lastarctoolkit/web/frontend/src/lib/encounters/types.ts`](../../../../src/lastarctoolkit/web/frontend/src/lib/encounters/types.ts)

### Encounter Builder Endpoints

- `GET /v1/api/encounters/monsters`
- `POST /v1/api/encounters/calculate`
- `GET /v1/api/encounters`
- `POST /v1/api/encounters`
- `GET /v1/api/encounters/{encounter_id}`
- `PUT /v1/api/encounters/{encounter_id}`
- `DELETE /v1/api/encounters/{encounter_id}`
- `GET /v1/api/encounters/{encounter_id}/state`
- `POST /v1/api/encounters/{encounter_id}/state/start`
- `PUT /v1/api/encounters/{encounter_id}/state`

## Campaigns & Characters

### Characters, Character Builder & Character Sheet Pages

- **Characters Page (`/characters`)**: Hero directory with search, campaign/class filtering, quick creation, campaign assignment, deletion backup dialog, and direct navigation to the Character Builder and Character Sheet.
- **Character Builder Page (`/characters/builder`)**: Guided 10-step Last Arc character creator and editor supporting Standard Array, 35-Point Buy, and 2d6 Balanced Pair rolling, playable races, base classes & multiclassing, levels 1–20 progression, derived defences/Break Threshold, skills, technicks, talent trees, starting equipment/gold, spells/performances, and biographical details.
- **Character Sheet Page (`/characters/sheet`)**: Interactive living character sheet with real-time HP/MP, Second Wind, 6-step Break Gauge track, Hero Points, Gold, equipped item toggles & slot replacement, General/Extra Actions, weapon attack summaries, skill modifiers, talents, technicks, and spellbook.
- **Feature Doc**: [Characters](../../Characters.md)

### Characters Files

- [`src/lastarctoolkit/web/frontend/src/routes/characters/+page.svelte`](../../../../src/lastarctoolkit/web/frontend/src/routes/characters/+page.svelte)
- [`src/lastarctoolkit/web/frontend/src/routes/characters/+page.ts`](../../../../src/lastarctoolkit/web/frontend/src/routes/characters/+page.ts)
- [`src/lastarctoolkit/web/frontend/src/routes/characters/builder/+page.svelte`](../../../../src/lastarctoolkit/web/frontend/src/routes/characters/builder/+page.svelte)
- [`src/lastarctoolkit/web/frontend/src/routes/characters/builder/+page.ts`](../../../../src/lastarctoolkit/web/frontend/src/routes/characters/builder/+page.ts)
- [`src/lastarctoolkit/web/frontend/src/routes/characters/sheet/+page.svelte`](../../../../src/lastarctoolkit/web/frontend/src/routes/characters/sheet/+page.svelte)
- [`src/lastarctoolkit/web/frontend/src/routes/characters/sheet/+page.ts`](../../../../src/lastarctoolkit/web/frontend/src/routes/characters/sheet/+page.ts)
- [`src/lastarctoolkit/web/frontend/src/lib/characters/CharactersPage.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/characters/CharactersPage.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/characters/builder/CharacterBuilderPage.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/characters/builder/CharacterBuilderPage.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/CharacterSheetPage.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/CharacterSheetPage.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/characters/calculator.ts`](../../../../src/lastarctoolkit/web/frontend/src/lib/characters/calculator.ts)
- [`src/lastarctoolkit/web/frontend/src/lib/characters/effects.ts`](../../../../src/lastarctoolkit/web/frontend/src/lib/characters/effects.ts)
- [`src/lastarctoolkit/web/frontend/src/lib/characters/equipSlots.ts`](../../../../src/lastarctoolkit/web/frontend/src/lib/characters/equipSlots.ts)
- [`src/lastarctoolkit/web/frontend/src/lib/characters/extraActions.ts`](../../../../src/lastarctoolkit/web/frontend/src/lib/characters/extraActions.ts)
- [`src/lastarctoolkit/web/frontend/src/lib/characters/sourceScope.ts`](../../../../src/lastarctoolkit/web/frontend/src/lib/characters/sourceScope.ts)
- [`src/lastarctoolkit/web/frontend/src/lib/characters/types.ts`](../../../../src/lastarctoolkit/web/frontend/src/lib/characters/types.ts)

### Campaigns Page

- Campaign dashboard (`/campaigns`) for creating/editing campaigns, toggling allowed source books, managing party characters (with direct links to view Character Sheets and build characters for the campaign), and launching campaign encounters.
- **Feature Doc**: [Campaign](../../Campaign.md)

### Campaigns Files

- [`src/lastarctoolkit/web/frontend/src/routes/campaigns/+page.svelte`](../../../../src/lastarctoolkit/web/frontend/src/routes/campaigns/+page.svelte)
- [`src/lastarctoolkit/web/frontend/src/routes/campaigns/+page.ts`](../../../../src/lastarctoolkit/web/frontend/src/routes/campaigns/+page.ts)
- [`src/lastarctoolkit/web/frontend/src/lib/campaigns/CampaignsPage.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/campaigns/CampaignsPage.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/campaigns/CampaignList.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/campaigns/CampaignList.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/campaigns/CampaignToolbar.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/campaigns/CampaignToolbar.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/campaigns/CampaignDetail.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/campaigns/CampaignDetail.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/campaigns/detail/CampaignCharactersTab.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/campaigns/detail/CampaignCharactersTab.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/campaigns/detail/CampaignEncountersTab.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/campaigns/detail/CampaignEncountersTab.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/campaigns/detail/CampaignSourcesTab.svelte`](../../../../src/lastarctoolkit/web/frontend/src/lib/campaigns/detail/CampaignSourcesTab.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/campaigns/types.ts`](../../../../src/lastarctoolkit/web/frontend/src/lib/campaigns/types.ts)
- [`src/lastarctoolkit/web/frontend/src/lib/auth/client.svelte.ts`](../../../../src/lastarctoolkit/web/frontend/src/lib/auth/client.svelte.ts)

### Campaigns & Characters Endpoints

- `GET /v1/api/books`
- `GET /v1/api/campaigns`
- `POST /v1/api/campaigns`
- `GET /v1/api/campaigns/{campaign_id}`
- `PATCH /v1/api/campaigns/{campaign_id}`
- `DELETE /v1/api/campaigns/{campaign_id}`
- `PUT /v1/api/campaigns/{campaign_id}/sources`
- `POST /v1/api/campaigns/{campaign_id}/characters`
- `DELETE /v1/api/campaigns/{campaign_id}/characters/{character_id}`
- `POST /v1/api/campaigns/{campaign_id}/encounters`
- `DELETE /v1/api/campaigns/{campaign_id}/encounters/{encounter_id}`
- `GET /v1/api/characters/options`
- `POST /v1/api/characters/calculate`
- `POST /v1/api/characters/roll-attributes`
- `GET /v1/api/characters`
- `POST /v1/api/characters`
- `GET /v1/api/characters/{character_id}`
- `PATCH /v1/api/characters/{character_id}`
- `DELETE /v1/api/characters/{character_id}`
