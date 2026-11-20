# Pages

## Compendium

### Compendium Page

- Interactive reference browser (`/` and `/compendium`) with domain/category switching, search, field filters, sorting, pagination, table/card views, and detail drawer.

### Compendium Files

- `src/lastarctoolkit/web/frontend/src/routes/+page.svelte`
- `src/lastarctoolkit/web/frontend/src/routes/compendium/+page.svelte`
- `src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumPage.svelte`
- `src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumToolbar.svelte`
- `src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumTable.svelte`
- `src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumCardGrid.svelte`
- `src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumDetail.svelte`
- `src/lastarctoolkit/web/frontend/src/lib/compendium/types.ts`

### Compendium Endpoints

- `GET /v1/api/query`
- `GET /v1/api/query/schema`

## Encounter Builder

### Encounter Builder Page

- Split-pane encounter builder and live combat tracker (`/encounters`) supporting party size/level configuration, campaign linking, bestiary search & filtering, Last Arc CR/APL difficulty gauges, monster quantity controls, and round/turn HP/MP/initiative tracking.

### Encounter Builder Files

- `src/lastarctoolkit/web/frontend/src/routes/encounters/+page.svelte`
- `src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterBuilderPage.svelte`
- `src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterTracker.svelte`
- `src/lastarctoolkit/web/frontend/src/lib/encounters/calculator.ts`
- `src/lastarctoolkit/web/frontend/src/lib/encounters/types.ts`

### Encounter Builder Endpoints

- `GET /v1/api/encounters/monsters`
- `POST /v1/api/encounters/calculate`
- `GET /v1/api/encounters`
- `POST /v1/api/encounters`
- `GET /v1/api/encounters/{encounter_id}`
- `PUT /v1/api/encounters/{encounter_id}`
- `DELETE /v1/api/encounters/{encounter_id}`
- `POST /v1/api/encounters/{encounter_id}/state/start`
- `PUT /v1/api/encounters/{encounter_id}/state`

## Campaigns & Characters

### Campaigns Page

- Campaign dashboard (`/campaigns`) for creating/editing campaigns, toggling allowed source books, managing party characters, and launching campaign encounters.

### Campaigns Files

- `src/lastarctoolkit/web/frontend/src/routes/campaigns/+page.svelte`
- `src/lastarctoolkit/web/frontend/src/lib/campaigns/CampaignsPage.svelte`
- `src/lastarctoolkit/web/frontend/src/lib/campaigns/types.ts`
- `src/lastarctoolkit/web/frontend/src/lib/auth/client.svelte.ts`

### Campaigns Endpoints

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
- `GET /v1/api/characters`
- `POST /v1/api/characters`
- `PATCH /v1/api/characters/{character_id}`
- `DELETE /v1/api/characters/{character_id}`
