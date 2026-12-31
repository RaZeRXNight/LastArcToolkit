# Web Module

System-by-system map of the FastAPI backend ([`src/lastarctoolkit/web/backend/`](../../src/lastarctoolkit/web/backend/__init__.py)) and Svelte 5 SPA frontend ([`src/lastarctoolkit/web/frontend/`](../../src/lastarctoolkit/web/frontend/package.json)).

## Backend Application & HTTP Caching

Mounts all `/v1/api` routers, configures CORS and GZip middleware, gates OpenAPI routes on debug mode, provides weak-ETag / `Cache-Control` helpers for read-only rulebook endpoints, and serves the built SPA from `frontend/dist/`.

- **Docs**: [Backend API](../web/backend/api.md) | [Database Overview](../database/README.md)
- **Source Files**:
  - [`src/lastarctoolkit/web/__init__.py`](../../src/lastarctoolkit/web/__init__.py)
  - [`src/lastarctoolkit/web/backend/__init__.py`](../../src/lastarctoolkit/web/backend/__init__.py)
  - [`src/lastarctoolkit/web/backend/app.py`](../../src/lastarctoolkit/web/backend/app.py)
  - [`src/lastarctoolkit/web/backend/apis/__init__.py`](../../src/lastarctoolkit/web/backend/apis/__init__.py)
  - [`src/lastarctoolkit/web/backend/apis/caching.py`](../../src/lastarctoolkit/web/backend/apis/caching.py)
  - [`src/lastarctoolkit/web/backend/apis/query_cache.py`](../../src/lastarctoolkit/web/backend/apis/query_cache.py)

## Frontend Shell, Layouts & Landing

Client-rendered SvelteKit application shell (`ssr = false`), global navigation header, theme/toast wiring, landing page, and offline/error fallback views.

- **Docs**: [Layouts](../web/frontend/Layouts.md) | [Pages](../web/frontend/pages/Pages.md)
- **Source Files**:
  - [`src/lastarctoolkit/web/frontend/vite.config.ts`](../../src/lastarctoolkit/web/frontend/vite.config.ts)
  - [`src/lastarctoolkit/web/frontend/src/app.html`](../../src/lastarctoolkit/web/frontend/src/app.html)
  - [`src/lastarctoolkit/web/frontend/src/app.d.ts`](../../src/lastarctoolkit/web/frontend/src/app.d.ts)
  - [`src/lastarctoolkit/web/frontend/src/hooks.client.ts`](../../src/lastarctoolkit/web/frontend/src/hooks.client.ts)
  - [`src/lastarctoolkit/web/frontend/src/routes/+layout.svelte`](../../src/lastarctoolkit/web/frontend/src/routes/+layout.svelte)
  - [`src/lastarctoolkit/web/frontend/src/routes/+layout.ts`](../../src/lastarctoolkit/web/frontend/src/routes/+layout.ts)
  - [`src/lastarctoolkit/web/frontend/src/css/index.css`](../../src/lastarctoolkit/web/frontend/src/css/index.css) (`tokens.css`, `base.css`, `layout/*`, `components/*`, `lib/*`)
  - [`src/lastarctoolkit/web/frontend/src/routes/+page.svelte`](../../src/lastarctoolkit/web/frontend/src/routes/+page.svelte)
  - [`src/lastarctoolkit/web/frontend/src/routes/+error.svelte`](../../src/lastarctoolkit/web/frontend/src/routes/+error.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/components/NavMenu.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/components/NavMenu.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/landing/LandingPage.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/landing/LandingPage.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/constants.ts`](../../src/lastarctoolkit/web/frontend/src/lib/constants.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/utils.ts`](../../src/lastarctoolkit/web/frontend/src/lib/utils.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/index.ts`](../../src/lastarctoolkit/web/frontend/src/lib/index.ts)

## Frontend Shared Rules & Dialogs

Cross-feature frontend helpers and UI primitives shared across the Compendium, Characters, Campaigns, Encounters, and Vault: Last Arc weapon range band calculations/tables, Equipage tab filtering, active Shield Block rule summaries, and reusable destructive-action confirmation dialogs.

- **Used By**: [Compendium](../web/Compendium.md) | [Characters](../web/Characters.md) | [Campaign](../web/Campaign.md) | [Encounter Builder](../web/EncounterBuilder.md) | [Offline Storage & Caching](../web/OfflineStorage.md)
- **Source Files**:
  - [`src/lastarctoolkit/web/frontend/src/lib/shared/index.ts`](../../src/lastarctoolkit/web/frontend/src/lib/shared/index.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/shared/weaponRanges.ts`](../../src/lastarctoolkit/web/frontend/src/lib/shared/weaponRanges.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/shared/WeaponRangeDisplay.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/shared/WeaponRangeDisplay.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/shared/WeaponRangeReferenceTable.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/shared/WeaponRangeReferenceTable.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/shared/equipageFilters.ts`](../../src/lastarctoolkit/web/frontend/src/lib/shared/equipageFilters.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/shared/ShieldRulesDisplay.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/shared/ShieldRulesDisplay.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/shared/ConfirmActionDialog.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/shared/ConfirmActionDialog.svelte)

## Authentication

BetterAuth-compatible email/password sign-up, sign-in, sign-out, HTTP-only session cookie & bearer token resolution, and reactive frontend auth state.

- **Docs**: [Auth](../web/Auth.md) | [Web Models — Auth](../database/web-models.md#auth) | [Database Queries](../database/queries.md#web-entity-queries)
- **Backend**:
  - [`src/lastarctoolkit/web/backend/apis/auth.py`](../../src/lastarctoolkit/web/backend/apis/auth.py)
- **Frontend**:
  - [`src/lastarctoolkit/web/frontend/src/lib/auth/client.svelte.ts`](../../src/lastarctoolkit/web/frontend/src/lib/auth/client.svelte.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/auth/AuthSheet.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/auth/AuthSheet.svelte)

## Compendium

Multi-book rulebook reference browser (`/compendium`), standalone item dossier pages (`/compendium/[type]/[item]`), URL-synced filters/sorting, source-book toggles, and High Arcana spell compatibility checks.

- **Docs**: [Compendium](../web/Compendium.md) | [Book Models](../database/book-models.md) | [Database Queries](../database/queries.md) | [Shared Module](./shared.md)
- **Backend**:
  - [`src/lastarctoolkit/web/backend/apis/compendium.py`](../../src/lastarctoolkit/web/backend/apis/compendium.py)
- **Frontend Routes**:
  - [`src/lastarctoolkit/web/frontend/src/routes/compendium/+page.svelte`](../../src/lastarctoolkit/web/frontend/src/routes/compendium/+page.svelte)
  - [`src/lastarctoolkit/web/frontend/src/routes/compendium/+page.ts`](../../src/lastarctoolkit/web/frontend/src/routes/compendium/+page.ts)
  - [`src/lastarctoolkit/web/frontend/src/routes/compendium/[type]/[item]/+page.svelte`](../../src/lastarctoolkit/web/frontend/src/routes/compendium/%5Btype%5D/%5Bitem%5D/+page.svelte)
  - [`src/lastarctoolkit/web/frontend/src/routes/compendium/[type]/[item]/+page.ts`](../../src/lastarctoolkit/web/frontend/src/routes/compendium/%5Btype%5D/%5Bitem%5D/+page.ts)
- **Frontend Browser & State**:
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumPage.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumPage.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumCategoryRail.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumCategoryRail.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumToolbar.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumToolbar.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumSourcesPopover.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumSourcesPopover.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumTable.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumTable.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumCardGrid.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumCardGrid.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumDetail.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumDetail.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumItemLink.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/CompendiumItemLink.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/types.ts`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/types.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/url-state.ts`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/url-state.ts)
- **Frontend Detail & Item Views**:
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/detail/DetailPrimitives.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/detail/DetailPrimitives.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/detail/ClassDetail.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/detail/ClassDetail.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/detail/EquipageDetail.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/detail/EquipageDetail.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/detail/MagickDetail.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/detail/MagickDetail.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/detail/MonsterDetail.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/detail/MonsterDetail.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/detail/PerformanceDetail.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/detail/PerformanceDetail.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/detail/RaceDetail.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/detail/RaceDetail.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/detail/SkillDetail.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/detail/SkillDetail.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/detail/TechnickDetail.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/detail/TechnickDetail.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/item/CompendiumItemPage.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/item/CompendiumItemPage.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/item/BestiaryItemView.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/item/BestiaryItemView.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/item/EditorialDossierView.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/item/EditorialDossierView.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/item/MagickItemView.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/item/MagickItemView.svelte)

## Campaigns

Campaign dashboard (`/campaigns`) managing enabled source books, party character rosters, and linked encounters.

- **Docs**: [Campaign](../web/Campaign.md) | [Web Models — Campaigns](../database/web-models.md#campaigns) | [Database Queries](../database/queries.md#web-entity-queries)
- **Backend**:
  - [`src/lastarctoolkit/web/backend/apis/campaigns.py`](../../src/lastarctoolkit/web/backend/apis/campaigns.py)
- **Frontend**:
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

## Characters (Directory, Builder & Living Sheet)

Hero directory (`/characters`), guided 10-step character builder (`/characters/builder`), and live play character sheet (`/characters/sheet`) with Last Arc derived math, effects evaluation, equipment slot replacement, and extra actions.

- **Docs**: [Characters](../web/Characters.md) | [Web Models — Characters](../database/web-models.md#characters) | [Shared Module](./shared.md#character-rules-and-effects-engine)
- **Backend**:
  - [`src/lastarctoolkit/web/backend/apis/characters.py`](../../src/lastarctoolkit/web/backend/apis/characters.py)
- **Frontend Routes**:
  - [`src/lastarctoolkit/web/frontend/src/routes/characters/+page.svelte`](../../src/lastarctoolkit/web/frontend/src/routes/characters/+page.svelte)
  - [`src/lastarctoolkit/web/frontend/src/routes/characters/+page.ts`](../../src/lastarctoolkit/web/frontend/src/routes/characters/+page.ts)
  - [`src/lastarctoolkit/web/frontend/src/routes/characters/builder/+page.svelte`](../../src/lastarctoolkit/web/frontend/src/routes/characters/builder/+page.svelte)
  - [`src/lastarctoolkit/web/frontend/src/routes/characters/builder/+page.ts`](../../src/lastarctoolkit/web/frontend/src/routes/characters/builder/+page.ts)
  - [`src/lastarctoolkit/web/frontend/src/routes/characters/sheet/+page.svelte`](../../src/lastarctoolkit/web/frontend/src/routes/characters/sheet/+page.svelte)
  - [`src/lastarctoolkit/web/frontend/src/routes/characters/sheet/+page.ts`](../../src/lastarctoolkit/web/frontend/src/routes/characters/sheet/+page.ts)
- **Frontend Directory & Shared Helpers**:
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/CharactersPage.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/CharactersPage.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/CompendiumEntrySheet.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/CompendiumEntrySheet.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/DeleteCharacterDialog.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/DeleteCharacterDialog.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/EquipSlotReplaceDialog.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/EquipSlotReplaceDialog.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/calculator.ts`](../../src/lastarctoolkit/web/frontend/src/lib/characters/calculator.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/effects.ts`](../../src/lastarctoolkit/web/frontend/src/lib/characters/effects.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/equipSlots.ts`](../../src/lastarctoolkit/web/frontend/src/lib/characters/equipSlots.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/extraActions.ts`](../../src/lastarctoolkit/web/frontend/src/lib/characters/extraActions.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/features.ts`](../../src/lastarctoolkit/web/frontend/src/lib/characters/features.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sourceScope.ts`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sourceScope.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/types.ts`](../../src/lastarctoolkit/web/frontend/src/lib/characters/types.ts)
- **Frontend Builder**:
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/builder/CharacterBuilderPage.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/builder/CharacterBuilderPage.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderMobileControls.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderMobileControls.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderTabletHeader.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderTabletHeader.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderStepRail.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderStepRail.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderSummarySidebar.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderSummarySidebar.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderStepGenerateAssign.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderStepGenerateAssign.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderStepRaceClass.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderStepRaceClass.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderStepStatsSkills.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderStepStatsSkills.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderStepTechnicksTalents.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderStepTechnicksTalents.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderStepEquipmentBio.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/builder/BuilderStepEquipmentBio.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/builder/ClassLevelControls.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/builder/ClassLevelControls.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/builder/classAllocation.ts`](../../src/lastarctoolkit/web/frontend/src/lib/characters/builder/classAllocation.ts)
- **Frontend Living Sheet**:
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/CharacterSheetPage.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/CharacterSheetPage.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetSidebar.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetSidebar.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetMobileHeader.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetMobileHeader.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetMobileBottomNav.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetMobileBottomNav.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetVitalsDrawers.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetVitalsDrawers.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetCombatTab.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetCombatTab.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetExtraActionsTab.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetExtraActionsTab.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetEquipageTab.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetEquipageTab.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetMagickTab.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetMagickTab.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetAeonsTab.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetAeonsTab.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetTalentsTechnicksTab.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetTalentsTechnicksTab.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetBioTab.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/SheetBioTab.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/characters/sheet/BuyEquipmentSheet.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/characters/sheet/BuyEquipmentSheet.svelte)

## Encounter Builder & Live Tracker

Tactical encounter planner and initiative combat tracker (`/encounters`) implementing Last Arc APL/CR balance math, lowest-die initiative order, and optimistic concurrency updates.

- **Docs**: [Encounter Builder](../web/EncounterBuilder.md) | [Web Models — Encounters](../database/web-models.md#encounters) | [Shared Module](./shared.md#encounter-rules-and-initiative)
- **Backend**:
  - [`src/lastarctoolkit/web/backend/apis/encounters.py`](../../src/lastarctoolkit/web/backend/apis/encounters.py)
- **Frontend**:
  - [`src/lastarctoolkit/web/frontend/src/routes/encounters/+page.svelte`](../../src/lastarctoolkit/web/frontend/src/routes/encounters/+page.svelte)
  - [`src/lastarctoolkit/web/frontend/src/routes/encounters/+page.ts`](../../src/lastarctoolkit/web/frontend/src/routes/encounters/+page.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterBuilderPage.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterBuilderPage.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterBestiaryBrowser.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterBestiaryBrowser.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterDetails.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterDetails.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterDifficultyBanner.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterDifficultyBanner.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterRosterPanel.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterRosterPanel.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterTracker.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/encounters/EncounterTracker.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/encounters/tracker/CombatantCard.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/encounters/tracker/CombatantCard.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/encounters/calculator.ts`](../../src/lastarctoolkit/web/frontend/src/lib/encounters/calculator.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/encounters/types.ts`](../../src/lastarctoolkit/web/frontend/src/lib/encounters/types.ts)

## Local Storage, Offline Vault & Client Caching

Local-first persistence for characters and encounters (IndexedDB with `localStorage` mirror and JSON backup/restore), bounded LRU/TTL client query cache, and API offline detection.

- **Docs**: [Offline Storage & Caching](../web/OfflineStorage.md)
- **Frontend**:
  - [`src/lastarctoolkit/web/frontend/src/lib/storage/vaultDb.ts`](../../src/lastarctoolkit/web/frontend/src/lib/storage/vaultDb.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/storage/characterVault.svelte.ts`](../../src/lastarctoolkit/web/frontend/src/lib/storage/characterVault.svelte.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/storage/backup.ts`](../../src/lastarctoolkit/web/frontend/src/lib/storage/backup.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/storage/VaultBackupSheet.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/storage/VaultBackupSheet.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/storage/types.ts`](../../src/lastarctoolkit/web/frontend/src/lib/storage/types.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/cache/queryCache.ts`](../../src/lastarctoolkit/web/frontend/src/lib/cache/queryCache.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/api/status.svelte.ts`](../../src/lastarctoolkit/web/frontend/src/lib/api/status.svelte.ts)
