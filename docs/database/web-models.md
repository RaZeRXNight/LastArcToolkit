# Web Models

This document defines the relational schema implemented in [`src/lastarctoolkit/database/models/web_models/`](../../src/lastarctoolkit/database/models/web_models/__init__.py) for user accounts, campaigns, player characters, and tactical encounters. See [Book Models](./book-models.md) for canonical rulebook tables and [Database Overview](./README.md) for engine configuration.

## Auth

- **Model Source**: [`auth.py`](../../src/lastarctoolkit/database/models/web_models/auth.py)
- **Queries**: [`query/auth.py`](../../src/lastarctoolkit/database/query/auth.py)
- **Feature Doc**: [Auth](../web/Auth.md)

BetterAuth-compatible authentication tables:

- **`User` (`users`)**: `id (UUID PK)`, `name`, `email (unique, indexed)`, `email_verified`, `image`, `created_at`, `updated_at`.
- **`AuthSession` (`auth_sessions`)**: `id (UUID PK)`, `user_id (FK -> users.id, CASCADE)`, `token (unique, indexed)`, `expires_at`, `ip_address`, `user_agent`, `created_at`, `updated_at`.
- **`AuthAccount` (`auth_accounts`)**: `id (UUID PK)`, `user_id (FK -> users.id, CASCADE)`, `account_id`, `provider_id` (`UNIQUE(provider_id, account_id)`), `password`, OAuth token fields (`access_token`, `refresh_token`, `id_token`, `access_token_expires_at`, `refresh_token_expires_at`, `scope`), `created_at`, `updated_at`.
- **`AuthVerification` (`auth_verifications`)**: `id (UUID PK)`, `identifier (indexed)`, `value`, `expires_at`, `created_at`, `updated_at`.

## Campaigns

- **Model Source**: [`campaigns.py`](../../src/lastarctoolkit/database/models/web_models/campaigns.py)
- **Queries**: [`query/campaign.py`](../../src/lastarctoolkit/database/query/campaign.py)
- **Feature Doc**: [Campaign](../web/Campaign.md)

Organizes enabled rulebook sources, party characters, and linked encounters:

- **`Campaign` (`campaigns`)**: `campaign_id (UUID PK)`, `creator_id (FK -> users.id, CASCADE)`, `name (indexed)`, `description`, `public`, `created_at`, `updated_at`.
- **`CampaignCharacter` (`campaign_characters`)**: `(campaign_id, character_id) PK` (FKs to `campaigns.campaign_id` and `characters.id`, CASCADE), `user_id (FK -> users.id, CASCADE)`, `active`, `created_at`, `updated_at`.
- **`CampaignEncounter` (`campaign_encounters`)**: `(campaign_id, encounter_id) PK` (FKs to `campaigns.campaign_id` and `encounters.id`, CASCADE), `created_at`, `updated_at`.
- **`CampaignSource` (`campaign_sources`)**: `(campaign_id, book_id) PK` (FKs to `campaigns.campaign_id` and [`books.uuid`](./book-models.md#books), CASCADE), `enabled`.

## Characters

- **Model Source**: [`characters.py`](../../src/lastarctoolkit/database/models/web_models/characters.py)
- **Queries**: [`query/character.py`](../../src/lastarctoolkit/database/query/character.py)
- **Feature Doc**: [Characters](../web/Characters.md)

Player characters linked to canonical rulebook races and classes:

- **`Character` (`characters`)**: `id (UUID PK)`, `user_id (FK -> users.id, CASCADE)`, `name (indexed)`, `level` (`CHECK(level >= 1)`), `race_id (FK -> races.id, SET NULL, nullable)`, `class_id (FK -> base_classes.id, SET NULL, nullable)`, `max_hp`, `max_mp`, `init_bonus`, `data (JSON)`, `created_at`, `updated_at`.
  - References [`races`](./book-models.md#races) and [`base_classes`](./book-models.md#classes) from Book Models.

## Encounters

- **Model Source**: [`encounters.py`](../../src/lastarctoolkit/database/models/web_models/encounters.py)
- **Queries**: [`query/encounter.py`](../../src/lastarctoolkit/database/query/encounter.py)
- **Feature Doc**: [Encounter Builder](../web/EncounterBuilder.md)

Tactical encounter definitions, monster rosters, and optimistic-concurrency live combat state:

- **`Encounter` (`encounters`)**: `id (UUID PK)`, `creator_id (FK -> users.id, SET NULL, nullable)`, `name`, `summary`, `player_count` (`CHECK(player_count >= 1)`), `player_levels (JSON)`, `created_at`, `updated_at`.
- **`EncounterMonster` (`encounter_monsters`)**: `(encounter_id, monster_id) PK` (FKs to `encounters.id` and [`monsters.id`](./book-models.md#monsters), CASCADE), `creator_id (FK -> users.id, SET NULL, nullable)`, `count` (`CHECK(count >= 1)`), `custom_name`, `notes`, `created_at`, `updated_at`.
- **`EncounterState` (`encounter_states`)**: `encounter_id (UUID PK, FK -> encounters.id, CASCADE)`, `status` (`building | active | paused | completed`), `round_number` (`CHECK(round_number >= 1)`), `active_turn_index` (`CHECK(active_turn_index >= 0)`), `revision` (`CHECK(revision >= 0)`, optimistic concurrency counter), `combatants (JSON)`, `log (JSON)`, `created_at`, `updated_at`.

## Relationship Overview

```text
users
 ├─< auth_sessions / auth_accounts
 ├─< campaigns
 │    ├─< campaign_sources >── books
 │    ├─< campaign_characters >── characters
 │    └─< campaign_encounters >── encounters
 ├─< characters ──> races / base_classes
 └─< encounters
      ├── encounter_states (1:1)
      └─< encounter_monsters >── monsters
```
