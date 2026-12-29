<script lang="ts">
	import { parseCostValue } from '#lib/characters/calculator.js';
	import type { CharacterEquipmentItem } from '#lib/characters/types.js';
	import CompendiumCardGrid from '#lib/compendium/CompendiumCardGrid.svelte';
	import CompendiumDetail from '#lib/compendium/CompendiumDetail.svelte';
	import CompendiumTable from '#lib/compendium/CompendiumTable.svelte';
	import CompendiumToolbar from '#lib/compendium/CompendiumToolbar.svelte';
	import {
		fetchCompendium,
		getEntryKey,
		type CompendiumEntry,
		type EquipageEntry
	} from '#lib/compendium/types.js';
	import * as Alert from '#lib/components/ui/alert/index.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Empty from '#lib/components/ui/empty/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import * as Sheet from '#lib/components/ui/sheet/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import { CATEGORY_MAP, PAGE_SIZE } from '#lib/constants.js';
	import { hasLearnedEntry, resolveScrollOrScoreTarget } from '#lib/shared/scrollLinks.js';
	import {
		AlertCircleIcon,
		ArrowLeft01Icon,
		BookOpen01Icon,
		GiftIcon,
		MagicWand01Icon,
		MusicNote01Icon,
		PlusSignIcon,
		RefreshIcon,
		Search01Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { onDestroy, untrack } from 'svelte';

	interface Props {
		open: boolean;
		currentGold: number;
		ownedEquipment: CharacterEquipmentItem[];
		initialCategory?: string | null;
		enabledSourceIds?: string[] | null;
		sourceScopeLabel?: string | null;
		enabledSourceNames?: string[];
		bookNameById?: Record<string, string>;
		knownSpells?: string[];
		knownPerformances?: string[];
		onBuyItem: (item: EquipageEntry) => void;
		onGiveItem: (item: EquipageEntry) => void;
		onUseScrollOrScore?: (item: EquipageEntry) => void;
	}

	let {
		open = $bindable(false),
		currentGold,
		ownedEquipment,
		initialCategory = null,
		enabledSourceIds = null,
		sourceScopeLabel = null,
		enabledSourceNames = [],
		bookNameById = {},
		knownSpells = [],
		knownPerformances = [],
		onBuyItem,
		onGiveItem,
		onUseScrollOrScore
	}: Props = $props();

	const activeType = 'equipage' as const;
	const activeCategory = CATEGORY_MAP.equipage;
	const SCROLL_LOAD_THRESHOLD = 0.9;
	const SCROLL_LOAD_DEBOUNCE_MS = 180;

	let searchQuery = $state('');
	let filters = $state<Record<string, string>>({});
	let filtersOpen = $state(false);
	let sortBy = $state('name');
	let sortOrder = $state<'asc' | 'desc'>('asc');
	let viewMode = $state<'table' | 'cards'>(
		typeof window !== 'undefined' && window.matchMedia('(max-width: 767px)').matches
			? 'cards'
			: 'table'
	);

	let entries = $state.raw<CompendiumEntry[]>([]);
	let nextOffset = $state(0);
	let hasMore = $state(false);
	let loading = $state(false);
	let loadingMore = $state(false);
	let initialized = $state(false);
	let errorMessage = $state<string | null>(null);
	let selectedEntry = $state.raw<EquipageEntry | null>(null);
	let scrollResetKey = $state(0);

	let tableViewport = $state<HTMLElement | null>(null);
	let cardViewport = $state<HTMLElement | null>(null);
	let activeViewport = $derived(viewMode === 'table' ? tableViewport : cardViewport);

	let abortController: AbortController | null = null;
	let debounceTimer: ReturnType<typeof setTimeout> | null = null;
	let loadMoreTimer: ReturnType<typeof setTimeout> | null = null;
	let queryRevision = 0;
	let loadedSourceScopeKey: string | null = null;
	let wasOpen = false;

	let noSourcesEnabled = $derived(enabledSourceIds !== null && enabledSourceIds.length === 0);

	let sourceScopeKey = $derived(
		enabledSourceIds === null ? 'all' : [...enabledSourceIds].sort().join(',')
	);

	let selectedEntrySourceName = $derived(
		selectedEntry?.source_id ? (bookNameById[selectedEntry.source_id] ?? null) : null
	);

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

	let ownedCounts = $derived.by(() => {
		const counts: Record<string, number> = {};
		for (const item of ownedEquipment) {
			const key = `${(item.category ?? '').trim().toLowerCase()}:${item.name.trim().toLowerCase()}`;
			counts[key] = (counts[key] ?? 0) + item.quantity;
		}
		return counts;
	});

	function getOwnedCount(entry: EquipageEntry): number {
		const key = `${(entry.category ?? '').trim().toLowerCase()}:${entry.name.trim().toLowerCase()}`;
		return ownedCounts[key] ?? 0;
	}

	function clearLoadMoreTimer() {
		if (loadMoreTimer) {
			clearTimeout(loadMoreTimer);
			loadMoreTimer = null;
		}
	}

	function invalidatePendingQuery() {
		queryRevision += 1;
		abortController?.abort();
		abortController = null;
		if (debounceTimer) {
			clearTimeout(debounceTimer);
			debounceTimer = null;
		}
		clearLoadMoreTimer();
		loading = false;
		loadingMore = false;
	}

	function hasReachedLoadThreshold(el: HTMLElement): boolean {
		const maxScroll = el.scrollHeight - el.clientHeight;
		if (maxScroll <= 0) return true;
		return el.scrollTop / maxScroll >= SCROLL_LOAD_THRESHOLD;
	}

	async function loadEntries(append = false) {
		if (noSourcesEnabled) {
			invalidatePendingQuery();
			entries = [];
			nextOffset = 0;
			hasMore = false;
			errorMessage = null;
			initialized = true;
			loadedSourceScopeKey = sourceScopeKey;
			return;
		}

		if (append) {
			if (!hasMore || loading || loadingMore) return;
		} else {
			abortController?.abort();
			clearLoadMoreTimer();
		}

		const controller = new AbortController();
		abortController = controller;
		const startRevision = queryRevision;
		const requestOffset = append ? nextOffset : 0;

		if (append) {
			loadingMore = true;
		} else {
			loading = true;
			scrollResetKey += 1;
		}

		try {
			const response = await fetchCompendium(
				{
					type: activeType,
					query: searchQuery,
					source_id: enabledSourceIds ?? undefined,
					filters,
					sort_by: sortBy,
					sort_order: sortOrder,
					limit: PAGE_SIZE,
					offset: requestOffset
				},
				controller.signal
			);

			if (controller.signal.aborted || startRevision !== queryRevision) return;

			errorMessage = null;
			loadedSourceScopeKey = sourceScopeKey;

			if (append) {
				const existingKeys = new Set(entries.map((item) => getEntryKey(activeType, item)));
				const fresh = response.results.filter(
					(item) => !existingKeys.has(getEntryKey(activeType, item))
				);
				entries = fresh.length > 0 ? [...entries, ...fresh] : entries;
				nextOffset = requestOffset + response.results.length;
				hasMore = response.results.length >= PAGE_SIZE && fresh.length > 0;
			} else {
				entries = response.results;
				nextOffset = response.results.length;
				hasMore = response.results.length >= PAGE_SIZE;
			}
		} catch (err) {
			if (err instanceof DOMException && err.name === 'AbortError') return;
			if (startRevision !== queryRevision) return;
			errorMessage = err instanceof Error ? err.message : 'Unable to load equipage entries.';
		} finally {
			if (abortController === controller) {
				abortController = null;
				loading = false;
				loadingMore = false;
				initialized = true;
			}
		}
	}

	function resetAndLoad() {
		invalidatePendingQuery();
		nextOffset = 0;
		hasMore = false;
		void loadEntries(false);
	}

	function scheduleLoad() {
		invalidatePendingQuery();
		debounceTimer = setTimeout(() => {
			debounceTimer = null;
			nextOffset = 0;
			hasMore = false;
			void loadEntries(false);
		}, 220);
	}

	function scheduleLoadMore() {
		if (!hasMore || loading || loadingMore || loadMoreTimer !== null || noSourcesEnabled) return;
		loadMoreTimer = setTimeout(() => {
			loadMoreTimer = null;
			void loadEntries(true);
		}, SCROLL_LOAD_DEBOUNCE_MS);
	}

	function loadMoreNow() {
		clearLoadMoreTimer();
		void loadEntries(true);
	}

	function updateFilter(key: string, value: string, immediate = false) {
		filters[key] = value;
		if (immediate) {
			resetAndLoad();
		} else {
			scheduleLoad();
		}
	}

	function clearSearch() {
		searchQuery = '';
		resetAndLoad();
	}

	function clearAllFilters() {
		searchQuery = '';
		filters = {};
		resetAndLoad();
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
		resetAndLoad();
	}

	function handleSelectEntry(entry: CompendiumEntry) {
		selectedEntry = entry as EquipageEntry;
	}

	$effect(() => {
		const currentScope = sourceScopeKey;
		const requestedCategory = initialCategory?.trim() || null;
		if (!open) {
			wasOpen = false;
			return;
		}
		untrack(() => {
			const justOpened = !wasOpen;
			wasOpen = true;
			let filterChanged = false;
			if (justOpened) {
				const currentCat = filters.category?.trim() || null;
				if (requestedCategory && currentCat !== requestedCategory) {
					filters = { ...filters, category: requestedCategory };
					filterChanged = true;
				} else if (!requestedCategory && currentCat) {
					const nextFilters = { ...filters };
					delete nextFilters.category;
					filters = nextFilters;
					filterChanged = true;
				}
			}
			if (!initialized || loadedSourceScopeKey !== currentScope || filterChanged) {
				resetAndLoad();
			}
		});
		return () => {
			invalidatePendingQuery();
		};
	});

	$effect(() => {
		const el = activeViewport;
		if (!open || !el || selectedEntry) return;
		const handleScroll = () => {
			if (!hasMore || loading || loadingMore) return;
			if (hasReachedLoadThreshold(el)) {
				scheduleLoadMore();
			}
		};
		el.addEventListener('scroll', handleScroll, { passive: true });
		return () => el.removeEventListener('scroll', handleScroll);
	});

	$effect(() => {
		const el = activeViewport;
		const currentCount = entries.length;
		const canLoadMore = hasMore;
		const busy = loading || loadingMore;
		if (!open || !el || selectedEntry || !canLoadMore || busy || currentCount === 0) return;
		const rafId = requestAnimationFrame(() => {
			if (el.clientHeight > 0 && el.scrollHeight <= el.clientHeight + 8) {
				scheduleLoadMore();
			}
		});
		return () => cancelAnimationFrame(rafId);
	});

	onDestroy(invalidatePendingQuery);
</script>

{#snippet buyAction(entry: CompendiumEntry)}
	{@const eq = entry as EquipageEntry}
	{@const owned = getOwnedCount(eq)}
	{@const cost = parseCostValue(eq.cost)}
	{@const canAfford = currentGold >= cost}
	{@const learnTarget = resolveScrollOrScoreTarget(eq)}
	{@const isAlreadyLearned = learnTarget
		? hasLearnedEntry(
				learnTarget.kind === 'magick' ? knownSpells : knownPerformances,
				learnTarget.name
			)
		: false}
	<div class="flex flex-wrap items-center justify-end gap-1.5">
		{#if owned > 0}
			<Badge variant="secondary" class="font-mono text-[10px]">&times;{owned}</Badge>
		{/if}
		{#if learnTarget && onUseScrollOrScore}
			<Button
				type="button"
				variant={isAlreadyLearned ? 'secondary' : 'default'}
				size="xs"
				disabled={isAlreadyLearned}
				onclick={() => onUseScrollOrScore(eq)}
				title={isAlreadyLearned
					? `${learnTarget.name} is already learned`
					: `Use ${eq.name} to learn ${learnTarget.name}`}
				aria-label={isAlreadyLearned
					? `${learnTarget.name} already learned`
					: `Use ${eq.name} to learn ${learnTarget.name}`}
			>
				<HugeiconsIcon
					icon={learnTarget.kind === 'performances' ? MusicNote01Icon : MagicWand01Icon}
					strokeWidth={2}
					data-icon="inline-start"
				/>
				<span>{isAlreadyLearned ? 'Learned' : 'Use'}</span>
			</Button>
		{/if}
		<Button
			type="button"
			variant="default"
			size="xs"
			disabled={!canAfford}
			onclick={() => onBuyItem(eq)}
			title={canAfford
				? cost > 0
					? `Buy ${eq.name} for ${cost.toLocaleString()} gil`
					: `Buy ${eq.name}`
				: `Not enough gil (costs ${cost.toLocaleString()} gil, have ${currentGold.toLocaleString()} gil)`}
			aria-label={`Buy ${eq.name}`}
		>
			<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} data-icon="inline-start" />
			<span>Buy</span>
		</Button>
		<Button
			type="button"
			variant="outline"
			size="xs"
			onclick={() => onGiveItem(eq)}
			title={`Give ${eq.name} without spending gil`}
			aria-label={`Give ${eq.name}`}
		>
			<HugeiconsIcon icon={GiftIcon} strokeWidth={2} data-icon="inline-start" />
			<span>Give</span>
		</Button>
	</div>
{/snippet}

{#snippet endlessScrollFooter()}
	{#if entries.length > 0}
		<div
			class="flex items-center justify-center gap-2 border-t border-border/60 px-3 py-2.5 text-xs text-muted-foreground"
		>
			{#if loadingMore}
				<Spinner class="size-4 text-primary" />
				<span>Loading more equipage...</span>
			{:else if hasMore}
				<span>Showing {entries.length} items</span>
				<Button type="button" variant="outline" size="xs" onclick={loadMoreNow}>Load more</Button>
			{:else}
				<span>Showing all {entries.length} items</span>
			{/if}
		</div>
	{/if}
{/snippet}

<Sheet.Root
	bind:open
	onOpenChange={(isOpen) => {
		if (!isOpen) {
			selectedEntry = null;
		}
	}}
>
	<Sheet.Content
		side="right"
		class="flex h-full w-full flex-col gap-3 overflow-hidden p-4 sm:max-w-2xl sm:p-5"
	>
		<Sheet.Header class="shrink-0">
			<div class="flex flex-wrap items-center justify-between gap-2 pe-8">
				<div class="flex min-w-0 flex-wrap items-center gap-2">
					<Sheet.Title class="font-serif text-xl font-bold">Buy Equipment</Sheet.Title>
					{#if sourceScopeLabel}
						<Badge
							variant={noSourcesEnabled ? 'destructive' : 'outline'}
							title={enabledSourceNames.length > 0
								? `Filtered to character sources: ${enabledSourceNames.join(', ')}`
								: 'No source books enabled for this character'}
							class="max-w-48 gap-1 font-mono text-[10px]"
						>
							<HugeiconsIcon icon={BookOpen01Icon} strokeWidth={2} class="size-3 shrink-0" />
							<span class="truncate">{sourceScopeLabel}</span>
						</Badge>
					{/if}
				</div>
				<Badge
					variant="secondary"
					class="rounded-full px-2.5 py-0.5 font-mono text-xs font-bold tabular-nums"
				>
					{currentGold.toLocaleString()} gil
				</Badge>
			</div>
			<Sheet.Description>
				Buy items from the equipage compendium using your character's gil, or use Give to add an
				item without spending currency.
			</Sheet.Description>
		</Sheet.Header>

		<Separator class="shrink-0" />

		{#if selectedEntry}
			{@const owned = getOwnedCount(selectedEntry)}
			{@const selectedCost = parseCostValue(selectedEntry.cost)}
			{@const canAffordSelected = currentGold >= selectedCost}
			{@const selectedLearnTarget = resolveScrollOrScoreTarget(selectedEntry)}
			{@const selectedAlreadyLearned = selectedLearnTarget
				? hasLearnedEntry(
						selectedLearnTarget.kind === 'magick' ? knownSpells : knownPerformances,
						selectedLearnTarget.name
					)
				: false}
			<div class="flex shrink-0 flex-wrap items-center justify-between gap-2">
				<Button type="button" variant="outline" size="sm" onclick={() => (selectedEntry = null)}>
					<HugeiconsIcon icon={ArrowLeft01Icon} strokeWidth={2} data-icon="inline-start" />
					<span>Back to Results</span>
				</Button>

				<div class="flex flex-wrap items-center justify-end gap-2">
					{#if owned > 0}
						<Badge variant="secondary" class="font-mono">Owned &times;{owned}</Badge>
					{/if}
					{#if selectedLearnTarget && onUseScrollOrScore}
						<Button
							type="button"
							variant={selectedAlreadyLearned ? 'secondary' : 'default'}
							size="sm"
							disabled={selectedAlreadyLearned}
							title={selectedAlreadyLearned
								? `${selectedLearnTarget.name} is already learned`
								: `Use ${selectedEntry.name} to learn ${selectedLearnTarget.name}`}
							onclick={() => {
								if (selectedEntry) onUseScrollOrScore(selectedEntry);
							}}
						>
							<HugeiconsIcon
								icon={selectedLearnTarget.kind === 'performances'
									? MusicNote01Icon
									: MagicWand01Icon}
								strokeWidth={2}
								data-icon="inline-start"
							/>
							<span>{selectedAlreadyLearned ? 'Learned' : 'Use'}</span>
						</Button>
					{/if}
					<Button
						type="button"
						variant="default"
						size="sm"
						disabled={!canAffordSelected}
						title={canAffordSelected
							? undefined
							: `Not enough gil (costs ${selectedCost.toLocaleString()} gil, have ${currentGold.toLocaleString()} gil)`}
						onclick={() => {
							if (selectedEntry) onBuyItem(selectedEntry);
						}}
					>
						<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} data-icon="inline-start" />
						<span>
							{selectedEntry.cost ? `Buy (${selectedEntry.cost} gil)` : 'Buy Equipment'}
						</span>
					</Button>
					<Button
						type="button"
						variant="outline"
						size="sm"
						onclick={() => {
							if (selectedEntry) onGiveItem(selectedEntry);
						}}
						title={`Give ${selectedEntry.name} without spending gil`}
					>
						<HugeiconsIcon icon={GiftIcon} strokeWidth={2} data-icon="inline-start" />
						<span>Give</span>
					</Button>
				</div>
			</div>

			<CompendiumDetail
				type={activeType}
				entry={selectedEntry}
				sourceName={selectedEntrySourceName}
				showOpenPageLink
				openPageInNewTab
				class="h-auto max-h-none min-h-0 flex-1"
			/>
		{:else}
			<div class="flex min-h-0 flex-1 flex-col gap-3">
				<div class="shrink-0">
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
						showCategoryTabs={false}
						showHeader={false}
						onSearchInput={(value) => {
							searchQuery = value;
							scheduleLoad();
						}}
						onSortByChange={(val) => {
							sortBy = val;
							resetAndLoad();
						}}
						onToggleSortOrder={() => {
							sortOrder = sortOrder === 'asc' ? 'desc' : 'asc';
							resetAndLoad();
						}}
						onUpdateFilter={updateFilter}
						onClearSearch={clearSearch}
						onClearAllFilters={clearAllFilters}
					/>
				</div>

				{#if errorMessage}
					<Alert.Root variant="destructive" class="shrink-0">
						<HugeiconsIcon icon={AlertCircleIcon} strokeWidth={2} />
						<Alert.Title>Failed to query equipage</Alert.Title>
						<Alert.Description class="flex flex-wrap items-center justify-between gap-2">
							<span>{errorMessage}</span>
							<Button
								variant="outline"
								size="xs"
								disabled={loading || loadingMore}
								onclick={() => void loadEntries(entries.length > 0)}
							>
								Retry
							</Button>
						</Alert.Description>
					</Alert.Root>
				{/if}

				{#if noSourcesEnabled}
					<Card.Root class="flex flex-1 items-center justify-center py-8">
						<Empty.Root>
							<Empty.Header>
								<Empty.Media variant="icon">
									<HugeiconsIcon icon={BookOpen01Icon} strokeWidth={2} />
								</Empty.Media>
								<Empty.Title>No source books enabled</Empty.Title>
								<Empty.Description>
									This character currently has 0 enabled source books. Enable one or more rulebooks
									in the Character Builder to browse and buy equipage.
								</Empty.Description>
							</Empty.Header>
						</Empty.Root>
					</Card.Root>
				{:else if initialized && !loading && entries.length === 0}
					<Card.Root class="flex flex-1 items-center justify-center py-8">
						<Empty.Root>
							<Empty.Header>
								<Empty.Media variant="icon">
									<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
								</Empty.Media>
								<Empty.Title>No equipage found</Empty.Title>
								<Empty.Description>
									No items matched your search or filter criteria within your enabled source books.
									Try broadening your query or resetting filters.
								</Empty.Description>
							</Empty.Header>
							<Empty.Content>
								<Button variant="outline" size="sm" onclick={clearAllFilters}>
									<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
									Reset Filters
								</Button>
							</Empty.Content>
						</Empty.Root>
					</Card.Root>
				{:else if viewMode === 'table'}
					<CompendiumTable
						bind:viewportRef={tableViewport}
						{activeType}
						{entries}
						selectedKey={null}
						{sortBy}
						{sortOrder}
						{loading}
						compact
						preserveScroll
						{scrollResetKey}
						class="h-auto max-h-none min-h-0 flex-1"
						rowAction={buyAction}
						footer={endlessScrollFooter}
						onToggleSortColumn={toggleSortColumn}
						onSelectEntry={handleSelectEntry}
					/>
				{:else}
					<CompendiumCardGrid
						bind:viewportRef={cardViewport}
						{activeType}
						{entries}
						selectedKey={null}
						{loading}
						preserveScroll
						{scrollResetKey}
						class="h-auto max-h-none min-h-0 flex-1"
						cardAction={buyAction}
						footer={endlessScrollFooter}
						onSelectEntry={handleSelectEntry}
					/>
				{/if}
			</div>
		{/if}
	</Sheet.Content>
</Sheet.Root>
