# Offline Storage & Caching

Stub overview for local-first browser persistence, client-side query caching, offline error detection, and backend HTTP caching.

## Local Character & Encounter Vault

Persists characters, encounters, and vault metadata in IndexedDB with a compact `localStorage` mirror (stripping bulky recomputable `record.computed` blobs) and JSON export/import backups so users can view and manage characters even while offline or unauthenticated.

- **Source Files**:
  - [`src/lastarctoolkit/web/frontend/src/lib/storage/vaultDb.ts`](../../src/lastarctoolkit/web/frontend/src/lib/storage/vaultDb.ts) — IndexedDB adapter, `localStorage` mirror, and store migrations (`characters`, `encounters`, `meta`).
  - [`src/lastarctoolkit/web/frontend/src/lib/storage/characterVault.svelte.ts`](../../src/lastarctoolkit/web/frontend/src/lib/storage/characterVault.svelte.ts) — Reactive Svelte 5 character vault store and sync helpers.
  - [`src/lastarctoolkit/web/frontend/src/lib/storage/backup.ts`](../../src/lastarctoolkit/web/frontend/src/lib/storage/backup.ts) — JSON backup serialization and restore helpers.
  - [`src/lastarctoolkit/web/frontend/src/lib/storage/VaultBackupSheet.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/storage/VaultBackupSheet.svelte) — UI sheet for exporting/importing vault backups (with confirmation before destructive Replace-mode restores).
  - [`src/lastarctoolkit/web/frontend/src/lib/shared/ConfirmActionDialog.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/shared/ConfirmActionDialog.svelte) — Confirmation dialog for Replace-mode vault restores.
  - [`src/lastarctoolkit/web/frontend/src/lib/storage/types.ts`](../../src/lastarctoolkit/web/frontend/src/lib/storage/types.ts) — Vault envelope and adapter TypeScript definitions.

## Client Query Cache & Offline Status

- **Bounded LRU + TTL Query Cache**: Deduplicates concurrent in-flight requests with `AbortSignal`-safe cancellation.
  - [`src/lastarctoolkit/web/frontend/src/lib/cache/queryCache.ts`](../../src/lastarctoolkit/web/frontend/src/lib/cache/queryCache.ts)
- **API Connectivity Status**: Classifies network/proxy failures (`502`/`503`/`504`/plain `500`/fetch `TypeError`) to surface offline fallback UI cleanly.
  - [`src/lastarctoolkit/web/frontend/src/lib/api/status.svelte.ts`](../../src/lastarctoolkit/web/frontend/src/lib/api/status.svelte.ts)
  - [`src/lastarctoolkit/web/frontend/src/routes/+error.svelte`](../../src/lastarctoolkit/web/frontend/src/routes/+error.svelte)

## Server-Side HTTP & Query Caching

Computes deterministic catalog fingerprints from imported [`Book`](../database/book-models.md#books) timestamps (cached locally for `5s` per worker, bounding cross-worker `304` staleness), emits weak ETags / `Cache-Control` headers for read-only compendium and static SPA responses, and caches serialized JSON payloads in either the default in-process `WTinyLFUCache` or optional `RedisQueryCache` (`LASTARC_REDIS_URL`, bounded RESP3 `CacheConfig`, 2-hit admission gate, O(1) `{prefix}:catalog:epoch` invalidation, fail-open).

- **Source Files**:
  - [`src/lastarctoolkit/web/backend/apis/caching.py`](../../src/lastarctoolkit/web/backend/apis/caching.py)
  - [`src/lastarctoolkit/web/backend/apis/query_cache.py`](../../src/lastarctoolkit/web/backend/apis/query_cache.py)
  - [`src/lastarctoolkit/shared/settings.py`](../../src/lastarctoolkit/shared/settings.py)
  - [`src/lastarctoolkit/web/backend/app.py`](../../src/lastarctoolkit/web/backend/app.py)
  - [`.env.example`](../../.env.example) | [`compose.yml`](../../compose.yml)
  - [`.agents/skills/redis-query-cache/SKILL.md`](../../.agents/skills/redis-query-cache/SKILL.md)
