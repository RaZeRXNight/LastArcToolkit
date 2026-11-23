# Campaign

## Web Interface

- Lists user-created, joined, and public campaigns with create/edit dialogs.
- Manages enabled source books (`Campaign_Sources`), party roster and active
character toggles (`Campaign_Characters`), and linked encounters (`Campaign_Encounters`).
- Feeds active party size, character levels, and enabled source books directly
into the Encounter Builder.

## Backend Logic

- Query helpers live in `src/lastarctoolkit/database/query/campaign.py`
(`create_campaign`, `get_campaign_by_id`, `list_campaigns`, `update_campaign`,
`delete_campaign`, `set_campaign_sources`, `upsert_campaign_character`,
`remove_campaign_character`, `attach_campaign_encounter`, `detach_campaign_encounter`,
`user_can_view_campaign`, `user_can_edit_campaign`, `campaign_to_dict`).

### API

`src/lastarctoolkit/web/backend/apis/campaigns.py` (prefix `/v1/api/campaigns`)

- `GET /v1/api/campaigns` — List campaigns visible to the current user
(owned, joined, or public).
- `POST /v1/api/campaigns` — Create a campaign (enables existing `Book`
sources by default).
- `GET /v1/api/campaigns/{campaign_id}` — Fetch campaign details, sources,
characters, and encounters.
- `PATCH /v1/api/campaigns/{campaign_id}` — Update `name`, `description`,
`public`, or `sources` (creator only).
- `DELETE /v1/api/campaigns/{campaign_id}` — Delete a campaign (creator only).
- `PUT /v1/api/campaigns/{campaign_id}/sources` — Enable or disable `Book` sources.
- `POST /v1/api/campaigns/{campaign_id}/characters` — Add or update a
character's `active` status in the campaign.
- `DELETE /v1/api/campaigns/{campaign_id}/characters/{character_id}` — Remove
a character from the campaign.
- `POST /v1/api/campaigns/{campaign_id}/encounters` — Create or attach an
encounter to the campaign.
- `DELETE /v1/api/campaigns/{campaign_id}/encounters/{encounter_id}` — Detach
an encounter from the campaign.

### Models

`src/lastarctoolkit/database/models/web_models/campaigns.py`

- **`Campaign` (`campaigns`)**: `campaign_id (UUID PK)`,
`creator_id (FK -> users.id)`, `name`, `description`, `public`, `created_at`, `updated_at`.
- **`CampaignCharacter` (`campaign_characters`)**:
`(campaign_id, character_id) PK`, `user_id (FK -> users.id)`, `active`, `created_at`,
`updated_at`.
- **`CampaignEncounter` (`campaign_encounters`)**:
`(campaign_id, encounter_id) PK`, `created_at`, `updated_at`.
- **`CampaignSource` (`campaign_sources`)**: `(campaign_id, book_id) PK`, `enabled`.

### Encounter State

- Active `CampaignCharacter` records (`active=True`) populate party
combatants (`type: "character"`, `level`, `hp_max`, `mp_max`, `init_modifier`)
when a linked encounter initializes its `EncounterState`.
- Campaign encounter summaries expose each linked encounter's current
`EncounterState.status` (`building`, `active`, `paused`, `completed`) and total
monster count.
