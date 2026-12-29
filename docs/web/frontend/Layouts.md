# Layouts

## Root Layout

- Configured as a static client-rendered SPA (`ssr = false`, `prerender = false` in [`+layout.ts`](../../../src/lastarctoolkit/web/frontend/src/routes/+layout.ts)).
- **Sticky Top Header ([`NavMenu.svelte`](../../../src/lastarctoolkit/web/frontend/src/lib/components/NavMenu.svelte))**:
  - Brand identity (`Last Arc Nexus`).
  - **Compendium** mega-menu grouped by domain (`Character Options`, `Equipment & Relics`, `Allies & Adversaries`).
  - Top-level navigation links for **Characters** (`/characters`), **Encounter Builder** (`/encounters`), and **Campaigns** (`/campaigns`).
  - **Auth Controls ([`AuthSheet.svelte`](../../../src/lastarctoolkit/web/frontend/src/lib/auth/AuthSheet.svelte))**: Sign-in / Sign-up sheet trigger when logged out; active user badge and Sign-out action when authenticated.
  - **Vault Backup ([`VaultBackupSheet.svelte`](../../../src/lastarctoolkit/web/frontend/src/lib/storage/VaultBackupSheet.svelte))**: Local-first character vault export/import controls.
  - **Theme Toggle**: Persists light/dark mode in `localStorage` and syncs `.dark` / `data-theme`.
- **Notifications & Fallback**: Global Sonner toaster and custom offline/error page ([`+error.svelte`](../../../src/lastarctoolkit/web/frontend/src/routes/+error.svelte)).

## Source Files

- [`src/lastarctoolkit/web/frontend/src/app.html`](../../../src/lastarctoolkit/web/frontend/src/app.html)
- [`src/lastarctoolkit/web/frontend/src/hooks.client.ts`](../../../src/lastarctoolkit/web/frontend/src/hooks.client.ts)
- [`src/lastarctoolkit/web/frontend/src/routes/+layout.svelte`](../../../src/lastarctoolkit/web/frontend/src/routes/+layout.svelte)
- [`src/lastarctoolkit/web/frontend/src/routes/+layout.ts`](../../../src/lastarctoolkit/web/frontend/src/routes/+layout.ts)
- [`src/lastarctoolkit/web/frontend/src/routes/layout.css`](../../../src/lastarctoolkit/web/frontend/src/routes/layout.css)
- [`src/lastarctoolkit/web/frontend/src/routes/+error.svelte`](../../../src/lastarctoolkit/web/frontend/src/routes/+error.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/components/NavMenu.svelte`](../../../src/lastarctoolkit/web/frontend/src/lib/components/NavMenu.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/auth/AuthSheet.svelte`](../../../src/lastarctoolkit/web/frontend/src/lib/auth/AuthSheet.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/storage/VaultBackupSheet.svelte`](../../../src/lastarctoolkit/web/frontend/src/lib/storage/VaultBackupSheet.svelte)
- [`src/lastarctoolkit/web/frontend/src/lib/constants.ts`](../../../src/lastarctoolkit/web/frontend/src/lib/constants.ts)
