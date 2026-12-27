<script lang="ts">
	import { parseCostValue } from '#lib/characters/calculator.js';
	import type { CharacterEquipmentItem } from '#lib/characters/types.js';
	import CompendiumCardGrid from '#lib/compendium/CompendiumCardGrid.svelte';
	import CompendiumDetail from '#lib/compendium/CompendiumDetail.svelte';
	import CompendiumTable from '#lib/compendium/CompendiumTable.svelte';
	import CompendiumToolbar from '#lib/compendium/CompendiumToolbar.svelte';
	import {
		fetchCompendium,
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
	import { CATEGORY_MAP, PAGE_SIZE } from '#lib/constants.js';
	import {
		AlertCircleIcon,
		ArrowLeft01Icon,
		ArrowRight01Icon,
		GiftIcon,
		PlusSignIcon,
		RefreshIcon,
		Search01Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { untrack } from 'svelte';

	interface Props {
		open: boolean;
		currentGold: number;
		ownedEquipment: CharacterEquipmentItem[];
		onBuyItem: (item: EquipageEntry) => void;
		onGiveItem: (item: EquipageEntry) => void;
	}

	let {
		open = $bindable(false),
		currentGold,
		ownedEquipment,
		onBuyItem,
		onGiveItem
	}: Props = $props();

	const activeType = 'equipage' as const;
	const activeCategory = CATEGORY_MAP.equipage;

	let searchQuery = $state('');
	let filters = $state<Record<string, string>>({});
	let filtersOpen = $state(false);
	let sortBy = $state('name');
	let sortOrder = $state<'asc' | 'desc'>('asc');
	let offset = $state(0);
	let viewMode = $state<'table' | 'cards'>(
		typeof window !== 'undefined' && window.matchMedia('(max-width: 767px)').matches
			? 'cards'
			: 'table'
	);

	let entries = $state.raw<CompendiumEntry[]>([]);
	let loading = $state(false);
	let initialized = $state(false);
	let errorMessage = $state<string | null>(null);
	let selectedEntry = $state.raw<EquipageEntry | null>(null);

	let abortController: AbortController | null = null;
	let debounceTimer: ReturnType<typeof setTimeout> | null = null;
	let queryRevision = 0;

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

	function invalidatePendingQuery() {
		queryRevision += 1;
		abortController?.abort();
		abortController = null;
		if (debounceTimer) {
			clearTimeout(debounceTimer);
			debounceTimer = null;
		}
	}

	async function loadEntries() {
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

			if (controller.signal.aborted || startRevision !== queryRevision) return;

			errorMessage = null;
			entries = response.results;
		} catch (err) {
			if (err instanceof DOMException && err.name === 'AbortError') return;
			if (startRevision !== queryRevision) return;
			errorMessage = err instanceof Error ? err.message : 'Unable to load equipage entries.';
		} finally {
			if (abortController === controller) {
				abortController = null;
				loading = false;
				initialized = true;
			}
		}
	}

	function scheduleLoad() {
		invalidatePendingQuery();
		debounceTimer = setTimeout(() => {
			debounceTimer = null;
			offset = 0;
			void loadEntries();
		}, 220);
	}

	function updateFilter(key: string, value: string, immediate = false) {
		filters[key] = value;
		if (immediate) {
			invalidatePendingQuery();
			offset = 0;
			void loadEntries();
		} else {
			scheduleLoad();
		}
	}

	function clearSearch() {
		invalidatePendingQuery();
		searchQuery = '';
		offset = 0;
		void loadEntries();
	}

	function clearAllFilters() {
		invalidatePendingQuery();
		searchQuery = '';
		filters = {};
		offset = 0;
		void loadEntries();
	}

	function toggleSortColumn(field: string) {
		const supported = activeCategory.sortFields.some((s) => s.value === field);
		if (!supported) return;
		invalidatePendingQuery();
		if (sortBy === field) {
			sortOrder = sortOrder === 'asc' ? 'desc' : 'asc';
		} else {
			sortBy = field;
			sortOrder = 'asc';
		}
		offset = 0;
		void loadEntries();
	}

	function handleSelectEntry(entry: CompendiumEntry) {
		selectedEntry = entry as EquipageEntry;
	}

	$effect(() => {
		if (!open) return;
		untrack(() => {
			if (!initialized && !loading) {
				void loadEntries();
			}
		});
		return () => {
			invalidatePendingQuery();
			loading = false;
		};
	});
</script>

{#snippet buyAction(entry: CompendiumEntry)}
	{@const eq = entry as EquipageEntry}
	{@const owned = getOwnedCount(eq)}
	{@const cost = parseCostValue(eq.cost)}
	{@const canAfford = currentGold >= cost}
	<div class="flex flex-wrap items-center justify-end gap-1.5">
		{#if owned > 0}
			<Badge variant="secondary" class="font-mono text-[10px]">&times;{owned}</Badge>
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
				<Sheet.Title class="font-serif text-xl font-bold">Buy Equipment</Sheet.Title>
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
			<div class="flex shrink-0 flex-wrap items-center justify-between gap-2">
				<Button type="button" variant="outline" size="sm" onclick={() => (selectedEntry = null)}>
					<HugeiconsIcon icon={ArrowLeft01Icon} strokeWidth={2} data-icon="inline-start" />
					<span>Back to Results</span>
				</Button>

				<div class="flex flex-wrap items-center justify-end gap-2">
					{#if owned > 0}
						<Badge variant="secondary" class="font-mono">Owned &times;{owned}</Badge>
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
							invalidatePendingQuery();
							sortBy = val;
							offset = 0;
							void loadEntries();
						}}
						onToggleSortOrder={() => {
							invalidatePendingQuery();
							sortOrder = sortOrder === 'asc' ? 'desc' : 'asc';
							offset = 0;
							void loadEntries();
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
								disabled={loading}
								onclick={() => void loadEntries()}
							>
								Retry
							</Button>
						</Alert.Description>
					</Alert.Root>
				{/if}

				{#if initialized && !loading && entries.length === 0}
					<Card.Root class="flex flex-1 items-center justify-center py-8">
						<Empty.Root>
							<Empty.Header>
								<Empty.Media variant="icon">
									<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
								</Empty.Media>
								<Empty.Title>No equipage found</Empty.Title>
								<Empty.Description>
									No items matched your search or filter criteria. Try broadening your query or
									resetting filters.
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
						{activeType}
						{entries}
						selectedKey={null}
						{sortBy}
						{sortOrder}
						{loading}
						compact
						class="h-auto max-h-none min-h-0 flex-1"
						rowAction={buyAction}
						onToggleSortColumn={toggleSortColumn}
						onSelectEntry={handleSelectEntry}
					/>
				{:else}
					<CompendiumCardGrid
						{activeType}
						{entries}
						selectedKey={null}
						{loading}
						class="h-auto max-h-none min-h-0 flex-1"
						cardAction={buyAction}
						onSelectEntry={handleSelectEntry}
					/>
				{/if}

				{#if entries.length > 0 || offset > 0}
					<div class="flex shrink-0 items-center justify-between gap-4 pt-1">
						<span class="text-xs text-muted-foreground">
							Showing {offset + 1}–{offset + entries.length}
						</span>
						<div class="flex items-center gap-2">
							<Button
								variant="outline"
								size="sm"
								disabled={offset === 0 || loading}
								onclick={() => {
									invalidatePendingQuery();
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
									invalidatePendingQuery();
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
			</div>
		{/if}
	</Sheet.Content>
</Sheet.Root>
