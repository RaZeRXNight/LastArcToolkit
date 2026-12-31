# Backend API

FastAPI application ([`src/lastarctoolkit/web/backend/app.py`](../../../src/lastarctoolkit/web/backend/app.py)) mounting REST routers under `/v1/api` and serving the static Svelte SPA from `src/lastarctoolkit/web/frontend/dist/`.

- **Database Layer**: [Database Overview](../../database/README.md) | [Database Queries](../../database/queries.md)
- **Web Module Overview**: [Web Module](../../modules/web.md)

## Application & HTTP Caching

- [`src/lastarctoolkit/web/backend/app.py`](../../../src/lastarctoolkit/web/backend/app.py) — FastAPI factory (`create_app`), GZip & CORS middleware, debug-gated OpenAPI routes (`/docs`, `/redoc`, `/openapi.json`), and SPA static asset serving with `Cache-Control` headers.
- [`src/lastarctoolkit/web/backend/apis/__init__.py`](../../../src/lastarctoolkit/web/backend/apis/__init__.py) — Exports all `/v1/api` routers.
- [`src/lastarctoolkit/web/backend/apis/caching.py`](../../../src/lastarctoolkit/web/backend/apis/caching.py) — Catalog fingerprinting and weak-ETag / `304 Not Modified` helpers.
- [`src/lastarctoolkit/web/backend/apis/query_cache.py`](../../../src/lastarctoolkit/web/backend/apis/query_cache.py) — In-process `WTinyLFUCache` and optional `RedisQueryCache` (RESP3 `CacheConfig`, O(1) epoch invalidation, 2-hit scan filter).

## Routers

### Compendium ([`compendium.py`](../../../src/lastarctoolkit/web/backend/apis/compendium.py))

- `GET /v1/api/query/schema` — Pagination bounds, supported `ElementType` keys, allowed filters, and sort fields.
- `GET /v1/api/query` — Query parsed compendium entities (`monsters`, `races`, `classes`, `equipage`, `skills`, `technicks`, `magick`, `magick_schools`, `high_arcana`, `performances`).
- `GET /v1/api/compendium/high-arcana/compatibility` — High Arcana / Magick spell compatibility matrix.
- `GET /v1/api/compendium/{element_type}/{identifier}` — Single-entry detail payload and cross-referenced related entries.

### Auth ([`auth.py`](../../../src/lastarctoolkit/web/backend/apis/auth.py))

- `POST /v1/api/auth/sign-up/email` — Create user, credential account, and session.
- `POST /v1/api/auth/sign-in/email` — Authenticate user and issue session token/cookie.
- `POST /v1/api/auth/sign-out` — Revoke active session.
- `GET /v1/api/auth/get-session` (`/v1/api/auth/me`) — Resolve current user and session.

### Campaigns ([`campaigns.py`](../../../src/lastarctoolkit/web/backend/apis/campaigns.py))

- `GET /v1/api/books` — List imported source books (`uuid`, `name`, `created_at`, `last_updated`).
- `GET /v1/api/campaigns` — List owned, member, and public campaigns.
- `POST /v1/api/campaigns` — Create campaign.
- `GET /v1/api/campaigns/{campaign_id}` — Get campaign with sources, characters, and encounters.
- `PATCH /v1/api/campaigns/{campaign_id}` — Update campaign details.
- `DELETE /v1/api/campaigns/{campaign_id}` — Delete campaign.
- `PUT /v1/api/campaigns/{campaign_id}/sources` — Update enabled source books.
- `POST /v1/api/campaigns/{campaign_id}/characters` — Upsert campaign character and `active` flag.
- `DELETE /v1/api/campaigns/{campaign_id}/characters/{character_id}` — Remove character from campaign.
- `POST /v1/api/campaigns/{campaign_id}/encounters` — Create or attach encounter to campaign.
- `DELETE /v1/api/campaigns/{campaign_id}/encounters/{encounter_id}` — Detach encounter from campaign.

### Characters ([`characters.py`](../../../src/lastarctoolkit/web/backend/apis/characters.py))

- `GET /v1/api/characters/options` — Fetch races, classes, skills, technicks, magick, performances, and equipage for the Character Builder (optionally scoped to `campaign_id` or `source_id`).
- `POST /v1/api/characters/calculate` — Compute Last Arc derived character sheet statistics, skill modifiers, and validation warnings.
- `POST /v1/api/characters/roll-attributes` — Roll 6 attribute scores using the Last Arc `2d6` balanced pair method (`b + 6` and `19 - b`).
- `GET /v1/api/characters` — List current user's characters (or campaign characters with `campaign_id`).
- `POST /v1/api/characters` — Create character (and optionally assign to `campaign_id`).
- `GET /v1/api/characters/{character_id}` — Get character and computed character sheet.
- `PATCH /v1/api/characters/{character_id}` — Update character.
- `DELETE /v1/api/characters/{character_id}` — Delete character.

### Encounters ([`encounters.py`](../../../src/lastarctoolkit/web/backend/apis/encounters.py))

- `GET /v1/api/encounters/monsters` — Query monsters with `id` and `source_id` for encounter building.
- `POST /v1/api/encounters/calculate` — Compute Last Arc encounter difficulty and XP budget.
- `GET /v1/api/encounters` — List encounters.
- `POST /v1/api/encounters` — Create encounter with monster roster and state.
- `GET /v1/api/encounters/{encounter_id}` — Get encounter, monsters, difficulty, and state.
- `PUT /v1/api/encounters/{encounter_id}` — Update encounter, roster, or state.
- `DELETE /v1/api/encounters/{encounter_id}` — Delete encounter.
- `GET /v1/api/encounters/{encounter_id}/state` — Fetch combat tracker state.
- `POST /v1/api/encounters/{encounter_id}/state/start` — Initialize combat tracker state from roster.
- `PUT /v1/api/encounters/{encounter_id}/state` — Update combat tracker state.
