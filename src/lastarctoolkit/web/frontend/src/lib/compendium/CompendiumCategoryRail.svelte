<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import * as Select from '#lib/components/ui/select/index.js';
	import * as ToggleGroup from '#lib/components/ui/toggle-group/index.js';
	import { CATEGORY_ICONS, COMPENDIUM_CATEGORIES, COMPENDIUM_DOMAINS } from '#lib/constants.js';
	import { cn } from '#lib/utils.js';
	import { ArrowDown01Icon, RefreshIcon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import CompendiumSourcesPopover from './CompendiumSourcesPopover.svelte';
	import type { CategoryMeta, CompendiumBook, ElementType } from './types.js';
	import { resolveEffectiveSourceIds, type SavedSourcesPreference } from './url-state.js';

	interface Props {
		activeType: ElementType;
		activeCategory: CategoryMeta;
		books?: CompendiumBook[];
		selectedSourceIds?: string[] | null;
		savedSourcesPreference?: SavedSourcesPreference;
		filters: Record<string, string>;
		activeFilterCount?: number;
		idPrefix?: string;
		class?: string;
		onSelectCategory: (type: ElementType) => void;
		onSourcesChange?: (nextSourceIds: string[] | null) => void;
		onToggleRememberSources?: (remember: boolean) => void;
		onSaveSourcesAsDefault?: () => void;
		onRestoreSavedSources?: () => void;
		onUpdateFilter: (key: string, value: string, immediate?: boolean) => void;
		onClearAllFilters: () => void;
	}

	let {
		activeType,
		activeCategory,
		books = [],
		selectedSourceIds = null,
		savedSourcesPreference = { remember: true, sourceIds: null },
		filters,
		activeFilterCount = 0,
		idPrefix = 'rail',
		class: className,
		onSelectCategory,
		onSourcesChange,
		onToggleRememberSources,
		onSaveSourcesAsDefault,
		onRestoreSavedSources,
		onUpdateFilter,
		onClearAllFilters
	}: Props = $props();

	const CATEGORIES_BY_DOMAIN = COMPENDIUM_DOMAINS.map((domain) => ({
		domain,
		categories: COMPENDIUM_CATEGORIES.filter((cat) => cat.domain === domain.id)
	}));

	let activeSourceIds = $derived(resolveEffectiveSourceIds(selectedSourceIds, books));
	let isSourceFiltered = $derived(
		selectedSourceIds !== null && (books.length === 0 || activeSourceIds.length < books.length)
	);
	let showSourcesFacet = $derived(
		Boolean(onSourcesChange && (books.length > 0 || selectedSourceIds !== null))
	);
	let hasAnyFacetControls = $derived(showSourcesFacet || activeCategory.filters.length > 0);
	let hasActiveFacets = $derived(isSourceFiltered || activeFilterCount > 0);
</script>

<aside
	aria-label="Compendium categories and facet filters"
	class={cn('flex min-h-0 flex-col gap-4 overflow-hidden', className)}
>
	<!-- Domain-Grouped Vertical Category Selection Card (independently scrollable on short viewports) -->
	<Card.Root
		class={cn(
			'flex min-h-0 w-full shrink-0 flex-col gap-0 overflow-hidden py-3',
			hasAnyFacetControls ? 'max-h-[52%]' : 'max-h-full'
		)}
	>
		<Card.Content class="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto px-3.5 py-0">
			{#each CATEGORIES_BY_DOMAIN as group (group.domain.id)}
				<div class="flex flex-col gap-1">
					<span
						class="px-1 text-[11px] font-semibold tracking-wider text-muted-foreground uppercase"
					>
						{group.domain.title}
					</span>
					<nav
						aria-label={group.domain.title}
						class="flex flex-col divide-y divide-border border-t border-b border-border"
					>
						{#each group.categories as cat (cat.type)}
							{@const CatIcon = CATEGORY_ICONS[cat.type]}
							{@const isCurrent = activeType === cat.type}
							<button
								type="button"
								onclick={() => onSelectCategory(cat.type)}
								aria-current={isCurrent ? 'page' : undefined}
								class={cn(
									'flex w-full items-center gap-2.5 border-l-2 px-2.5 py-1.5 text-left text-sm transition-colors',
									isCurrent
										? 'border-l-primary bg-muted/60 font-semibold text-foreground'
										: 'border-l-transparent text-muted-foreground hover:bg-muted/30 hover:text-foreground'
								)}
							>
								<HugeiconsIcon
									icon={CatIcon}
									strokeWidth={2}
									class={cn(
										'size-4 shrink-0',
										isCurrent ? 'text-primary' : 'text-muted-foreground'
									)}
								/>
								<span class="truncate">{cat.label}</span>
							</button>
						{/each}
					</nav>
				</div>
			{/each}
		</Card.Content>
	</Card.Root>

	<!-- Split Rail Facet Filters & Sources Card (pinned header + independently scrollable facets) -->
	{#if hasAnyFacetControls}
		<Card.Root class="flex min-h-0 w-full flex-col gap-0 overflow-hidden py-3">
			<Card.Content class="flex min-h-0 flex-1 flex-col gap-2.5 px-3.5 py-0">
				<div class="flex shrink-0 items-center justify-between gap-2 px-0.5">
					<div class="flex min-w-0 items-center gap-1.5">
						<span
							class="truncate text-[11px] font-semibold tracking-wider text-secondary uppercase dark:text-accent"
						>
							{activeCategory.label} Facets
						</span>
						{#if activeFilterCount + (isSourceFiltered ? 1 : 0) > 0}
							<Badge variant="default" class="h-4 px-1.5 py-0 text-[10px]">
								{activeFilterCount + (isSourceFiltered ? 1 : 0)}
							</Badge>
						{/if}
					</div>
					{#if hasActiveFacets}
						<Button
							type="button"
							variant="ghost"
							size="xs"
							onclick={onClearAllFilters}
							class="h-6 shrink-0 px-1.5 text-[11px] text-muted-foreground hover:text-foreground"
						>
							<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
							<span>Reset</span>
						</Button>
					{/if}
				</div>

				<section
					aria-label={`${activeCategory.label} facets`}
					class="flex min-h-0 flex-1 flex-col divide-y divide-border overflow-y-auto border-t border-b border-border pr-0.5"
				>
					<!-- Sources Facet -->
					{#if showSourcesFacet && onSourcesChange}
						<details open class="group py-2.5">
							<summary
								class="flex cursor-pointer list-none items-center justify-between gap-2 px-0.5 text-xs font-semibold text-foreground select-none [&::-webkit-details-marker]:hidden"
							>
								<span class="flex items-center gap-1.5">
									<span>Sources</span>
									{#if isSourceFiltered}
										<span class="size-1.5 rounded-full bg-primary" aria-hidden="true"></span>
									{/if}
								</span>
								<HugeiconsIcon
									icon={ArrowDown01Icon}
									strokeWidth={2}
									class="size-3.5 shrink-0 text-muted-foreground transition-transform duration-150 group-open:rotate-180"
								/>
							</summary>
							<div class="mt-2">
								<CompendiumSourcesPopover
									{books}
									{selectedSourceIds}
									savedPreference={savedSourcesPreference}
									{onSourcesChange}
									onToggleRemember={onToggleRememberSources}
									onSaveCurrentAsDefault={onSaveSourcesAsDefault}
									onRestoreSavedDefault={onRestoreSavedSources}
									class="w-full"
								/>
							</div>
						</details>
					{/if}

					<!-- Category-Specific Facets -->
					{#each activeCategory.filters as filterDef (filterDef.key)}
						{@const hasVal = Boolean(filters[filterDef.key]?.trim())}
						<details open class="group py-2.5">
							<summary
								class="flex cursor-pointer list-none items-center justify-between gap-2 px-0.5 text-xs font-semibold text-foreground select-none [&::-webkit-details-marker]:hidden"
							>
								<span class="flex min-w-0 items-center gap-1.5">
									<span class="truncate">{filterDef.label}</span>
									{#if hasVal}
										<span class="size-1.5 shrink-0 rounded-full bg-primary" aria-hidden="true"
										></span>
									{/if}
								</span>
								<HugeiconsIcon
									icon={ArrowDown01Icon}
									strokeWidth={2}
									class="size-3.5 shrink-0 text-muted-foreground transition-transform duration-150 group-open:rotate-180"
								/>
							</summary>

							<div class="mt-2">
								{#if filterDef.kind === 'boolean'}
									<ToggleGroup.Root
										type="single"
										variant="outline"
										size="sm"
										value={filters[filterDef.key] ?? ''}
										onValueChange={(val) => onUpdateFilter(filterDef.key, val ?? '', true)}
										class="w-full"
									>
										<ToggleGroup.Item value="" class="flex-1 text-xs">Any</ToggleGroup.Item>
										<ToggleGroup.Item value="true" class="flex-1 text-xs">Yes</ToggleGroup.Item>
										<ToggleGroup.Item value="false" class="flex-1 text-xs">No</ToggleGroup.Item>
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
											id={`${idPrefix}-filter-${filterDef.key}`}
											size="sm"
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
										id={`${idPrefix}-filter-${filterDef.key}`}
										type={filterDef.kind === 'number' ? 'number' : 'text'}
										placeholder={filterDef.placeholder}
										value={filters[filterDef.key] ?? ''}
										oninput={(e) => onUpdateFilter(filterDef.key, e.currentTarget.value)}
										class="h-8 text-xs"
									/>
								{/if}
							</div>
						</details>
					{/each}
				</section>
			</Card.Content>
		</Card.Root>
	{/if}
</aside>
