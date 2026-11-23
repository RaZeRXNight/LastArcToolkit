<script lang="ts">
	import * as Alert from '#lib/components/ui/alert/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Empty from '#lib/components/ui/empty/index.js';
	import * as Sheet from '#lib/components/ui/sheet/index.js';
	import { cn } from '#lib/utils.js';
	import { afterNavigate, goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import {
		AlertCircleIcon,
		ArrowLeft01Icon,
		ArrowRight01Icon,
		RefreshIcon,
		Search01Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { onMount } from 'svelte';
	import CompendiumCardGrid from './CompendiumCardGrid.svelte';
	import CompendiumDetail from './CompendiumDetail.svelte';
	import CompendiumTable from './CompendiumTable.svelte';
	import CompendiumToolbar from './CompendiumToolbar.svelte';
	import { CATEGORY_MAP, COMPENDIUM_CATEGORIES, PAGE_SIZE } from '#lib/constants.js';
	import {
		fetchCompendium,
		getEntryKey,
		isElementType,
		type CompendiumEntry,
		type ElementType
	} from './types.js';

	let activeType = $state<ElementType>('monsters');
	let searchQuery = $state('');
	let filters = $state<Record<string, string>>({});
	let sortBy = $state('name');
	let sortOrder = $state<'asc' | 'desc'>('asc');
	let offset = $state(0);
	let viewMode = $state<'table' | 'cards'>(
		typeof window !== 'undefined' && window.matchMedia('(max-width: 767px)').matches
			? 'cards'
			: 'table'
	);
	let userSelectedViewMode = false;
	let filtersOpen = $state(false);

	// Use $state.raw for API payloads since they are replaced wholesale
	let entries = $state.raw<CompendiumEntry[]>([]);
	let loading = $state(true);
	let initialized = $state(false);
	let errorMessage = $state<string | null>(null);

	let selectedKey = $state<string | null>(null);
	let mobileSheetOpen = $state(false);

	let activeCategory = $derived(CATEGORY_MAP[activeType]);

	let activeFilterList = $derived.by(() => {
		const list: { key: string; label: string; value: string; displayValue: string }[] = [];
		for (const def of activeCategory.filters) {
			const val = filters[def.key]?.trim();
			if (val) {
				const optLabel = def.options?.find((o) => o.value === val)?.label ?? val;
				list.push({ key: def.key, label: def.label, value: val, displayValue: optLabel });
			}
		}
		return list;
	});

	let selectedEntry = $derived.by(() => {
		if (!selectedKey) return null;
		return entries.find((item) => getEntryKey(activeType, item) === selectedKey) ?? null;
	});

	let abortController: AbortController | null = null;
	let debounceTimer: ReturnType<typeof setTimeout> | null = null;
	let syncingUrlCount = 0;
	let isMounted = true;
	let queryRevision = 0;
	let pendingPreferredItem: string | null = null;
	let pendingSyncTargets: Record<string, number> = {};
	let needsUrlReapply = false;

	function invalidatePendingQuery(clearPreferred = true) {
		queryRevision += 1;
		if (clearPreferred) {
			pendingPreferredItem = null;
		}
		abortController?.abort();
		abortController = null;
		if (debounceTimer) {
			clearTimeout(debounceTimer);
			debounceTimer = null;
		}
	}

	function syncUrlState(replace = true) {
		if (!isMounted || typeof window === 'undefined') return;
		const url = new URL(window.location.href);
		url.searchParams.set('type', activeType);

		if (searchQuery.trim()) url.searchParams.set('query', searchQuery.trim());
		else url.searchParams.delete('query');

		if (sortBy !== 'name') url.searchParams.set('sort_by', sortBy);
		else url.searchParams.delete('sort_by');

		if (sortOrder !== 'asc') url.searchParams.set('sort_order', sortOrder);
		else url.searchParams.delete('sort_order');

		for (const cat of COMPENDIUM_CATEGORIES) {
			for (const f of cat.filters) {
				url.searchParams.delete(f.key);
			}
		}
		for (const { key, value } of activeFilterList) {
			url.searchParams.set(key, value);
		}

		if (selectedEntry) url.searchParams.set('item', selectedEntry.name);
		else url.searchParams.delete('item');

		const queryString = url.searchParams.toString();
		const target = resolve(queryString ? `/compendium?${queryString}` : '/compendium');
		if (target === `${window.location.pathname}${window.location.search}`) return;

		syncingUrlCount += 1;
		pendingSyncTargets[target] = (pendingSyncTargets[target] ?? 0) + 1;
		void goto(target, { replace, reset: false })
			.catch((err) => {
				if (!isMounted) return;
				const currentLocation = `${window.location.pathname}${window.location.search}`;
				const wasSuperseded =
					syncingUrlCount > 1 ||
					needsUrlReapply ||
					currentLocation !== target ||
					(err instanceof DOMException && err.name === 'AbortError');
				if (!wasSuperseded) {
					errorMessage =
						err instanceof Error ? err.message : 'Unable to synchronize URL navigation.';
				}
			})
			.finally(() => {
				if (pendingSyncTargets[target] && pendingSyncTargets[target] > 1) {
					pendingSyncTargets[target] -= 1;
				} else {
					delete pendingSyncTargets[target];
				}
				syncingUrlCount -= 1;
				if (syncingUrlCount === 0 && isMounted && typeof window !== 'undefined') {
					const currentLocation = `${window.location.pathname}${window.location.search}`;
					if (needsUrlReapply || currentLocation !== target) {
						needsUrlReapply = false;
						applyUrlParams();
					}
				}
			});
	}

	async function loadEntries(preferredItemName?: string | null) {
		if (preferredItemName !== undefined) {
			pendingPreferredItem = preferredItemName;
		}
		const targetPreferredItem = pendingPreferredItem;

		abortController?.abort();
		const controller = new AbortController();
		abortController = controller;
		const startRevision = queryRevision;

		loading = true;

		try {
			const response = await fetchCompendium(
				{
					type: activeType,
					query: searchQuery,
					filters,
					sort_by: sortBy,
					sort_order: sortOrder,
					limit: PAGE_SIZE,
					offset
				},
				controller.signal
			);

			if (controller.signal.aborted || startRevision !== queryRevision || !isMounted) return;

			errorMessage = null;
			entries = response.results;

			if (targetPreferredItem) {
				let match = response.results.find(
					(r) => r.name.toLowerCase() === targetPreferredItem.toLowerCase()
				);
				if (!match && !searchQuery.trim()) {
					const fallbackResponse = await fetchCompendium(
						{
							type: activeType,
							query: targetPreferredItem,
							filters,
							sort_by: sortBy,
							sort_order: sortOrder,
							limit: PAGE_SIZE,
							offset: 0
						},
						controller.signal
					);
					if (controller.signal.aborted || startRevision !== queryRevision || !isMounted) return;
					match = fallbackResponse.results.find(
						(r) => r.name.toLowerCase() === targetPreferredItem.toLowerCase()
					);
					if (match) {
						searchQuery = targetPreferredItem;
						entries = fallbackResponse.results;
					}
				}
				selectedKey = match ? getEntryKey(activeType, match) : null;
				if (typeof window !== 'undefined' && window.innerWidth < 1024) {
					mobileSheetOpen = Boolean(match);
				}
			} else if (selectedKey) {
				const stillPresent = response.results.some(
					(r) => getEntryKey(activeType, r) === selectedKey
				);
				if (!stillPresent) {
					selectedKey = null;
				}
			}

			pendingPreferredItem = null;
			syncUrlState(true);
		} catch (err) {
			if (err instanceof DOMException && err.name === 'AbortError') return;
			if (startRevision !== queryRevision || !isMounted) return;
			errorMessage = err instanceof Error ? err.message : 'Unable to load compendium entries.';
		} finally {
			if (abortController === controller) {
				loading = false;
				initialized = true;
			}
		}
	}

	function scheduleLoad() {
		invalidatePendingQuery(true);
		debounceTimer = setTimeout(() => {
			debounceTimer = null;
			offset = 0;
			void loadEntries(null);
		}, 220);
	}

	function selectCategory(nextType: ElementType, targetItemName?: string) {
		invalidatePendingQuery(true);
		if (activeType !== nextType) {
			entries = [];
			selectedKey = null;
		}
		activeType = nextType;
		filters = {};
		filtersOpen = false;
		searchQuery = targetItemName ?? '';
		offset = 0;

		const validSort = CATEGORY_MAP[nextType].sortFields.some((s) => s.value === sortBy);
		if (!validSort) {
			sortBy = 'name';
		}

		void loadEntries(targetItemName ?? null);
	}

	function handleSelectEntry(entry: CompendiumEntry) {
		selectedKey = getEntryKey(activeType, entry);
		if (typeof window !== 'undefined' && window.innerWidth < 1024) {
			mobileSheetOpen = true;
		}
		syncUrlState(true);
	}

	function updateFilter(key: string, value: string, immediate = false) {
		filters[key] = value;
		if (immediate) {
			invalidatePendingQuery(true);
			offset = 0;
			void loadEntries(null);
		} else {
			scheduleLoad();
		}
	}

	function clearSearch() {
		invalidatePendingQuery(true);
		searchQuery = '';
		offset = 0;
		void loadEntries(null);
	}

	function clearAllFilters() {
		invalidatePendingQuery(true);
		searchQuery = '';
		filters = {};
		offset = 0;
		void loadEntries(null);
	}

	function toggleSortColumn(field: string) {
		const supported = activeCategory.sortFields.some((s) => s.value === field);
		if (!supported) return;
		invalidatePendingQuery(true);
		if (sortBy === field) {
			sortOrder = sortOrder === 'asc' ? 'desc' : 'asc';
		} else {
			sortBy = field;
			sortOrder = 'asc';
		}
		offset = 0;
		void loadEntries(null);
	}

	function applyUrlParams() {
		if (typeof window === 'undefined') return;
		invalidatePendingQuery(true);
		const params = new URLSearchParams(window.location.search);
		const urlType = params.get('type');
		const nextType: ElementType = isElementType(urlType) ? urlType : 'monsters';
		if (activeType !== nextType) {
			entries = [];
			selectedKey = null;
		}
		activeType = nextType;
		searchQuery = params.get('query') ?? '';
		offset = 0;

		const urlSort = params.get('sort_by');
		if (urlSort && CATEGORY_MAP[activeType].sortFields.some((s) => s.value === urlSort)) {
			sortBy = urlSort;
		} else {
			sortBy = 'name';
		}
		const urlOrder = params.get('sort_order');
		if (urlOrder === 'asc' || urlOrder === 'desc') {
			sortOrder = urlOrder;
		} else {
			sortOrder = 'asc';
		}

		const nextFilters: Record<string, string> = {};
		for (const def of CATEGORY_MAP[activeType].filters) {
			const val = params.get(def.key);
			if (val) nextFilters[def.key] = val;
		}
		filters = nextFilters;
		filtersOpen = Object.keys(nextFilters).length > 0;

		const initialItem = params.get('item');
		if (!initialItem) {
			selectedKey = null;
			mobileSheetOpen = false;
		}
		void loadEntries(initialItem);
	}

	afterNavigate(() => {
		if (typeof window === 'undefined') return;
		const currentLocation = `${window.location.pathname}${window.location.search}`;
		if (syncingUrlCount > 0) {
			if (!pendingSyncTargets[currentLocation]) {
				needsUrlReapply = true;
			}
			return;
		}
		needsUrlReapply = false;
		applyUrlParams();
	});

	onMount(() => {
		isMounted = true;
		const mediaQuery = window.matchMedia('(max-width: 767px)');
		if (!userSelectedViewMode) {
			viewMode = mediaQuery.matches ? 'cards' : 'table';
		}
		const handleMediaChange = (e: MediaQueryListEvent) => {
			if (!userSelectedViewMode) {
				viewMode = e.matches ? 'cards' : 'table';
			}
		};
		mediaQuery.addEventListener('change', handleMediaChange);
		return () => {
			isMounted = false;
			invalidatePendingQuery(true);
			mediaQuery.removeEventListener('change', handleMediaChange);
		};
	});
</script>

<svelte:head>
	<title>{activeCategory.label} — Last Arc Toolkit Compendium</title>
</svelte:head>

<main class="mx-auto flex max-w-7xl flex-col gap-6 px-4 py-6 sm:px-6">
	<CompendiumToolbar
		{activeType}
		{activeCategory}
		entryCount={entries.length}
		{searchQuery}
		{filters}
		bind:filtersOpen
		{activeFilterList}
		{sortBy}
		{sortOrder}
		bind:viewMode
		onViewModeChange={(mode) => {
			userSelectedViewMode = true;
			viewMode = mode;
		}}
		onSelectCategory={(type) => selectCategory(type)}
		onSearchInput={(value) => {
			searchQuery = value;
			scheduleLoad();
		}}
		onSortByChange={(val) => {
			invalidatePendingQuery(true);
			sortBy = val;
			offset = 0;
			void loadEntries(null);
		}}
		onToggleSortOrder={() => {
			invalidatePendingQuery(true);
			sortOrder = sortOrder === 'asc' ? 'desc' : 'asc';
			offset = 0;
			void loadEntries(null);
		}}
		onUpdateFilter={updateFilter}
		onClearSearch={clearSearch}
		onClearAllFilters={clearAllFilters}
	/>

	<!-- Error State -->
	{#if errorMessage}
		<Alert.Root variant="destructive">
			<HugeiconsIcon icon={AlertCircleIcon} strokeWidth={2} />
			<Alert.Title>Failed to query compendium</Alert.Title>
			<Alert.Description class="flex flex-wrap items-center justify-between gap-2">
				<span>{errorMessage}</span>
				<Button variant="outline" size="xs" disabled={loading} onclick={() => void loadEntries()}>
					Retry
				</Button>
			</Alert.Description>
		</Alert.Root>
	{/if}

	<!-- Main Split Content Area: Browser List + Sticky Stat-Block Reader -->
	<div
		class={cn(
			'grid grid-cols-1 items-start gap-6',
			selectedEntry && 'lg:grid-cols-[minmax(0,1fr)_28rem] xl:grid-cols-[minmax(0,1fr)_34rem]'
		)}
	>
		<!-- Left/Primary Column: Results Browser -->
		<section aria-label={`${activeCategory.label} Results`} class="flex min-w-0 flex-col gap-4">
			{#if initialized && !loading && entries.length === 0}
				<Card.Root class="py-12">
					<Empty.Root>
						<Empty.Header>
							<Empty.Media variant="icon">
								<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
							</Empty.Media>
							<Empty.Title>No {activeCategory.label.toLowerCase()} found</Empty.Title>
							<Empty.Description>
								No entries matched your current search or filter criteria. Try broadening your query
								or resetting active filters.
							</Empty.Description>
						</Empty.Header>
						<Empty.Content>
							<Button variant="outline" onclick={clearAllFilters}>
								<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
								Reset Filters
							</Button>
						</Empty.Content>
					</Empty.Root>
				</Card.Root>
			{:else if viewMode === 'table'}
				<CompendiumTable
					{activeType}
					{entries}
					{selectedKey}
					{sortBy}
					{sortOrder}
					{loading}
					onToggleSortColumn={toggleSortColumn}
					onSelectEntry={handleSelectEntry}
				/>
			{:else}
				<CompendiumCardGrid
					{activeType}
					{entries}
					{selectedKey}
					{loading}
					onSelectEntry={handleSelectEntry}
				/>
			{/if}

			<!-- Pagination Bar -->
			{#if entries.length > 0 || offset > 0}
				<div class="flex items-center justify-between gap-4 pt-2">
					<span class="text-xs text-muted-foreground">
						Showing {offset + 1}–{offset + entries.length}
					</span>
					<div class="flex items-center gap-2">
						<Button
							variant="outline"
							size="sm"
							disabled={offset === 0 || loading}
							onclick={() => {
								invalidatePendingQuery(true);
								offset = Math.max(0, offset - PAGE_SIZE);
								void loadEntries(null);
							}}
						>
							<HugeiconsIcon icon={ArrowLeft01Icon} strokeWidth={2} data-icon="inline-start" />
							Previous
						</Button>
						<Button
							variant="outline"
							size="sm"
							disabled={entries.length < PAGE_SIZE || loading}
							onclick={() => {
								invalidatePendingQuery(true);
								offset += PAGE_SIZE;
								void loadEntries(null);
							}}
						>
							Next
							<HugeiconsIcon icon={ArrowRight01Icon} strokeWidth={2} data-icon="inline-end" />
						</Button>
					</div>
				</div>
			{/if}
		</section>

		<!-- Right Column (Desktop Split-Pane Stat-Block Reader) -->
		{#if selectedEntry}
			<aside aria-label="Selected Entry Details" class="sticky top-20 hidden min-w-0 lg:block">
				<Card.Root class="overflow-hidden p-6">
					<CompendiumDetail
						type={activeType}
						entry={selectedEntry}
						onClose={() => {
							selectedKey = null;
							syncUrlState(true);
						}}
					/>
				</Card.Root>
			</aside>
		{/if}
	</div>
</main>

<!-- Mobile / Tablet Slide-Over Detail Sheet -->
<Sheet.Root bind:open={mobileSheetOpen}>
	<Sheet.Content side="right" class="w-full overflow-hidden p-6 sm:max-w-xl">
		<Sheet.Header class="sr-only">
			<Sheet.Title>{selectedEntry?.name ?? 'Compendium Entry'}</Sheet.Title>
			<Sheet.Description>
				Detailed rules and statistics for {selectedEntry?.name ?? 'the selected item'}.
			</Sheet.Description>
		</Sheet.Header>
		{#if selectedEntry}
			<CompendiumDetail
				type={activeType}
				entry={selectedEntry}
				class="h-[calc(100dvh-3rem)] max-h-none"
			/>
		{/if}
	</Sheet.Content>
</Sheet.Root>
