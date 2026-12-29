# Campaign

## Web Interface

- Lists user-created, joined, and public campaigns with create/edit dialogs and confirmation dialogs for deleting campaigns, removing party characters, and detaching encounters.
- Manages enabled source books (`CampaignSource`), party roster and active character toggles (`CampaignCharacter`), and linked encounters (`CampaignEncounter`).
- Feeds active party size, character levels, and enabled source books directly into the Encounter Builder and Character Builder.

### Frontend Source Files

- [`src/lastarctoolkit/web/frontend/src/routes/campaigns/+page.svelte`](../../src/lastarctoolkit/web/frontend/src/routes/campaigns/+page.svelte)
- [`src/lastarctoolkit/web/frontend/src/routes/campaigns/+page.ts`](../../src/lastarctoolkit/web/frontend/src/routes/campaigns/+page.ts)
- [`src/lastarctoolkit/web/frontend/src/lib/campaigns/CampaignsPage.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/campaigns/CampaignsPage.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/campaigns/CampaignList.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/campaigns/CampaignList.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/campaigns/CampaignToolbar.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/campaigns/CampaignToolbar.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/campaigns/CampaignDetail.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/campaigns/CampaignDetail.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/campaigns/detail/CampaignCharactersTab.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/campaigns/detail/CampaignCharactersTab.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/campaigns/detail/CampaignEncountersTab.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/campaigns/detail/CampaignEncountersTab.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/campaigns/detail/CampaignSourcesTab.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/campaigns/detail/CampaignSourcesTab.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/campaigns/types.ts`](../../src/lastarctoolkit/web/frontend/src/lib/campaigns/types.ts)
- [`src/lastarctoolkit/web/frontend/src/lib/shared/ConfirmActionDialog.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/shared/ConfirmActionDialog.svelte)

## Backend Logic

- Query helpers live in [`src/lastarctoolkit/database/query/campaign.py`](../../src/lastarctoolkit/database/query/campaign.py) (`create_campaign`, `get_campaign_by_id`, `list_campaigns`, `update_campaign`, `delete_campaign`, `set_campaign_sources`, `upsert_campaign_character`, `remove_campaign_character`, `attach_campaign_encounter`, `detach_campaign_encounter`, `user_can_view_campaign`, `user_can_edit_campaign`, `campaign_to_dict`).

### API

[`src/lastarctoolkit/web/backend/apis/campaigns.py`](../../src/lastarctoolkit/web/backend/apis/campaigns.py) (prefix `/v1/api`)

- `GET /v1/api/books` — List imported source books (`uuid`, `name`, `created_at`, `last_updated`).
- `GET /v1/api/campaigns` — List campaigns visible to the current user (owned, joined, or public).
- `POST /v1/api/campaigns` — Create a campaign (enables existing `Book` sources by default).
- `GET /v1/api/campaigns/{campaign_id}` — Fetch campaign details, sources, characters, and encounters.
- `PATCH /v1/api/campaigns/{campaign_id}` — Update `name`, `description`, `public`, or `sources` (creator only).
- `DELETE /v1/api/campaigns/{campaign_id}` — Delete a campaign (creator only).
- `PUT /v1/api/campaigns/{campaign_id}/sources` — Enable or disable `Book` sources.
- `POST /v1/api/campaigns/{campaign_id}/characters` — Add or update a character's `active` status in the campaign.
- `DELETE /v1/api/campaigns/{campaign_id}/characters/{character_id}` — Remove a character from the campaign.
- `POST /v1/api/campaigns/{campaign_id}/encounters` — Create or attach an encounter to the campaign.
- `DELETE /v1/api/campaigns/{campaign_id}/encounters/{encounter_id}` — Detach an encounter from the campaign.

### Encounter State

- Active `CampaignCharacter` records (`active=True`) populate party combatants (`type: "character"`, `level`, `hp_max`, `mp_max`, `init_modifier`) when a linked encounter initializes its `EncounterState`.
- Campaign encounter summaries expose each linked encounter's current `EncounterState.status` (`building`, `active`, `paused`, `completed`) and total monster count.

## Database Dependencies

Campaign tables (`campaigns`, `campaign_characters`, `campaign_encounters`, `campaign_sources`) and source-book links are documented in the dedicated database docs:

- Schema: [Web Models — Campaigns](../database/web-models.md#campaigns) | [Book Models — Books](../database/book-models.md#books)
- Queries: [Database Query Layer — Web Entity Queries](../database/queries.md#web-entity-queries)
