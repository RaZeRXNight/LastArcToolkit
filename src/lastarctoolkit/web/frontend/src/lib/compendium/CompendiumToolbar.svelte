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
	import { cn } from '#lib/utils.js';
	import {
		ArrowDown01Icon,
		ArrowUp01Icon,
		Cancel01Icon,
		FilterHorizontalIcon,
		GridViewIcon,
		LeftToRightListBulletIcon,
		RefreshIcon,
		Search01Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { CATEGORY_ICONS, COMPENDIUM_CATEGORIES } from '#lib/constants.js';
	import {
		isElementType,
		type CategoryMeta,
		type CompendiumBook,
		type ElementType
	} from './types.js';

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
		selectedSourceId?: string;
		filters: Record<string, string>;
		filtersOpen: boolean;
		activeFilterList: ActiveFilterChip[];
		sortBy: string;
		sortOrder: 'asc' | 'desc';
		viewMode: 'table' | 'cards';
		showCategoryTabs?: boolean;
		showHeader?: boolean;
		onSelectCategory?: (type: ElementType) => void;
		onSearchInput: (value: string) => void;
		onSourceChange?: (sourceId: string) => void;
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
		selectedSourceId = '',
		filters,
		filtersOpen = $bindable(false),
		activeFilterList,
		sortBy,
		sortOrder,
		viewMode = $bindable('table'),
		showCategoryTabs = true,
		showHeader = true,
		onSelectCategory,
		onSearchInput,
		onSourceChange,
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

	let currentSourceLabel = $derived(
		selectedSourceId
			? (books.find((b) => b.uuid === selectedSourceId)?.name ?? 'Selected Source')
			: 'All Sources'
	);
</script>

<div class="flex flex-col gap-3">
	{#if showCategoryTabs}
		<div class="overflow-x-auto rounded-4xl bg-muted">
			<Tabs.Root
				value={activeType}
				onValueChange={(val) => {
					if (isElementType(val)) onSelectCategory?.(val);
				}}
			>
				<Tabs.List class="w-max min-w-full justify-start">
					{#each COMPENDIUM_CATEGORIES as cat (cat.type)}
						{@const CatIcon = CATEGORY_ICONS[cat.type]}
						<Tabs.Trigger value={cat.type} class="gap-1.5 rounded-4xl px-3">
							<HugeiconsIcon icon={CatIcon} strokeWidth={2} class="size-4" />
							<span>{cat.label}</span>
						</Tabs.Trigger>
					{/each}
				</Tabs.List>
			</Tabs.Root>
		</div>
	{/if}

	<!-- Active Category Banner + Filter & Sort Controls -->
	<Card.Root class={cn(showHeader ? 'py-4' : 'py-3')}>
		<Card.Content class={cn('flex flex-col px-4 py-0', showHeader ? 'gap-4' : 'gap-3')}>
			<div class="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
				{#if showHeader}
					<div class="flex min-w-0 flex-1 flex-col gap-1">
						<div class="flex flex-wrap items-center gap-2.5">
							<h1 class="text-xl font-bold tracking-tight">{activeCategory.label}</h1>
							<Badge variant="secondary">
								{entryCount}
								{entryCount === 1 ? activeCategory.singular : activeCategory.label}
							</Badge>
						</div>
						<p class="text-sm text-muted-foreground">{activeCategory.blurb}</p>
					</div>
				{/if}

				<!-- Search (top) + Source, Filter, Sort & View Mode Controls (bottom) -->
				<div class={cn('flex w-full shrink-0 flex-col gap-2', showHeader && 'md:w-96 lg:w-lg')}>
					<InputGroup.Root class="w-full">
						<InputGroup.Addon align="inline-start">
							<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
						</InputGroup.Addon>
						<InputGroup.Input
							type="search"
							placeholder={`Search ${activeCategory.label.toLowerCase()} by name or text...`}
							value={searchQuery}
							oninput={(e) => onSearchInput(e.currentTarget.value)}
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

					<div
						class={cn(
							'flex flex-wrap items-center gap-2',
							showHeader ? 'justify-end' : 'justify-between'
						)}
					>
						{#if onSourceChange && (books.length > 0 || selectedSourceId)}
							<Select.Root
								type="single"
								value={selectedSourceId || '__all__'}
								onValueChange={(val) => onSourceChange(!val || val === '__all__' ? '' : val)}
							>
								<Select.Trigger
									size="sm"
									aria-label="Filter by source book"
									title={currentSourceLabel}
									class="max-w-52"
								>
									<span class="shrink-0 text-xs text-muted-foreground">Source:</span>
									<span class="truncate font-medium">{currentSourceLabel}</span>
								</Select.Trigger>
								<Select.Content class="max-h-72">
									<Select.Group>
										<Select.Item value="__all__" label="All Sources">All Sources</Select.Item>
										{#each books as book (book.uuid)}
											<Select.Item value={book.uuid} label={book.name}>
												{book.name}
											</Select.Item>
										{/each}
									</Select.Group>
								</Select.Content>
							</Select.Root>
						{/if}

						{#if activeCategory.filters.length > 0}
							<Button
								variant={filtersOpen || activeFilterList.length > 0 ? 'secondary' : 'outline'}
								size="sm"
								onclick={() => (filtersOpen = !filtersOpen)}
							>
								<HugeiconsIcon
									icon={FilterHorizontalIcon}
									strokeWidth={2}
									data-icon="inline-start"
								/>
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
									if (val) onSortByChange(val);
								}}
							>
								<Select.Trigger size="sm" aria-label="Sort by field">
									<span class="text-xs text-muted-foreground">Sort:</span>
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
								onclick={onToggleSortOrder}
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

			<!-- Expandable Category-Specific Filters -->
			{#if activeCategory.filters.length > 0 && filtersOpen}
				<div class="border-t border-border pt-4">
					<Field.FieldGroup
						class={cn(
							'grid grid-cols-1 gap-4 sm:grid-cols-2',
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
											<span class={cn(!selectedOpt && 'text-muted-foreground')}>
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
			{#if searchQuery.trim() || selectedSourceId || activeFilterList.length > 0}
				<div class="flex flex-wrap items-center gap-2 pt-1">
					<span class="text-xs font-medium text-muted-foreground">Active filters:</span>
					{#if searchQuery.trim()}
						<Badge variant="secondary" class="gap-1">
							<span>Search: "{searchQuery.trim()}"</span>
							<button
								type="button"
								onclick={onClearSearch}
								aria-label="Remove search filter"
								class="ms-1 hover:text-foreground"
							>
								<HugeiconsIcon icon={Cancel01Icon} strokeWidth={2} class="size-3" />
							</button>
						</Badge>
					{/if}
					{#if selectedSourceId && onSourceChange}
						<Badge variant="secondary" class="gap-1">
							<span>Source: {currentSourceLabel}</span>
							<button
								type="button"
								onclick={() => onSourceChange('')}
								aria-label="Remove source filter"
								class="ms-1 hover:text-foreground"
							>
								<HugeiconsIcon icon={Cancel01Icon} strokeWidth={2} class="size-3" />
							</button>
						</Badge>
					{/if}
					{#each activeFilterList as chip (chip.key)}
						<Badge variant="secondary" class="gap-1">
							<span>{chip.label}: {chip.displayValue}</span>
							<button
								type="button"
								onclick={() => onUpdateFilter(chip.key, '', true)}
								aria-label={`Remove ${chip.label} filter`}
								class="ms-1 hover:text-foreground"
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
