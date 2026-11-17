<script lang="ts">
	import * as Alert from '#lib/components/ui/alert/index.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Collapsible from '#lib/components/ui/collapsible/index.js';
	import * as Empty from '#lib/components/ui/empty/index.js';
	import * as Field from '#lib/components/ui/field/index.js';
	import * as InputGroup from '#lib/components/ui/input-group/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import * as Select from '#lib/components/ui/select/index.js';
	import * as Sheet from '#lib/components/ui/sheet/index.js';
	import { Skeleton } from '#lib/components/ui/skeleton/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import * as Table from '#lib/components/ui/table/index.js';
	import * as Tabs from '#lib/components/ui/tabs/index.js';
	import * as ToggleGroup from '#lib/components/ui/toggle-group/index.js';
	import { cn } from '#lib/utils.js';
	import {
		AlertCircleIcon,
		ArrowDown01Icon,
		ArrowLeft01Icon,
		ArrowRight01Icon,
		ArrowUp01Icon,
		Award01Icon,
		Book02Icon,
		BookOpen01Icon,
		Cancel01Icon,
		Compass01Icon,
		CrownIcon,
		FilterHorizontalIcon,
		FlashIcon,
		GridViewIcon,
		Layers01Icon,
		LeftToRightListBulletIcon,
		MagicWand01Icon,
		MusicNote01Icon,
		RefreshIcon,
		Search01Icon,
		Shield01Icon,
		SkullIcon,
		SparklesIcon,
		Sword01Icon,
		UserGroupIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon, type IconSvgElement } from '@hugeicons/svelte';
	import { onMount } from 'svelte';
	import CompendiumDetail from './CompendiumDetail.svelte';
	import {
		CATEGORY_MAP,
		COMPENDIUM_CATEGORIES,
		COMPENDIUM_DOMAINS,
		fetchCompendium,
		getEntryKey,
		isElementType,
		type ClassEntry,
		type CompendiumEntry,
		type ElementType,
		type EquipageEntry,
		type MagickEntry,
		type MonsterEntry,
		type NamedDescription,
		type PerformanceEntry,
		type RaceEntry,
		type SkillEntry,
		type TechnickEntry
	} from './types.js';

	const CATEGORY_ICONS: Record<ElementType, IconSvgElement> = {
		classes: CrownIcon,
		races: UserGroupIcon,
		skills: Compass01Icon,
		technicks: Sword01Icon,
		performances: MusicNote01Icon,
		magick: MagicWand01Icon,
		magick_schools: Book02Icon,
		high_arcana: SparklesIcon,
		equipage: Shield01Icon,
		monsters: SkullIcon
	};

	const DOMAIN_ICONS: Record<string, IconSvgElement> = {
		character: Award01Icon,
		magick: FlashIcon,
		equipment: Shield01Icon,
		bestiary: SkullIcon
	};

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

	// Use $state.raw for API payloads since they are replaced wholesale
	let entries = $state.raw<CompendiumEntry[]>([]);
	let loading = $state(false);
	let errorMessage = $state<string | null>(null);

	let selectedKey = $state<string | null>(null);
	let mobileSheetOpen = $state(false);

	let activeCategory = $derived(CATEGORY_MAP[activeType]);

	let activeFilterList = $derived.by(() => {
		const list: { key: string; label: string; value: string }[] = [];
		for (const def of activeCategory.filters) {
			const val = filters[def.key]?.trim();
			if (val) {
				list.push({ key: def.key, label: def.label, value: val });
			}
		}
		return list;
	});

	let selectedEntry = $derived.by(() => {
		if (!selectedKey) return null;
		return entries.find((item) => getEntryKey(activeType, item) === selectedKey) ?? null;
	});

	let currentSortLabel = $derived(
		activeCategory.sortFields.find((f) => f.value === sortBy)?.label ?? sortBy
	);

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

	function updateFilter(key: string, value: string) {
		filters[key] = value;
		scheduleLoad();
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
		applyUrlParams();
	});
</script>

<svelte:window onpopstate={() => applyUrlParams()} />

<svelte:head>
	<title>{activeCategory.label} — Last Arc Toolkit Compendium</title>
</svelte:head>

{#snippet sortHeader(field: string, label: string)}
	{@const isActive = sortBy === field}
	<Table.Head class="text-start">
		<button
			type="button"
			onclick={() => toggleSortColumn(field)}
			class="hover:text-foreground inline-flex items-center gap-1 font-semibold transition-colors"
		>
			<span>{label}</span>
			{#if isActive}
				<HugeiconsIcon
					icon={sortOrder === 'asc' ? ArrowUp01Icon : ArrowDown01Icon}
					strokeWidth={2}
					class="size-3.5"
				/>
			{/if}
		</button>
	</Table.Head>
{/snippet}

{#snippet entrySummary(entry: CompendiumEntry)}
	{#if activeType === 'monsters'}
		{@const m = entry as MonsterEntry}
		{m.header?.description || `${m.header?.size ?? ''} ${m.header?.type ?? ''} (${m.header?.alignment ?? 'unaligned'})`.trim()}
	{:else if activeType === 'classes'}
		{@const c = entry as ClassEntry}
		{c.description || `HP: ${c.hit_points ?? '—'} · MP: ${c.mana_points ?? '—'}`}
	{:else if activeType === 'races'}
		{@const r = entry as RaceEntry}
		{r.traits?.map((t) => t.name).join(', ') || 'Playable race'}
	{:else if activeType === 'equipage'}
		{@const eq = entry as EquipageEntry}
		{eq.description || `${eq.category}${eq.bulk ? ` · ${eq.bulk}` : ''}`}
	{:else if activeType === 'magick'}
		{@const sp = entry as MagickEntry}
		{sp.description || `${sp.school ?? 'Magick'} · ${sp.target ?? ''}`}
	{:else if activeType === 'performances'}
		{@const p = entry as PerformanceEntry}
		{p.description || p.check || ''}
	{:else if activeType === 'skills'}
		{@const s = entry as SkillEntry}
		{s.description || `${s.attribute ?? ''} skill`}
	{:else if activeType === 'technicks'}
		{@const t = entry as TechnickEntry}
		{t.description || t.special || ''}
	{:else}
		{@const n = entry as NamedDescription}
		{n.description || ''}
	{/if}
{/snippet}

<div class="bg-background text-foreground min-h-dvh w-full scroll-pt-20">
	<!-- Top Sticky Nexus Bar -->
	<header
		class="bg-background/95 border-border sticky top-0 z-30 border-b backdrop-blur supports-[backdrop-filter]:bg-background/80"
	>
		<div class="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3 sm:px-6">
			<div class="flex items-center gap-3">
				<div
					class="bg-primary text-primary-foreground flex size-9 items-center justify-center rounded-xl shadow-xs"
				>
					<HugeiconsIcon icon={BookOpen01Icon} strokeWidth={2} class="size-5" />
				</div>
				<div class="flex flex-col">
					<div class="flex items-center gap-2">
						<span class="text-base font-bold tracking-tight">Last Arc Nexus</span>
						<Badge variant="secondary">Compendium</Badge>
					</div>
					<span class="text-muted-foreground hidden text-xs sm:inline">
						Rules, Bestiary, Classes, Magick & Equipment Reference
					</span>
				</div>
			</div>

			<!-- Global Search & View Controls -->
			<div class="flex flex-1 items-center justify-end gap-2 sm:max-w-xl">
				<InputGroup.Root class="max-w-md flex-1">
					<InputGroup.Addon align="inline-start">
						<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
					</InputGroup.Addon>
					<InputGroup.Input
						type="search"
						placeholder={`Search ${activeCategory.label.toLowerCase()} by name or text...`}
						value={searchQuery}
						oninput={(e) => {
							searchQuery = e.currentTarget.value;
							scheduleLoad();
						}}
						aria-label={`Search ${activeCategory.label}`}
					/>
					{#if searchQuery}
						<InputGroup.Addon align="inline-end">
							<InputGroup.Button
								size="icon-xs"
								variant="ghost"
								onclick={() => {
									searchQuery = '';
									offset = 0;
									void loadEntries();
								}}
								aria-label="Clear search"
							>
								<HugeiconsIcon icon={Cancel01Icon} strokeWidth={2} />
							</InputGroup.Button>
						</InputGroup.Addon>
					{/if}
				</InputGroup.Root>

				<Button
					variant={hubOpen ? 'secondary' : 'outline'}
					size="sm"
					onclick={() => (hubOpen = !hubOpen)}
					class="shrink-0"
				>
					<HugeiconsIcon icon={Layers01Icon} strokeWidth={2} data-icon="inline-start" />
					<span class="hidden sm:inline">Categories</span>
				</Button>
			</div>
		</div>
	</header>

	<main class="mx-auto flex max-w-7xl flex-col gap-6 px-4 py-6 sm:px-6">
		<!-- Demiplane-Inspired Compendium Domain Hub -->
		<Collapsible.Root bind:open={hubOpen}>
			<Collapsible.Content>
				<section aria-label="Compendium Domains" class="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
					{#each COMPENDIUM_DOMAINS as domain (domain.id)}
						{@const domainCategories = COMPENDIUM_CATEGORIES.filter((c) => c.domain === domain.id)}
						{@const DomainIcon = DOMAIN_ICONS[domain.id]}
						<Card.Root class="flex flex-col justify-between py-4">
							<Card.Header class="px-4 py-0">
								<div class="flex items-center gap-2.5">
									<div
										class="bg-primary/10 text-primary flex size-8 shrink-0 items-center justify-center rounded-lg"
									>
										<HugeiconsIcon icon={DomainIcon} strokeWidth={2} class="size-4" />
									</div>
									<div class="min-w-0">
										<Card.Title class="text-sm font-bold">{domain.title}</Card.Title>
										<Card.Description class="line-clamp-1 text-xs">
											{domain.subtitle}
										</Card.Description>
									</div>
								</div>
							</Card.Header>
							<Card.Content class="flex flex-wrap gap-1.5 px-4 pt-3 pb-0">
								{#each domainCategories as cat (cat.type)}
									{@const CatIcon = CATEGORY_ICONS[cat.type]}
									{@const isSelected = activeType === cat.type}
									<Button
										variant={isSelected ? 'default' : 'outline'}
										size="xs"
										onclick={() => selectCategory(cat.type)}
									>
										<HugeiconsIcon icon={CatIcon} strokeWidth={2} data-icon="inline-start" />
										<span>{cat.label}</span>
									</Button>
								{/each}
							</Card.Content>
						</Card.Root>
					{/each}
				</section>
			</Collapsible.Content>
		</Collapsible.Root>

		<!-- Quick Category Navigation Strip -->
		<div class="flex flex-col gap-3">
			<div class="overflow-x-auto pb-1">
				<Tabs.Root
					value={activeType}
					onValueChange={(val) => {
						if (isElementType(val)) selectCategory(val);
					}}
				>
					<Tabs.List class="w-max min-w-full justify-start">
						{#each COMPENDIUM_CATEGORIES as cat (cat.type)}
							{@const CatIcon = CATEGORY_ICONS[cat.type]}
							<Tabs.Trigger value={cat.type} class="gap-1.5 px-3">
								<HugeiconsIcon icon={CatIcon} strokeWidth={2} class="size-4" />
								<span>{cat.label}</span>
							</Tabs.Trigger>
						{/each}
					</Tabs.List>
				</Tabs.Root>
			</div>

			<!-- Active Category Banner + Filter & Sort Controls -->
			<Card.Root class="py-4">
				<Card.Content class="flex flex-col gap-4 px-4 py-0">
					<div class="flex flex-wrap items-center justify-between gap-4">
						<div class="flex min-w-0 flex-col gap-1">
							<div class="flex flex-wrap items-center gap-2.5">
								<h1 class="text-xl font-bold tracking-tight">{activeCategory.label}</h1>
								<Badge variant="secondary">
									{#if loading}
										<Spinner class="me-1 size-3" />
									{/if}
									{entries.length} {entries.length === 1 ? activeCategory.singular : activeCategory.label}
								</Badge>
							</div>
							<p class="text-muted-foreground text-sm">{activeCategory.blurb}</p>
						</div>

						<!-- Sort, Filter Toggle & View Mode Switcher -->
						<div class="flex flex-wrap items-center gap-2">
							{#if activeCategory.filters.length > 0}
								<Button
									variant={filtersOpen || activeFilterList.length > 0 ? 'secondary' : 'outline'}
									size="sm"
									onclick={() => (filtersOpen = !filtersOpen)}
								>
									<HugeiconsIcon icon={FilterHorizontalIcon} strokeWidth={2} data-icon="inline-start" />
									<span>Filters</span>
									{#if activeFilterList.length > 0}
										<Badge variant="default" class="ms-1 px-1.5 py-0 text-[10px]">
											{activeFilterList.length}
										</Badge>
									{/if}
								</Button>
							{/if}

							<!-- Sort By Select -->
							<div class="flex items-center gap-1.5">
								<Select.Root
									type="single"
									value={sortBy}
									onValueChange={(val) => {
										if (val) {
											sortBy = val;
											offset = 0;
											void loadEntries();
										}
									}}
								>
									<Select.Trigger size="sm" aria-label="Sort by field">
										<span class="text-muted-foreground text-xs">Sort:</span>
										<span class="font-medium">{currentSortLabel}</span>
									</Select.Trigger>
									<Select.Content>
										<Select.Group>
											{#each activeCategory.sortFields as field (field.value)}
												<Select.Item value={field.value} label={field.label}>
													{field.label}
												</Select.Item>
											{/each}
										</Select.Group>
									</Select.Content>
								</Select.Root>

								<Button
									variant="outline"
									size="icon-sm"
									onclick={() => {
										sortOrder = sortOrder === 'asc' ? 'desc' : 'asc';
										offset = 0;
										void loadEntries();
									}}
									aria-label={`Sort order: ${sortOrder === 'asc' ? 'Ascending' : 'Descending'}`}
									title={sortOrder === 'asc' ? 'Ascending' : 'Descending'}
								>
									<HugeiconsIcon
										icon={sortOrder === 'asc' ? ArrowUp01Icon : ArrowDown01Icon}
										strokeWidth={2}
									/>
								</Button>
							</div>

							<!-- Table vs Cards ToggleGroup -->
							<ToggleGroup.Root
								type="single"
								variant="outline"
								size="sm"
								value={viewMode}
								onValueChange={(val) => {
									if (val === 'table' || val === 'cards') viewMode = val;
								}}
								aria-label="Display mode"
							>
								<ToggleGroup.Item value="table" aria-label="Table view">
									<HugeiconsIcon icon={LeftToRightListBulletIcon} strokeWidth={2} />
								</ToggleGroup.Item>
								<ToggleGroup.Item value="cards" aria-label="Card grid view">
									<HugeiconsIcon icon={GridViewIcon} strokeWidth={2} />
								</ToggleGroup.Item>
							</ToggleGroup.Root>
						</div>
					</div>

					<!-- Expandable Category-Specific Filters -->
					{#if activeCategory.filters.length > 0 && filtersOpen}
						<div class="border-border border-t pt-4">
							<Field.FieldGroup class="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
								{#each activeCategory.filters as filterDef (filterDef.key)}
									<Field.Field>
										<Field.FieldLabel for={`filter-${filterDef.key}`}>
											{filterDef.label}
										</Field.FieldLabel>
										{#if filterDef.kind === 'boolean'}
											<ToggleGroup.Root
												type="single"
												variant="outline"
												size="sm"
												value={filters[filterDef.key] ?? ''}
												onValueChange={(val) => updateFilter(filterDef.key, val ?? '')}
											>
												<ToggleGroup.Item value="">Any</ToggleGroup.Item>
												<ToggleGroup.Item value="true">Yes</ToggleGroup.Item>
												<ToggleGroup.Item value="false">No</ToggleGroup.Item>
											</ToggleGroup.Root>
										{:else}
											<Input
												id={`filter-${filterDef.key}`}
												type={filterDef.kind === 'number' ? 'number' : 'text'}
												placeholder={filterDef.placeholder}
												value={filters[filterDef.key] ?? ''}
												oninput={(e) => updateFilter(filterDef.key, e.currentTarget.value)}
											/>
										{/if}
									</Field.Field>
								{/each}
							</Field.FieldGroup>
						</div>
					{/if}

					<!-- Active Filter Chips -->
					{#if searchQuery.trim() || activeFilterList.length > 0}
						<div class="flex flex-wrap items-center gap-2 pt-1">
							<span class="text-muted-foreground text-xs font-medium">Active filters:</span>
							{#if searchQuery.trim()}
								<Badge variant="secondary" class="gap-1">
									<span>Search: "{searchQuery.trim()}"</span>
									<button
										type="button"
										onclick={() => {
											searchQuery = '';
											offset = 0;
											void loadEntries();
										}}
										aria-label="Remove search filter"
										class="hover:text-foreground ms-1"
									>
										<HugeiconsIcon icon={Cancel01Icon} strokeWidth={2} class="size-3" />
									</button>
								</Badge>
							{/if}
							{#each activeFilterList as chip (chip.key)}
								<Badge variant="secondary" class="gap-1">
									<span>{chip.label}: {chip.value}</span>
									<button
										type="button"
										onclick={() => updateFilter(chip.key, '')}
										aria-label={`Remove ${chip.label} filter`}
										class="hover:text-foreground ms-1"
									>
										<HugeiconsIcon icon={Cancel01Icon} strokeWidth={2} class="size-3" />
									</button>
								</Badge>
							{/each}
							<Button variant="ghost" size="xs" onclick={clearAllFilters}>
								<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
								<span>Reset all</span>
							</Button>
						</div>
					{/if}
				</Card.Content>
			</Card.Root>
		</div>

		<!-- Error State -->
		{#if errorMessage}
			<Alert.Root variant="destructive">
				<HugeiconsIcon icon={AlertCircleIcon} strokeWidth={2} />
				<Alert.Title>Failed to query compendium</Alert.Title>
				<Alert.Description class="flex flex-wrap items-center justify-between gap-2">
					<span>{errorMessage}</span>
					<Button variant="outline" size="xs" onclick={() => void loadEntries()}>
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
					<!-- TABLE VIEW -->
					<Card.Root class="overflow-hidden py-0">
						<div class="overflow-x-auto">
							<Table.Root>
								<Table.Header>
									<Table.Row class="bg-muted/40">
										{@render sortHeader('name', 'Name')}

										{#if activeType === 'monsters'}
											{@render sortHeader('cr', 'CR')}
											{@render sortHeader('level', 'Level')}
											{@render sortHeader('size', 'Size & Type')}
											{@render sortHeader('hp', 'HP / MP')}
										{:else if activeType === 'classes'}
											{@render sortHeader('hit_points', 'Hit Points')}
											{@render sortHeader('mana_points', 'Mana Points')}
											{@render sortHeader('initiative', 'Initiative')}
										{:else if activeType === 'races'}
											<Table.Head class="text-start font-semibold">Adjustments</Table.Head>
											<Table.Head class="text-start font-semibold">Traits</Table.Head>
										{:else if activeType === 'equipage'}
											{@render sortHeader('category', 'Category')}
											{@render sortHeader('cost', 'Cost')}
											{@render sortHeader('availability', 'Availability')}
											{@render sortHeader('bulk', 'Bulk')}
										{:else if activeType === 'magick'}
											{@render sortHeader('school', 'School')}
											{@render sortHeader('mp_cost', 'MP')}
											{@render sortHeader('time', 'Time')}
											{@render sortHeader('target', 'Target')}
										{:else if activeType === 'performances'}
											{@render sortHeader('check', 'Check')}
											<Table.Head class="text-start font-semibold">DC Tiers</Table.Head>
										{:else if activeType === 'skills'}
											{@render sortHeader('attribute', 'Attribute')}
											{@render sortHeader('trained_only', 'Training')}
											<Table.Head class="text-start font-semibold">Actions</Table.Head>
										{:else if activeType === 'technicks'}
											<Table.Head class="text-start font-semibold">Prerequisites</Table.Head>
											<Table.Head class="text-start font-semibold">Summary</Table.Head>
										{:else}
											<Table.Head class="text-start font-semibold">Description</Table.Head>
										{/if}
									</Table.Row>
								</Table.Header>

								<Table.Body>
									{#each entries as entry (getEntryKey(activeType, entry))}
										{@const entryKey = getEntryKey(activeType, entry)}
										{@const isSelected = selectedKey === entryKey}
										<Table.Row
											onclick={() => handleSelectEntry(entry)}
											onkeydown={(e) => {
												if (e.key === 'Enter' || e.key === ' ') {
													e.preventDefault();
													handleSelectEntry(entry);
												}
											}}
											tabindex={0}
											role="button"
											aria-selected={isSelected}
											class={cn(
												'cursor-pointer transition-colors',
												isSelected && 'bg-accent/70 hover:bg-accent'
											)}
										>
											<Table.Cell class="font-semibold">
												<span class="text-foreground">{entry.name}</span>
											</Table.Cell>

											{#if activeType === 'monsters'}
												{@const m = entry as MonsterEntry}
												<Table.Cell>
													{#if m.header?.cr}
														<Badge variant="secondary">CR {m.header.cr}</Badge>
													{:else}
														<span class="text-muted-foreground">—</span>
													{/if}
												</Table.Cell>
												<Table.Cell class="font-mono text-xs">
													{m.header?.level ? `Lv. ${m.header.level}` : '—'}
												</Table.Cell>
												<Table.Cell class="text-muted-foreground text-xs capitalize">
													{[m.header?.size, m.header?.type].filter(Boolean).join(' ') || '—'}
												</Table.Cell>
												<Table.Cell class="font-mono text-xs">
													{m.header?.hp ?? '—'}{m.header?.mp ? ` / ${m.header.mp} MP` : ''}
												</Table.Cell>
											{:else if activeType === 'classes'}
												{@const c = entry as ClassEntry}
												<Table.Cell class="text-xs">{c.hit_points || '—'}</Table.Cell>
												<Table.Cell class="text-xs">{c.mana_points || '—'}</Table.Cell>
												<Table.Cell class="font-mono text-xs">{c.initiative || '—'}</Table.Cell>
											{:else if activeType === 'races'}
												{@const r = entry as RaceEntry}
												<Table.Cell class="text-xs">
													{r.metadata?.attribute_adjustments ||
														Object.values(r.metadata ?? {})[0] ||
														'—'}
												</Table.Cell>
												<Table.Cell class="text-muted-foreground max-w-xs truncate text-xs">
													{r.traits?.map((t) => t.name).join(', ') || '—'}
												</Table.Cell>
											{:else if activeType === 'equipage'}
												{@const eq = entry as EquipageEntry}
												<Table.Cell>
													<Badge variant="outline">{eq.category}</Badge>
												</Table.Cell>
												<Table.Cell class="font-mono text-xs">
													{eq.cost ? `${eq.cost} gil` : '—'}
												</Table.Cell>
												<Table.Cell class="text-xs">{eq.availability || '—'}</Table.Cell>
												<Table.Cell class="text-muted-foreground text-xs">
													{eq.bulk || '—'}
												</Table.Cell>
											{:else if activeType === 'magick'}
												{@const sp = entry as MagickEntry}
												<Table.Cell>
													{#if sp.school}
														<Badge variant="outline">{sp.school}</Badge>
													{:else}
														—
													{/if}
												</Table.Cell>
												<Table.Cell>
													<Badge variant="secondary">{sp.mp_cost ?? 0} MP</Badge>
												</Table.Cell>
												<Table.Cell class="text-xs">{sp.time || '—'}</Table.Cell>
												<Table.Cell class="text-muted-foreground max-w-48 truncate text-xs">
													{sp.target || '—'}
												</Table.Cell>
											{:else if activeType === 'performances'}
												{@const p = entry as PerformanceEntry}
												<Table.Cell class="text-xs">{p.check || '—'}</Table.Cell>
												<Table.Cell class="text-xs">
													{p.dc_effects?.length ? `${p.dc_effects.length} DC tiers` : '—'}
												</Table.Cell>
											{:else if activeType === 'skills'}
												{@const sk = entry as SkillEntry}
												<Table.Cell>
													{#if sk.attribute}
														<Badge variant="secondary">{sk.attribute}</Badge>
													{:else}
														—
													{/if}
												</Table.Cell>
												<Table.Cell class="text-xs">
													{sk.trained_only ? 'Trained Only' : 'Untrained'}
												</Table.Cell>
												<Table.Cell class="text-muted-foreground text-xs">
													{sk.actions?.length ? `${sk.actions.length} actions` : '—'}
												</Table.Cell>
											{:else if activeType === 'technicks'}
												{@const t = entry as TechnickEntry}
												<Table.Cell class="text-xs">
													{#if t.prerequisites && t.prerequisites.length > 0}
														<div class="flex flex-wrap gap-1">
															{#each t.prerequisites as pre (pre)}
																<Badge variant="outline">{pre}</Badge>
															{/each}
														</div>
													{:else}
														<span class="text-muted-foreground">None</span>
													{/if}
												</Table.Cell>
												<Table.Cell class="text-muted-foreground max-w-xs truncate text-xs">
													{t.description || '—'}
												</Table.Cell>
											{:else}
												{@const nd = entry as NamedDescription}
												<Table.Cell class="text-muted-foreground max-w-md truncate text-xs">
													{nd.description || '—'}
												</Table.Cell>
											{/if}
										</Table.Row>
									{/each}
								</Table.Body>
							</Table.Root>
						</div>
					</Card.Root>
				{:else}
					<!-- CARD GRID VIEW -->
					<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
						{#each entries as entry (getEntryKey(activeType, entry))}
							{@const entryKey = getEntryKey(activeType, entry)}
							{@const isSelected = selectedKey === entryKey}
							<Card.Root
								onclick={() => handleSelectEntry(entry)}
								onkeydown={(e) => {
									if (e.key === 'Enter' || e.key === ' ') {
										e.preventDefault();
										handleSelectEntry(entry);
									}
								}}
								tabindex={0}
								role="button"
								aria-selected={isSelected}
								class={cn(
									'hover:border-primary/50 cursor-pointer py-4 transition-all',
									isSelected && 'border-primary ring-primary/30 ring-2'
								)}
							>
								<Card.Header class="px-4 py-0">
									<div class="flex items-start justify-between gap-2">
										<Card.Title class="text-base font-bold">{entry.name}</Card.Title>
										{#if activeType === 'monsters'}
											{@const m = entry as MonsterEntry}
											{#if m.header?.cr}
												<Badge variant="secondary">CR {m.header.cr}</Badge>
											{/if}
										{:else if activeType === 'magick'}
											{@const sp = entry as MagickEntry}
											<Badge variant="secondary">{sp.mp_cost ?? 0} MP</Badge>
										{:else if activeType === 'equipage'}
											{@const eq = entry as EquipageEntry}
											<Badge variant="outline">{eq.category}</Badge>
										{:else if activeType === 'skills'}
											{@const sk = entry as SkillEntry}
											{#if sk.attribute}
												<Badge variant="secondary">{sk.attribute}</Badge>
											{/if}
										{/if}
									</div>
								</Card.Header>
								<Card.Content class="px-4 pt-2 pb-0">
									<p class="text-muted-foreground line-clamp-2 text-sm">
										{@render entrySummary(entry)}
									</p>
								</Card.Content>
							</Card.Root>
						{/each}
					</div>
				{/if}

				<!-- Pagination Bar -->
				{#if entries.length > 0 || offset > 0}
					<div class="flex items-center justify-between gap-4 pt-2">
						<span class="text-muted-foreground text-xs">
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
