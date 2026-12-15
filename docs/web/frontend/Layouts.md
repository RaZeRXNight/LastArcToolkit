# Layouts

## Root Layout (`src/lastarctoolkit/web/frontend/src/routes/+layout.svelte`)

- Configured as a static client-rendered SPA (`ssr = false`, `prerender = false` in `+layout.ts`).
- **Sticky Top Header**:
  - Brand identity (`Last Arc Nexus`).
  - **Compendium** mega-menu grouped by domain (`Character Options`, `Equipment & Relics`, `Allies & Adversaries`).
  - Top-level navigation links for **Characters** (`/characters`), **Encounter Builder** (`/encounters`), and **Campaigns** (`/campaigns`).
  - **Auth Controls**: Sign-in / Sign-up modal trigger when logged out; active user badge and Sign-out action when authenticated.
  - **Theme Toggle**: Persists light/dark mode in `localStorage` and syncs `.dark` / `data-theme`.
