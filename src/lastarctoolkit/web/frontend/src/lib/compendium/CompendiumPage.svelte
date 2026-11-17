<script lang="ts">
	import * as Alert from '#lib/components/ui/alert/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Empty from '#lib/components/ui/empty/index.js';
	import * as Sheet from '#lib/components/ui/sheet/index.js';
	import { Skeleton } from '#lib/components/ui/skeleton/index.js';
	import { cn } from '#lib/utils.js';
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
	import CompendiumDomainHub from './CompendiumDomainHub.svelte';
	import CompendiumHeader from './CompendiumHeader.svelte';
	import CompendiumTable from './CompendiumTable.svelte';
	import CompendiumToolbar from './CompendiumToolbar.svelte';
	import {
		CATEGORY_MAP,
		COMPENDIUM_CATEGORIES,
		fetchCompendium,
		getEntryKey,
		isElementType,
		type CompendiumEntry,
		type ElementType
	} from './types.js';

	const PAGE_SIZE = 50;

	let activeType = $state<ElementType>('monsters');
	let searchQuery = $state('');
	let filters = $state<Record<string, string>>({});
	let sortBy = $state('name');
	let sortOrder = $state<'asc' | 'desc'>('asc');
	let offset = $state(0);
	let viewMode = $state<'table' | 'cards'>('table');
	let hubOpen = $state(true);
	let filtersOpen = $state(false);
	let isDark = $state(true);

	function applyTheme(dark: boolean) {
		isDark = dark;
		if (typeof document !== 'undefined') {
			document.documentElement.setAttribute('data-theme', dark ? 'dark' : 'light');
		}
		if (typeof localStorage !== 'undefined') {
			localStorage.setItem('theme', dark ? 'dark' : 'light');
		}
	}

	// Use $state.raw for API payloads since they are replaced wholesale
	let entries = $state.raw<CompendiumEntry[]>([]);
	let loading = $state(false);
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

	function syncUrlState(replace = true) {
		if (typeof window === 'undefined') return;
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

		const fn = replace ? window.history.replaceState : window.history.pushState;
		fn.call(window.history, {}, '', url.toString());
	}

	async function loadEntries(preferredItemName?: string | null) {
		abortController?.abort();
		const controller = new AbortController();
		abortController = controller;

		loading = true;
		errorMessage = null;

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

			entries = response.results;

			if (preferredItemName) {
				const match = response.results.find(
					(r) => r.name.toLowerCase() === preferredItemName.toLowerCase()
				);
				if (match) {
					selectedKey = getEntryKey(activeType, match);
				}
			} else if (selectedKey) {
				const stillPresent = response.results.some(
					(r) => getEntryKey(activeType, r) === selectedKey
				);
				if (!stillPresent && response.results.length > 0) {
					selectedKey = getEntryKey(activeType, response.results[0]);
				} else if (response.results.length === 0) {
					selectedKey = null;
				}
			} else if (response.results.length > 0) {
				selectedKey = getEntryKey(activeType, response.results[0]);
			}

			syncUrlState(true);
		} catch (err) {
			if (err instanceof DOMException && err.name === 'AbortError') return;
			errorMessage = err instanceof Error ? err.message : 'Unable to load compendium entries.';
		} finally {
			if (abortController === controller) {
				loading = false;
			}
		}
	}

	function scheduleLoad() {
		if (debounceTimer) clearTimeout(debounceTimer);
		debounceTimer = setTimeout(() => {
			offset = 0;
			void loadEntries();
		}, 220);
	}

	function selectCategory(nextType: ElementType, targetItemName?: string) {
		if (debounceTimer) clearTimeout(debounceTimer);
		activeType = nextType;
		filters = {};
		offset = 0;

		const validSort = CATEGORY_MAP[nextType].sortFields.some((s) => s.value === sortBy);
		if (!validSort) {
			sortBy = 'name';
		}

		if (targetItemName) {
			searchQuery = targetItemName;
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

	function handleNavigateEntity(targetType: ElementType, name: string) {
		mobileSheetOpen = false;
		selectCategory(targetType, name);
	}

	function updateFilter(key: string, value: string, immediate = false) {
		filters[key] = value;
		if (immediate) {
			if (debounceTimer) clearTimeout(debounceTimer);
			offset = 0;
			void loadEntries();
		} else {
			scheduleLoad();
		}
	}

	function clearSearch() {
		searchQuery = '';
		offset = 0;
		void loadEntries();
	}

	function clearAllFilters() {
		searchQuery = '';
		filters = {};
		offset = 0;
		void loadEntries();
	}

	function toggleSortColumn(field: string) {
		const supported = activeCategory.sortFields.some((s) => s.value === field);
		if (!supported) return;
		if (sortBy === field) {
			sortOrder = sortOrder === 'asc' ? 'desc' : 'asc';
		} else {
			sortBy = field;
			sortOrder = 'asc';
		}
		offset = 0;
		void loadEntries();
	}

	function applyUrlParams() {
		if (typeof window === 'undefined') return;
		const params = new URLSearchParams(window.location.search);
		const urlType = params.get('type');
		if (isElementType(urlType)) {
			activeType = urlType;
		}
		searchQuery = params.get('query') ?? '';

		const urlSort = params.get('sort_by');
		if (urlSort && CATEGORY_MAP[activeType].sortFields.some((s) => s.value === urlSort)) {
			sortBy = urlSort;
		}
		const urlOrder = params.get('sort_order');
		if (urlOrder === 'asc' || urlOrder === 'desc') {
			sortOrder = urlOrder;
		}

		const nextFilters: Record<string, string> = {};
		for (const def of CATEGORY_MAP[activeType].filters) {
			const val = params.get(def.key);
			if (val) nextFilters[def.key] = val;
		}
		filters = nextFilters;
		if (Object.keys(nextFilters).length > 0) {
			filtersOpen = true;
		}

		const initialItem = params.get('item');
		void loadEntries(initialItem);
	}

	onMount(() => {
		const savedTheme = localStorage.getItem('theme');
		const prefersDark = savedTheme ? savedTheme === 'dark' : true;
		applyTheme(prefersDark);
		applyUrlParams();
	});
</script>

<svelte:window onpopstate={() => applyUrlParams()} />

<svelte:head>
	<title>{activeCategory.label} — Last Arc Toolkit Compendium</title>
</svelte:head>

<div class="min-h-dvh w-full scroll-pt-20 bg-background text-foreground">
	<CompendiumHeader
		categoryLabel={activeCategory.label}
		{searchQuery}
		{hubOpen}
		{isDark}
		onSearchInput={(value) => {
			searchQuery = value;
			scheduleLoad();
		}}
		onClearSearch={clearSearch}
		onToggleHub={() => (hubOpen = !hubOpen)}
		onToggleTheme={applyTheme}
	/>

	<main class="mx-auto flex max-w-7xl flex-col gap-6 px-4 py-6 sm:px-6">
		<CompendiumDomainHub
			bind:open={hubOpen}
			{activeType}
			onSelectCategory={(type) => selectCategory(type)}
		/>

		<CompendiumToolbar
			{activeType}
			{activeCategory}
			entryCount={entries.length}
			{loading}
			{searchQuery}
			{filters}
			bind:filtersOpen
			{activeFilterList}
			{sortBy}
			{sortOrder}
			bind:viewMode
			onSelectCategory={(type) => selectCategory(type)}
			onSortByChange={(val) => {
				sortBy = val;
				offset = 0;
				void loadEntries();
			}}
			onToggleSortOrder={() => {
				sortOrder = sortOrder === 'asc' ? 'desc' : 'asc';
				offset = 0;
				void loadEntries();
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
					<Button variant="outline" size="xs" onclick={() => void loadEntries()}>Retry</Button>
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
				{#if loading && entries.length === 0}
					<Card.Root class="p-4">
						<div class="flex flex-col gap-3">
							{#each [1, 2, 3, 4, 5, 6, 7, 8] as rowId (rowId)}
								<Skeleton class="h-12 w-full rounded-xl" />
							{/each}
						</div>
					</Card.Root>
				{:else if entries.length === 0}
					<Card.Root class="py-12">
						<Empty.Root>
							<Empty.Header>
								<Empty.Media variant="icon">
									<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
								</Empty.Media>
								<Empty.Title>No {activeCategory.label.toLowerCase()} found</Empty.Title>
								<Empty.Description>
									No entries matched your current search or filter criteria. Try broadening your
									query or resetting active filters.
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
						onToggleSortColumn={toggleSortColumn}
						onSelectEntry={handleSelectEntry}
					/>
				{:else}
					<CompendiumCardGrid
						{activeType}
						{entries}
						{selectedKey}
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
									offset = Math.max(0, offset - PAGE_SIZE);
									void loadEntries();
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
									offset += PAGE_SIZE;
									void loadEntries();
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
				<aside
					aria-label="Selected Entry Details"
					class="sticky top-20 hidden max-h-[calc(100dvh-6rem)] min-w-0 overflow-y-auto lg:block"
				>
					<Card.Root class="p-6">
						<CompendiumDetail
							type={activeType}
							entry={selectedEntry}
							onNavigate={handleNavigateEntity}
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
		<Sheet.Content side="right" class="w-full overflow-y-auto p-6 sm:max-w-xl">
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
					onNavigate={handleNavigateEntity}
				/>
			{/if}
		</Sheet.Content>
	</Sheet.Root>
</div>
