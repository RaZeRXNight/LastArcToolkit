# Compendium

Stub overview for the multi-book Compendium browser, item detail views, and High Arcana compatibility explorer.

## Web Interface

- **Browser (`/compendium`)**: Viewport-locked desktop Left Category & Facets Split Rail (`Card`-separated domain-grouped categories + `Sources` selector + collapsible category-specific facets) and a matching mobile/tablet left slide-over `Sheet` drawer (`Browse & Filters`), streamlined search/sort/view toolbar, endless scrolling in the full-width table body and card grid, URL history synchronization, and a unified right-hand slide-over detail `Sheet` across desktop and mobile viewports.
- **Standalone Item Pages (`/compendium/[type]/[item]`)**: Dedicated dossier views for Bestiary entries (with ranged/thrown attack range bands), Magick spells (including High Arcana compatibility), and editorial dossiers for classes, races, skills, technicks, performances, and equipage (including weapon range bands and Shield Block / size rules).

### Frontend Source Files

- **Routes**:
  - [`src/lastarctoolkit/web/frontend/src/routes/compendium/+page.svelte`](../../src/lastarctoolkit/web/frontend/src/routes/compendium/+page.svelte)
  - [`src/lastarctoolkit/web/frontend/src/routes/compendium/+page.ts`](../../src/lastarctoolkit/web/frontend/src/routes/compendium/+page.ts)
  - [`src/lastarctoolkit/web/frontend/src/routes/compendium/[type]/[item]/+page.svelte`](../../src/lastarctoolkit/web/frontend/src/routes/compendium/%5Btype%5D/%5Bitem%5D/+page.svelte)
  - [`src/lastarctoolkit/web/frontend/src/routes/compendium/[type]/[item]/+page.ts`](../../src/lastarctoolkit/web/frontend/src/routes/compendium/%5Btype%5D/%5Bitem%5D/+page.ts)
- **Browser & State**:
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
  - [`src/lastarctoolkit/web/frontend/src/lib/constants.ts`](../../src/lastarctoolkit/web/frontend/src/lib/constants.ts)
- **Category Detail Renderers**:
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/detail/DetailPrimitives.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/detail/DetailPrimitives.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/detail/ClassDetail.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/detail/ClassDetail.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/detail/EquipageDetail.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/detail/EquipageDetail.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/detail/MagickDetail.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/detail/MagickDetail.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/detail/MonsterDetail.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/detail/MonsterDetail.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/detail/PerformanceDetail.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/detail/PerformanceDetail.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/detail/RaceDetail.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/detail/RaceDetail.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/detail/SkillDetail.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/detail/SkillDetail.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/detail/TechnickDetail.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/detail/TechnickDetail.svelte)
- **Standalone Item Dossiers**:
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/item/CompendiumItemPage.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/item/CompendiumItemPage.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/item/BestiaryItemView.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/item/BestiaryItemView.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/item/EditorialDossierView.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/item/EditorialDossierView.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/compendium/item/MagickItemView.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/compendium/item/MagickItemView.svelte)
- **Shared Rule Displays**:
  - [`src/lastarctoolkit/web/frontend/src/lib/shared/weaponRanges.ts`](../../src/lastarctoolkit/web/frontend/src/lib/shared/weaponRanges.ts)
  - [`src/lastarctoolkit/web/frontend/src/lib/shared/WeaponRangeDisplay.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/shared/WeaponRangeDisplay.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/shared/ShieldRulesDisplay.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/shared/ShieldRulesDisplay.svelte)
  - [`src/lastarctoolkit/web/frontend/src/lib/shared/scrollLinks.ts`](../../src/lastarctoolkit/web/frontend/src/lib/shared/scrollLinks.ts)

## Backend Logic & API

- **API Router**: [`src/lastarctoolkit/web/backend/apis/compendium.py`](../../src/lastarctoolkit/web/backend/apis/compendium.py) (prefix `/v1/api`)
  - `GET /v1/api/query/schema` — Pagination bounds, supported `ElementType` keys, allowed filters, and sort fields.
  - `GET /v1/api/query` — Paginated, filtered, and sorted rulebook queries (including `classes` with `class_tier` and `aeons`) with pre-cache parameter validation and weak ETags / query caching (`caching.py`, `query_cache.py`).
  - `GET /v1/api/compendium/high-arcana/compatibility` — High Arcana / Magick spell compatibility matrix.
  - `GET /v1/api/compendium/{element_type}/{identifier}` — Single-entry detail payload with cross-referenced related items.
- **Shared Logic**:
  - [`src/lastarctoolkit/shared/database_query.py`](../../src/lastarctoolkit/shared/database_query.py)
  - [`src/lastarctoolkit/shared/constants.py`](../../src/lastarctoolkit/shared/constants.py)
  - [`src/lastarctoolkit/shared/high_arcana_logic.py`](../../src/lastarctoolkit/shared/high_arcana_logic.py)
  - [`src/lastarctoolkit/web/backend/apis/caching.py`](../../src/lastarctoolkit/web/backend/apis/caching.py)
  - [`src/lastarctoolkit/web/backend/apis/query_cache.py`](../../src/lastarctoolkit/web/backend/apis/query_cache.py)

## Database Dependencies

Compendium queries read all canonical rulebook tables and exclude empty placeholder reference stubs by default:

- Schema: [Book Models](../database/book-models.md)
- Queries: [Database Query Layer](../database/queries.md) ([`compendium_item.py`](../../src/lastarctoolkit/database/query/compendium_item.py))
