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

## Server-Side HTTP Caching

Computes deterministic catalog fingerprints from imported [`Book`](../database/book-models.md#books) timestamps and emits weak ETags / `Cache-Control` headers for read-only compendium and static SPA responses.

- **Source Files**:
  - [`src/lastarctoolkit/web/backend/apis/caching.py`](../../src/lastarctoolkit/web/backend/apis/caching.py)
  - [`src/lastarctoolkit/web/backend/app.py`](../../src/lastarctoolkit/web/backend/app.py)
