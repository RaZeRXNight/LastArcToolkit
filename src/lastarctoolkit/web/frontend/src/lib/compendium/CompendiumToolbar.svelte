<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Field from '#lib/components/ui/field/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import * as InputGroup from '#lib/components/ui/input-group/index.js';
	import * as Select from '#lib/components/ui/select/index.js';
	import * as Tabs from '#lib/components/ui/tabs/index.js';
	import * as ToggleGroup from '#lib/components/ui/toggle-group/index.js';
	import { CATEGORY_ICONS, COMPENDIUM_CATEGORIES } from '#lib/constants.js';
	import { cn } from '#lib/utils.js';
	import {
		ArrowDown01Icon,
		ArrowLeft01Icon,
		ArrowRight01Icon,
		ArrowUp01Icon,
		Cancel01Icon,
		FilterHorizontalIcon,
		GridViewIcon,
		LeftToRightListBulletIcon,
		RefreshIcon,
		Search01Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import CompendiumSourcesPopover from './CompendiumSourcesPopover.svelte';
	import {
		isElementType,
		type CategoryMeta,
		type CompendiumBook,
		type ElementType
	} from './types.js';
	import {
		collapseAllSourcesSelection,
		resolveEffectiveSourceIds,
		type SavedSourcesPreference
	} from './url-state.js';

	interface ActiveFilterChip {
		key: string;
		label: string;
		value: string;
		displayValue: string;
	}

	interface Props {
		activeType: ElementType;
		activeCategory: CategoryMeta;
		entryCount: number;
		searchQuery: string;
		books?: CompendiumBook[];
		selectedSourceIds?: string[] | null;
		savedSourcesPreference?: SavedSourcesPreference;
		filters: Record<string, string>;
		filtersOpen: boolean;
		activeFilterList: ActiveFilterChip[];
		sortBy: string;
		sortOrder: 'asc' | 'desc';
		viewMode: 'table' | 'cards';
		showCategoryTabs?: boolean;
		categoryTabsClass?: string;
		facetsInRail?: boolean;
		mobileFacetCount?: number;
		showHeader?: boolean;
		onSelectCategory?: (type: ElementType) => void;
		onOpenMobileRail?: () => void;
		onSearchInput: (value: string) => void;
		onSearchSubmit?: () => void;
		onSourcesChange?: (nextSourceIds: string[] | null) => void;
		onToggleRememberSources?: (remember: boolean) => void;
		onSaveSourcesAsDefault?: () => void;
		onRestoreSavedSources?: () => void;
		onSortByChange: (field: string) => void;
		onToggleSortOrder: () => void;
		onUpdateFilter: (key: string, value: string, immediate?: boolean) => void;
		onClearSearch: () => void;
		onClearAllFilters: () => void;
		onViewModeChange?: (mode: 'table' | 'cards') => void;
	}

	let {
		activeType,
		activeCategory,
		entryCount,
		searchQuery,
		books = [],
		selectedSourceIds = null,
		savedSourcesPreference = { remember: true, sourceIds: null },
		filters,
		filtersOpen = $bindable(false),
		activeFilterList,
		sortBy,
		sortOrder,
		viewMode = $bindable('table'),
		showCategoryTabs = true,
		categoryTabsClass,
		facetsInRail = false,
		mobileFacetCount = 0,
		showHeader = true,
		onSelectCategory,
		onOpenMobileRail,
		onSearchInput,
		onSearchSubmit,
		onSourcesChange,
		onToggleRememberSources,
		onSaveSourcesAsDefault,
		onRestoreSavedSources,
		onSortByChange,
		onToggleSortOrder,
		onUpdateFilter,
		onClearSearch,
		onClearAllFilters,
		onViewModeChange
	}: Props = $props();

	let currentSortLabel = $derived(
		activeCategory.sortFields.find((f) => f.value === sortBy)?.label ?? sortBy
	);

	let activeSourceIds = $derived(resolveEffectiveSourceIds(selectedSourceIds, books));
	let isSourceFiltered = $derived(
		selectedSourceIds !== null && (books.length === 0 || activeSourceIds.length < books.length)
	);

	let activeSourceBooks = $derived.by(() => {
		if (!isSourceFiltered) return [];
		const activeSet = new Set(activeSourceIds);
		return books.filter((b) => activeSet.has(b.uuid));
	});

	// Category tab bar horizontal scroll tracking + indicators
	let categoryStripRef = $state<HTMLDivElement | null>(null);
	let canScrollLeft = $state(false);
	let canScrollRight = $state(false);
	let isCategoryBarScrollable = $state(false);
	let scrollThumbWidthPct = $state(100);
	let scrollThumbLeftPct = $state(0);

	function updateCategoryScrollMetrics(el: HTMLDivElement | null) {
		if (!el) return;
		const { scrollLeft, scrollWidth, clientWidth } = el;
		const maxScroll = Math.max(0, scrollWidth - clientWidth);
		isCategoryBarScrollable = maxScroll > 2;
		canScrollLeft = scrollLeft > 2;
		canScrollRight = scrollLeft < maxScroll - 2;
		if (scrollWidth > 0 && isCategoryBarScrollable) {
			const widthPct = Math.max(16, Math.min(100, (clientWidth / scrollWidth) * 100));
			scrollThumbWidthPct = widthPct;
			scrollThumbLeftPct = maxScroll > 0 ? (scrollLeft / maxScroll) * (100 - widthPct) : 0;
		} else {
			scrollThumbWidthPct = 100;
			scrollThumbLeftPct = 0;
		}
	}

	function attachCategoryScroll(node: HTMLDivElement) {
		categoryStripRef = node;
		let rafId: number | null = null;
		const update = () => updateCategoryScrollMetrics(node);
		const scheduleUpdate = () => {
			if (rafId !== null) return;
			rafId = requestAnimationFrame(() => {
				rafId = null;
				update();
			});
		};
		update();
		node.addEventListener('scroll', update, { passive: true });
		const resizeObserver =
			typeof ResizeObserver !== 'undefined' ? new ResizeObserver(scheduleUpdate) : null;
		resizeObserver?.observe(node);
		if (node.firstElementChild) {
			resizeObserver?.observe(node.firstElementChild);
		}
		return () => {
			if (rafId !== null) cancelAnimationFrame(rafId);
			node.removeEventListener('scroll', update);
			resizeObserver?.disconnect();
			if (categoryStripRef === node) {
				categoryStripRef = null;
			}
		};
	}

	function scrollCategoryBar(direction: 'left' | 'right') {
		const el = categoryStripRef;
		if (!el) return;
		const delta = Math.max(180, Math.round(el.clientWidth * 0.65));
		el.scrollBy({
			left: direction === 'left' ? -delta : delta,
			behavior: 'smooth'
		});
	}

	$effect(() => {
		const currentType = activeType;
		const el = categoryStripRef;
		if (!el) return;
		const activeTab = el.querySelector<HTMLElement>(`[data-category-type="${currentType}"]`);
		activeTab?.scrollIntoView({ behavior: 'smooth', inline: 'nearest', block: 'nearest' });
		updateCategoryScrollMetrics(el);
	});
</script>

<div class="flex w-full min-w-0 flex-col gap-3">
	{#if showCategoryTabs}
		<!-- Mobile-First Scrollable Categories Bar with Clear Edge Fades, Arrows & Scroll Progress Indicator -->
		<div class={cn('flex w-full min-w-0 flex-col gap-1.5', categoryTabsClass)}>
			<div class="relative w-full min-w-0 rounded-2xl bg-muted ring-1 ring-border/50">
				{#if canScrollLeft}
					<div
						aria-hidden="true"
						class="pointer-events-none absolute inset-y-0 left-0 z-10 w-10 rounded-l-2xl bg-gradient-to-r from-muted via-muted/90 to-transparent"
					></div>
					<Button
						type="button"
						variant="ghost"
						size="icon-xs"
						onclick={() => scrollCategoryBar('left')}
						aria-label="Scroll categories left"
						class="absolute top-1/2 left-1 z-20 -translate-y-1/2 rounded-full bg-background/90 shadow-xs ring-1 ring-border/60 hover:bg-background"
					>
						<HugeiconsIcon icon={ArrowLeft01Icon} strokeWidth={2} />
					</Button>
				{/if}

				<div
					{@attach attachCategoryScroll}
					class="w-full min-w-0 [scrollbar-width:none] overflow-x-auto scroll-smooth rounded-2xl [&::-webkit-scrollbar]:hidden"
				>
					<Tabs.Root
						value={activeType}
						onValueChange={(val) => {
							if (isElementType(val)) onSelectCategory?.(val);
						}}
					>
						<Tabs.List
							class="h-11 w-max min-w-full justify-start gap-0.5 rounded-2xl bg-transparent p-1 sm:h-10"
						>
							{#each COMPENDIUM_CATEGORIES as cat (cat.type)}
								{@const CatIcon = CATEGORY_ICONS[cat.type]}
								<Tabs.Trigger
									value={cat.type}
									data-category-type={cat.type}
									class="h-9 flex-none shrink-0 gap-1.5 rounded-xl px-3 text-xs whitespace-nowrap sm:h-8 sm:text-sm"
								>
									<HugeiconsIcon icon={CatIcon} strokeWidth={2} class="size-4 shrink-0" />
									<span>{cat.label}</span>
								</Tabs.Trigger>
							{/each}
						</Tabs.List>
					</Tabs.Root>
				</div>

				{#if canScrollRight}
					<div
						aria-hidden="true"
						class="pointer-events-none absolute inset-y-0 right-0 z-10 w-10 rounded-r-2xl bg-gradient-to-l from-muted via-muted/90 to-transparent"
					></div>
					<Button
						type="button"
						variant="ghost"
						size="icon-xs"
						onclick={() => scrollCategoryBar('right')}
						aria-label="Scroll categories right"
						class="absolute top-1/2 right-1 z-20 -translate-y-1/2 rounded-full bg-background/90 shadow-xs ring-1 ring-border/60 hover:bg-background"
					>
						<HugeiconsIcon icon={ArrowRight01Icon} strokeWidth={2} />
					</Button>
				{/if}
			</div>

			{#if isCategoryBarScrollable}
				<div class="flex items-center gap-2 px-1" aria-hidden="true">
					<div class="relative h-1 min-w-0 flex-1 overflow-hidden rounded-full bg-muted">
						<div
							class="absolute inset-y-0 rounded-full bg-primary/65 transition-[left,width] duration-75"
							style:width={`${scrollThumbWidthPct}%`}
							style:left={`${scrollThumbLeftPct}%`}
						></div>
					</div>
					<span class="shrink-0 text-[11px] text-muted-foreground">
						{#if canScrollRight && !canScrollLeft}
							Scroll categories →
						{:else if canScrollLeft && !canScrollRight}
							← Scroll categories
						{:else}
							← Scroll →
						{/if}
					</span>
				</div>
			{/if}
		</div>
	{/if}

	<!-- Active Category Banner + Filter & Sort Controls (Mobile-First) -->
	<Card.Root class={cn('w-full min-w-0', showHeader ? 'py-3.5 sm:py-4' : 'py-3')}>
		<Card.Content
			class={cn(
				'flex min-w-0 flex-col px-3.5 py-0 sm:px-4',
				showHeader ? 'gap-3.5 sm:gap-4' : 'gap-3'
			)}
		>
			<div
				class="flex min-w-0 flex-col gap-3.5 xl:flex-row xl:items-start xl:justify-between xl:gap-6"
			>
				{#if showHeader}
					<div class="flex min-w-0 flex-1 flex-col gap-1">
						<div class="flex flex-wrap items-center gap-2">
							<h1 class="text-lg font-bold tracking-tight sm:text-xl">{activeCategory.label}</h1>
							<Badge variant="secondary">
								{entryCount}
								{entryCount === 1 ? activeCategory.singular : activeCategory.label}
							</Badge>
						</div>
						<p
							class="line-clamp-2 text-xs leading-relaxed text-muted-foreground sm:line-clamp-none sm:text-sm"
						>
							{activeCategory.blurb}
						</p>
					</div>
				{/if}

				<!-- Search (top) + Sources, Filter, Sort & View Mode Controls (bottom) -->
				<div
					class={cn(
						'flex w-full min-w-0 shrink-0 flex-col gap-2.5',
						showHeader &&
							(facetsInRail ? 'xl:w-[26rem] 2xl:w-[30rem]' : 'xl:w-[32rem] 2xl:w-[36rem]')
					)}
				>
					<InputGroup.Root class="w-full">
						<InputGroup.Addon align="inline-start">
							<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
						</InputGroup.Addon>
						<InputGroup.Input
							type="search"
							placeholder={`Search ${activeCategory.label.toLowerCase()}...`}
							value={searchQuery}
							oninput={(e) => onSearchInput(e.currentTarget.value)}
							onkeydown={(e) => {
								if (e.key === 'Enter') {
									e.preventDefault();
									onSearchSubmit?.();
								}
							}}
							aria-label={`Search ${activeCategory.label}`}
						/>
						{#if searchQuery}
							<InputGroup.Addon align="inline-end">
								<InputGroup.Button
									size="icon-xs"
									variant="ghost"
									onclick={onClearSearch}
									aria-label="Clear search"
								>
									<HugeiconsIcon icon={Cancel01Icon} strokeWidth={2} />
								</InputGroup.Button>
							</InputGroup.Addon>
						{/if}
					</InputGroup.Root>

					<!-- Mobile-first wrapping control bar -->
					<div
						class={cn(
							'flex min-w-0 flex-wrap items-center gap-2',
							showHeader ? 'justify-between sm:justify-start xl:justify-end' : 'justify-between'
						)}
					>
						<!-- Left cluster: Mobile Categories & Filters Drawer Trigger (or inline Sources + Filters when not using rail) -->
						{#if facetsInRail && onOpenMobileRail}
							<Button
								type="button"
								variant={mobileFacetCount > 0 ? 'secondary' : 'outline'}
								size="sm"
								onclick={onOpenMobileRail}
								class="min-h-9 lg:hidden"
							>
								<HugeiconsIcon
									icon={FilterHorizontalIcon}
									strokeWidth={2}
									data-icon="inline-start"
								/>
								<span>Browse &amp; Filters</span>
								{#if mobileFacetCount > 0}
									<Badge variant="default" class="ms-0.5 px-1.5 py-0 text-[10px]">
										{mobileFacetCount}
									</Badge>
								{/if}
							</Button>
						{:else}
							<div
								class={cn('flex min-w-0 flex-wrap items-center gap-2', facetsInRail && 'lg:hidden')}
							>
								{#if onSourcesChange && (books.length > 0 || selectedSourceIds !== null)}
									<CompendiumSourcesPopover
										{books}
										{selectedSourceIds}
										savedPreference={savedSourcesPreference}
										{onSourcesChange}
										onToggleRemember={onToggleRememberSources}
										onSaveCurrentAsDefault={onSaveSourcesAsDefault}
										onRestoreSavedDefault={onRestoreSavedSources}
										class="max-w-44 sm:max-w-52"
									/>
								{/if}

								{#if activeCategory.filters.length > 0}
									<Button
										variant={filtersOpen || activeFilterList.length > 0 ? 'secondary' : 'outline'}
										size="sm"
										onclick={() => (filtersOpen = !filtersOpen)}
										aria-expanded={filtersOpen}
									>
										<HugeiconsIcon
											icon={FilterHorizontalIcon}
											strokeWidth={2}
											data-icon="inline-start"
										/>
										<span>Filters</span>
										{#if activeFilterList.length > 0}
											<Badge variant="default" class="ms-0.5 px-1.5 py-0 text-[10px]">
												{activeFilterList.length}
											</Badge>
										{/if}
									</Button>
								{/if}
							</div>
						{/if}

						<!-- Right cluster: Sort Select + Order Button + View Mode Toggle -->
						<div class="flex min-w-0 flex-wrap items-center gap-2">
							<div class="flex items-center gap-1.5">
								<Select.Root
									type="single"
									value={sortBy}
									onValueChange={(val) => {
										if (val) onSortByChange(val);
									}}
								>
									<Select.Trigger size="sm" aria-label="Sort by field" class="max-w-40">
										<span class="shrink-0 text-xs text-muted-foreground">Sort:</span>
										<span class="truncate font-medium">{currentSortLabel}</span>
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
									onclick={onToggleSortOrder}
									aria-label={`Sort order: ${sortOrder === 'asc' ? 'Ascending' : 'Descending'}`}
									title={sortOrder === 'asc' ? 'Ascending' : 'Descending'}
								>
									{#if sortOrder === 'asc'}
										<HugeiconsIcon icon={ArrowUp01Icon} strokeWidth={2} />
									{:else}
										<HugeiconsIcon icon={ArrowDown01Icon} strokeWidth={2} />
									{/if}
								</Button>
							</div>

							<!-- Table vs Cards ToggleGroup -->
							<ToggleGroup.Root
								type="single"
								variant="outline"
								size="sm"
								value={viewMode}
								onValueChange={(val) => {
									if (val === 'table' || val === 'cards') {
										viewMode = val;
										onViewModeChange?.(val);
									}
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
				</div>
			</div>

			<!-- Quick Tier Toggle Bar for Classes & Talents -->
			{#if activeType === 'classes'}
				<div class="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3">
					<span class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
						Class Type
					</span>
					<ToggleGroup.Root
						type="single"
						variant="outline"
						size="sm"
						value={filters.class_tier ?? ''}
						onValueChange={(val) => onUpdateFilter('class_tier', val ?? '', true)}
						aria-label="Filter by class type"
					>
						<ToggleGroup.Item value="" class="px-3 text-xs">All Classes</ToggleGroup.Item>
						<ToggleGroup.Item value="base" class="px-3 text-xs">Base Classes</ToggleGroup.Item>
						<ToggleGroup.Item value="advanced" class="px-3 text-xs">
							Advanced Classes
						</ToggleGroup.Item>
					</ToggleGroup.Root>
				</div>
			{:else if activeType === 'talents'}
				<div class="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3">
					<span class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
						Target Class Tier
					</span>
					<ToggleGroup.Root
						type="single"
						variant="outline"
						size="sm"
						value={filters.target_class_tier ?? ''}
						onValueChange={(val) => onUpdateFilter('target_class_tier', val ?? '', true)}
						aria-label="Filter by target class tier"
					>
						<ToggleGroup.Item value="" class="px-2.5 text-xs">All</ToggleGroup.Item>
						<ToggleGroup.Item value="base" class="px-2.5 text-xs">Base</ToggleGroup.Item>
						<ToggleGroup.Item value="advanced" class="px-2.5 text-xs">Advanced</ToggleGroup.Item>
						<ToggleGroup.Item value="general" class="px-2.5 text-xs">General</ToggleGroup.Item>
					</ToggleGroup.Root>
				</div>
			{:else if activeType === 'aeons'}
				<div class="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3">
					<span class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
						Summon Type
					</span>
					<ToggleGroup.Root
						type="single"
						variant="outline"
						size="sm"
						value={filters.category ?? ''}
						onValueChange={(val) => onUpdateFilter('category', val ?? '', true)}
						aria-label="Filter by summon type"
					>
						<ToggleGroup.Item value="" class="px-3 text-xs">All Summons</ToggleGroup.Item>
						<ToggleGroup.Item value="primal" class="px-3 text-xs">Primals</ToggleGroup.Item>
						<ToggleGroup.Item value="special_summon" class="px-3 text-xs">
							Special Summons
						</ToggleGroup.Item>
					</ToggleGroup.Root>
				</div>
			{/if}

			<!-- Expandable Category-Specific Filters (only when not delegated to the Split Rail Sheet) -->
			{#if activeCategory.filters.length > 0 && filtersOpen && !(facetsInRail && onOpenMobileRail)}
				<div class={cn('border-t border-border pt-3.5', facetsInRail && 'lg:hidden')}>
					<Field.FieldGroup
						class={cn(
							'grid grid-cols-1 gap-3.5 sm:grid-cols-2',
							showHeader ? 'lg:grid-cols-4' : 'sm:grid-cols-3'
						)}
					>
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
										onValueChange={(val) => onUpdateFilter(filterDef.key, val ?? '', true)}
									>
										<ToggleGroup.Item value="">Any</ToggleGroup.Item>
										<ToggleGroup.Item value="true">Yes</ToggleGroup.Item>
										<ToggleGroup.Item value="false">No</ToggleGroup.Item>
									</ToggleGroup.Root>
								{:else if filterDef.kind === 'select' && filterDef.options}
									{@const currentVal = filters[filterDef.key] || '__all__'}
									{@const selectedOpt = filterDef.options.find(
										(o) => o.value === filters[filterDef.key]
									)}
									<Select.Root
										type="single"
										value={currentVal}
										onValueChange={(val) =>
											onUpdateFilter(filterDef.key, val === '__all__' ? '' : (val ?? ''), true)}
									>
										<Select.Trigger
											id={`filter-${filterDef.key}`}
											class="w-full"
											aria-label={filterDef.label}
										>
											<span class={cn('truncate', !selectedOpt && 'text-muted-foreground')}>
												{selectedOpt ? selectedOpt.label : filterDef.placeholder}
											</span>
										</Select.Trigger>
										<Select.Content class="max-h-72">
											<Select.Group>
												<Select.Item value="__all__" label={filterDef.placeholder}>
													{filterDef.placeholder}
												</Select.Item>
												{#each filterDef.options as opt (opt.value)}
													<Select.Item value={opt.value} label={opt.label}>
														{opt.label}
													</Select.Item>
												{/each}
											</Select.Group>
										</Select.Content>
									</Select.Root>
								{:else}
									<Input
										id={`filter-${filterDef.key}`}
										type={filterDef.kind === 'number' ? 'number' : 'text'}
										placeholder={filterDef.placeholder}
										value={filters[filterDef.key] ?? ''}
										oninput={(e) => onUpdateFilter(filterDef.key, e.currentTarget.value)}
									/>
								{/if}
							</Field.Field>
						{/each}
					</Field.FieldGroup>
				</div>
			{/if}

			<!-- Active Filter Chips -->
			{#if searchQuery.trim() || isSourceFiltered || activeFilterList.length > 0}
				<div class="flex flex-wrap items-center gap-1.5 pt-0.5 sm:gap-2">
					<span class="text-xs font-medium text-muted-foreground">Active:</span>
					{#if searchQuery.trim()}
						<Badge variant="secondary" class="max-w-full gap-1 py-1">
							<span class="truncate">Search: "{searchQuery.trim()}"</span>
							<button
								type="button"
								onclick={onClearSearch}
								aria-label="Remove search filter"
								class="-me-1 inline-flex size-5 shrink-0 items-center justify-center rounded-full hover:bg-foreground/10 hover:text-foreground"
							>
								<HugeiconsIcon icon={Cancel01Icon} strokeWidth={2} class="size-3" />
							</button>
						</Badge>
					{/if}
					{#if isSourceFiltered && onSourcesChange}
						{#if activeSourceIds.length === 0}
							<Badge variant="destructive" class="gap-1 py-1">
								<span>Sources: None</span>
								<button
									type="button"
									onclick={() => onSourcesChange(null)}
									aria-label="Enable all sources"
									class="-me-1 inline-flex size-5 shrink-0 items-center justify-center rounded-full hover:bg-foreground/10 hover:opacity-80"
								>
									<HugeiconsIcon icon={Cancel01Icon} strokeWidth={2} class="size-3" />
								</button>
							</Badge>
						{:else if activeSourceBooks.length > 0 && activeSourceBooks.length <= 2}
							{#each activeSourceBooks as book (book.uuid)}
								<Badge variant="secondary" class="max-w-full gap-1 py-1">
									<span class="truncate">Source: {book.name}</span>
									<button
										type="button"
										onclick={() => {
											const remaining = activeSourceIds.filter((id) => id !== book.uuid);
											onSourcesChange(
												remaining.length === 0
													? null
													: collapseAllSourcesSelection(remaining, books)
											);
										}}
										aria-label={`Remove source filter ${book.name}`}
										class="-me-1 inline-flex size-5 shrink-0 items-center justify-center rounded-full hover:bg-foreground/10 hover:text-foreground"
									>
										<HugeiconsIcon icon={Cancel01Icon} strokeWidth={2} class="size-3" />
									</button>
								</Badge>
							{/each}
						{:else}
							<Badge variant="secondary" class="gap-1 py-1">
								<span
									>Sources: {activeSourceIds.length} of {books.length ||
										activeSourceIds.length}</span
								>
								<button
									type="button"
									onclick={() => onSourcesChange(null)}
									aria-label="Reset sources filter to all"
									class="-me-1 inline-flex size-5 shrink-0 items-center justify-center rounded-full hover:bg-foreground/10 hover:text-foreground"
								>
									<HugeiconsIcon icon={Cancel01Icon} strokeWidth={2} class="size-3" />
								</button>
							</Badge>
						{/if}
					{/if}
					{#each activeFilterList as chip (chip.key)}
						<Badge variant="secondary" class="max-w-full gap-1 py-1">
							<span class="truncate">{chip.label}: {chip.displayValue}</span>
							<button
								type="button"
								onclick={() => onUpdateFilter(chip.key, '', true)}
								aria-label={`Remove ${chip.label} filter`}
								class="-me-1 inline-flex size-5 shrink-0 items-center justify-center rounded-full hover:bg-foreground/10 hover:text-foreground"
							>
								<HugeiconsIcon icon={Cancel01Icon} strokeWidth={2} class="size-3" />
							</button>
						</Badge>
					{/each}
					<Button variant="ghost" size="xs" onclick={onClearAllFilters}>
						<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
						<span>Reset all</span>
					</Button>
				</div>
			{/if}
		</Card.Content>
	</Card.Root>
</div>
