<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Empty from '#lib/components/ui/empty/index.js';
	import * as Field from '#lib/components/ui/field/index.js';
	import * as InputGroup from '#lib/components/ui/input-group/index.js';
	import * as ScrollArea from '#lib/components/ui/scroll-area/index.js';
	import * as Select from '#lib/components/ui/select/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import * as Table from '#lib/components/ui/table/index.js';
	import * as ToggleGroup from '#lib/components/ui/toggle-group/index.js';
	import {
		CATEGORY_MAP,
		DOT_FRAMES,
		LOADING_DOTS_INTERVAL_MS,
		MAX_MONSTER_COUNT
	} from '#lib/constants.js';
	import {
		ArrowDown01Icon,
		ArrowLeft01Icon,
		ArrowRight01Icon,
		ArrowUp01Icon,
		Cancel01Icon,
		CloudOffIcon,
		EyeIcon,
		FilterHorizontalIcon,
		GridViewIcon,
		LeftToRightListBulletIcon,
		PlusSignIcon,
		RefreshIcon,
		Search01Icon,
		SkullIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import type { BookSource, BuilderMonsterEntry, EncounterMonsterItem } from './types.js';

	interface Props {
		monsters: BuilderMonsterEntry[];
		roster: EncounterMonsterItem[];
		books: BookSource[];
		selectedCampaignId: string | null;
		selectedSourceId: string;
		searchQuery: string;
		crFilter: string;
		typeFilter: string;
		sizeFilter: string;
		levelFilter: string;
		sortBy: string;
		sortOrder: 'asc' | 'desc';
		viewMode?: 'table' | 'cards';
		offset: number;
		pageSize: number;
		loading: boolean;
		offline?: boolean;
		onViewModeChange?: (mode: 'table' | 'cards') => void;
		onRetry?: () => void;
		onSearchChange: (val: string) => void;
		onSourceChange: (val: string) => void;
		onFilterChange: (key: 'cr' | 'monster_type' | 'size' | 'level', val: string) => void;
		onSortChange: (field: string) => void;
		onToggleSortOrder: () => void;
		onToggleSortColumn?: (field: string) => void;
		onPageChange: (nextOffset: number) => void;
		onResetFilters: () => void;
		onAddMonster: (monster: BuilderMonsterEntry) => void;
		onInspectMonster: (monster: BuilderMonsterEntry) => void;
	}

	let {
		monsters,
		roster,
		books,
		selectedCampaignId,
		selectedSourceId,
		searchQuery,
		crFilter,
		typeFilter,
		sizeFilter,
		levelFilter,
		sortBy,
		sortOrder,
		viewMode = $bindable('table'),
		offset,
		pageSize,
		loading,
		offline = false,
		onViewModeChange,
		onRetry,
		onSearchChange,
		onSourceChange,
		onFilterChange,
		onSortChange,
		onToggleSortOrder,
		onToggleSortColumn,
		onPageChange,
		onResetFilters,
		onAddMonster,
		onInspectMonster
	}: Props = $props();

	let filtersOpen = $state(false);
	let viewportRef = $state<HTMLElement | null>(null);

	$effect(() => {
		void monsters;
		viewportRef?.scrollTo({ top: 0, left: 0 });
	});

	let dotStep = $state(0);
	let loadingDots = $derived(DOT_FRAMES[dotStep]);

	function trackLoadingDots(node: HTMLElement) {
		void node;
		dotStep = 0;
		const interval = setInterval(() => {
			dotStep = (dotStep + 1) % DOT_FRAMES.length;
		}, LOADING_DOTS_INTERVAL_MS);
		return () => clearInterval(interval);
	}

	const monsterMeta = CATEGORY_MAP.monsters;
	const crOptions = monsterMeta.filters.find((f) => f.key === 'cr')?.options ?? [];
	const typeOptions = monsterMeta.filters.find((f) => f.key === 'monster_type')?.options ?? [];
	const sizeOptions = monsterMeta.filters.find((f) => f.key === 'size')?.options ?? [];
	const levelOptions = monsterMeta.filters.find((f) => f.key === 'level')?.options ?? [];

	let activeFilterCount = $derived(
		[crFilter, typeFilter, sizeFilter, levelFilter, selectedSourceId].filter((v) => v.trim() !== '')
			.length
	);

	let rosterCounts = $derived.by(() => {
		const counts: Record<number, number> = {};
		for (const item of roster) {
			if (item.count > 0) {
				counts[item.monster_id] = (counts[item.monster_id] ?? 0) + item.count;
			}
		}
		return counts;
	});

	function handleSortHeaderClick(field: string) {
		if (onToggleSortColumn) {
			onToggleSortColumn(field);
		} else if (sortBy === field) {
			onToggleSortOrder();
		} else {
			onSortChange(field);
		}
	}
</script>

{#snippet colGroup()}
	<colgroup>
		<col />
		<col class="w-16" />
		<col class="hidden w-16 sm:table-column" />
		<col class="hidden w-24 md:table-column" />
		<col class="hidden w-20 sm:table-column" />
		<col class="w-28" />
	</colgroup>
{/snippet}

{#snippet sortHeader(field: string, label: string, className?: string)}
	{@const isActive = sortBy === field}
	<Table.Head class={className}>
		<button
			type="button"
			onclick={() => handleSortHeaderClick(field)}
			class="inline-flex items-center gap-1 font-semibold transition-colors hover:text-foreground"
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

<Card.Root class="py-4">
	<Card.Header class="px-4 py-0">
		<div class="flex flex-wrap items-center justify-between gap-2">
			<div class="flex flex-wrap items-center gap-2">
				<HugeiconsIcon icon={SkullIcon} strokeWidth={2} class="size-4 text-primary" />
				<Card.Title class="text-base font-bold">Bestiary Catalog</Card.Title>
				<Badge variant="secondary">{monsters.length} shown</Badge>
				{#if selectedCampaignId}
					<Badge variant="outline">Campaign Sources</Badge>
				{/if}
			</div>

			<div class="flex flex-wrap items-center gap-1.5">
				<Button
					variant={filtersOpen || activeFilterCount > 0 ? 'secondary' : 'outline'}
					size="xs"
					onclick={() => (filtersOpen = !filtersOpen)}
				>
					<HugeiconsIcon icon={FilterHorizontalIcon} strokeWidth={2} data-icon="inline-start" />
					<span>Filters</span>
					{#if activeFilterCount > 0}
						<Badge variant="default" class="ms-1 px-1.5 py-0 text-[10px]">
							{activeFilterCount}
						</Badge>
					{/if}
				</Button>

				{#if activeFilterCount > 0 || searchQuery.trim()}
					<Button variant="ghost" size="xs" onclick={onResetFilters}>
						<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
						<span>Reset</span>
					</Button>
				{/if}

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
					aria-label="Bestiary display mode"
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
	</Card.Header>

	<Card.Content class="flex flex-col gap-3 px-4 pt-3 pb-0">
		<!-- Search & Sort Row -->
		<div class="flex flex-col gap-2 sm:flex-row sm:items-center">
			<InputGroup.Root class="flex-1">
				<InputGroup.Addon align="inline-start">
					<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
				</InputGroup.Addon>
				<InputGroup.Input
					type="search"
					placeholder="Search creatures by name, type, or description..."
					value={searchQuery}
					oninput={(e) => onSearchChange(e.currentTarget.value)}
					aria-label="Search creatures"
				/>
				{#if searchQuery}
					<InputGroup.Addon align="inline-end">
						<InputGroup.Button
							size="icon-xs"
							variant="ghost"
							onclick={() => onSearchChange('')}
							aria-label="Clear search"
						>
							<HugeiconsIcon icon={Cancel01Icon} strokeWidth={2} />
						</InputGroup.Button>
					</InputGroup.Addon>
				{/if}
			</InputGroup.Root>

			<div class="flex items-center justify-end gap-1.5">
				<Select.Root
					type="single"
					value={sortBy}
					onValueChange={(val) => {
						if (val) onSortChange(val);
					}}
				>
					<Select.Trigger size="sm" aria-label="Sort bestiary by">
						<span class="text-xs text-muted-foreground">Sort:</span>
						<span class="font-medium capitalize">{sortBy}</span>
					</Select.Trigger>
					<Select.Content>
						<Select.Group>
							{#each monsterMeta.sortFields as sf (sf.value)}
								<Select.Item value={sf.value} label={sf.label}>{sf.label}</Select.Item>
							{/each}
						</Select.Group>
					</Select.Content>
				</Select.Root>

				<Button
					variant="outline"
					size="icon-sm"
					onclick={onToggleSortOrder}
					aria-label="Toggle sort order"
				>
					<HugeiconsIcon
						icon={sortOrder === 'asc' ? ArrowUp01Icon : ArrowDown01Icon}
						strokeWidth={2}
					/>
				</Button>
			</div>
		</div>

		<!-- Expandable Filter Controls -->
		{#if filtersOpen}
			<div class="border-t border-border pt-3">
				<Field.FieldGroup class="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
					<Field.Field>
						<Field.FieldLabel for="eb-filter-cr">Challenge Rating</Field.FieldLabel>
						<Select.Root
							type="single"
							value={crFilter || '__all__'}
							onValueChange={(v) => onFilterChange('cr', !v || v === '__all__' ? '' : v)}
						>
							<Select.Trigger id="eb-filter-cr" class="w-full" aria-label="Filter by CR">
								<span>{crFilter ? `CR ${crFilter}` : 'Any CR'}</span>
							</Select.Trigger>
							<Select.Content class="max-h-64">
								<Select.Group>
									<Select.Item value="__all__" label="Any CR">Any CR</Select.Item>
									{#each crOptions as opt (opt.value)}
										<Select.Item value={opt.value} label={opt.label}>{opt.label}</Select.Item>
									{/each}
								</Select.Group>
							</Select.Content>
						</Select.Root>
					</Field.Field>

					<Field.Field>
						<Field.FieldLabel for="eb-filter-type">Creature Type</Field.FieldLabel>
						<Select.Root
							type="single"
							value={typeFilter || '__all__'}
							onValueChange={(v) => onFilterChange('monster_type', !v || v === '__all__' ? '' : v)}
						>
							<Select.Trigger id="eb-filter-type" class="w-full" aria-label="Filter by type">
								<span class="truncate">{typeFilter || 'All Types'}</span>
							</Select.Trigger>
							<Select.Content class="max-h-64">
								<Select.Group>
									<Select.Item value="__all__" label="All Types">All Types</Select.Item>
									{#each typeOptions as opt (opt.value)}
										<Select.Item value={opt.value} label={opt.label}>{opt.label}</Select.Item>
									{/each}
								</Select.Group>
							</Select.Content>
						</Select.Root>
					</Field.Field>

					<Field.Field>
						<Field.FieldLabel for="eb-filter-size">Size</Field.FieldLabel>
						<Select.Root
							type="single"
							value={sizeFilter || '__all__'}
							onValueChange={(v) => onFilterChange('size', !v || v === '__all__' ? '' : v)}
						>
							<Select.Trigger id="eb-filter-size" class="w-full" aria-label="Filter by size">
								<span>{sizeFilter || 'All Sizes'}</span>
							</Select.Trigger>
							<Select.Content class="max-h-64">
								<Select.Group>
									<Select.Item value="__all__" label="All Sizes">All Sizes</Select.Item>
									{#each sizeOptions as opt (opt.value)}
										<Select.Item value={opt.value} label={opt.label}>{opt.label}</Select.Item>
									{/each}
								</Select.Group>
							</Select.Content>
						</Select.Root>
					</Field.Field>

					<Field.Field>
						<Field.FieldLabel for="eb-filter-level">Level</Field.FieldLabel>
						<Select.Root
							type="single"
							value={levelFilter || '__all__'}
							onValueChange={(v) => onFilterChange('level', !v || v === '__all__' ? '' : v)}
						>
							<Select.Trigger id="eb-filter-level" class="w-full" aria-label="Filter by level">
								<span>{levelFilter ? `Level ${levelFilter}` : 'Any Level'}</span>
							</Select.Trigger>
							<Select.Content class="max-h-64">
								<Select.Group>
									<Select.Item value="__all__" label="Any Level">Any Level</Select.Item>
									{#each levelOptions as opt (opt.value)}
										<Select.Item value={opt.value} label={opt.label}>{opt.label}</Select.Item>
									{/each}
								</Select.Group>
							</Select.Content>
						</Select.Root>
					</Field.Field>

					<Field.Field>
						<Field.FieldLabel for="eb-filter-source">Source Book</Field.FieldLabel>
						<Select.Root
							type="single"
							value={selectedSourceId || '__all__'}
							onValueChange={(v) => onSourceChange(!v || v === '__all__' ? '' : v)}
						>
							<Select.Trigger id="eb-filter-source" class="w-full" aria-label="Filter by book">
								<span class="truncate">
									{books.find((b) => b.uuid === selectedSourceId)?.name ?? 'All Sources'}
								</span>
							</Select.Trigger>
							<Select.Content class="max-h-64">
								<Select.Group>
									<Select.Item value="__all__" label="All Sources">All Sources</Select.Item>
									{#each books as book (book.uuid)}
										<Select.Item value={book.uuid} label={book.name}>{book.name}</Select.Item>
									{/each}
								</Select.Group>
							</Select.Content>
						</Select.Root>
					</Field.Field>
				</Field.FieldGroup>
			</div>
		{/if}

		<!-- Monster Catalog Results (Table or Mobile-Friendly Cards) -->
		{#if !loading && monsters.length === 0 && offline}
			<Empty.Root class="py-8">
				<Empty.Header>
					<Empty.Media variant="icon">
						<HugeiconsIcon icon={CloudOffIcon} strokeWidth={2} />
					</Empty.Media>
					<Empty.Title>Bestiary catalog unavailable offline</Empty.Title>
					<Empty.Description>
						Connect to the Last Arc API server to search creatures. You can still configure party
						levels, review APL thresholds, and run the Live Combat Tracker using your locally stored
						characters.
					</Empty.Description>
				</Empty.Header>
				{#if onRetry}
					<Empty.Content>
						<Button variant="outline" size="sm" onclick={onRetry}>
							<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
							Retry Connection
						</Button>
					</Empty.Content>
				{/if}
			</Empty.Root>
		{:else if !loading && monsters.length === 0}
			<Empty.Root class="py-8">
				<Empty.Header>
					<Empty.Media variant="icon">
						<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
					</Empty.Media>
					<Empty.Title>No matching creatures found</Empty.Title>
					<Empty.Description>
						Try adjusting your search or resetting the bestiary filters.
					</Empty.Description>
				</Empty.Header>
				<Empty.Content>
					<Button variant="outline" size="sm" onclick={onResetFilters}>
						<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
						Reset Filters
					</Button>
				</Empty.Content>
			</Empty.Root>
		{:else if viewMode === 'cards'}
			<div class="relative flex max-h-124 min-h-60 flex-col overflow-hidden rounded-lg">
				<ScrollArea.Root bind:viewportRef orientation="vertical" class="min-h-0 flex-1 pe-3">
					<div class="grid grid-cols-1 gap-3 p-0.5 sm:grid-cols-2" aria-busy={loading}>
						{#each monsters as m (m.id)}
							{@const h = m.header ?? {}}
							{@const inRosterCount = rosterCounts[m.id] ?? 0}
							{@const xpVal = m.xp_value ?? 0}
							<Card.Root class="py-3 transition-all hover:border-primary/50">
								<Card.Header class="flex flex-col gap-2 px-3.5 py-0">
									<div class="flex items-start justify-between gap-2">
										<button
											type="button"
											onclick={() => onInspectMonster(m)}
											class="min-w-0 text-left text-sm font-bold text-foreground hover:text-primary hover:underline"
										>
											{m.name}
										</button>
										<div class="flex shrink-0 items-center gap-1">
											{#if inRosterCount > 0}
												<Badge variant="default" class="px-1.5 py-0 font-mono text-[10px]">
													&times;{inRosterCount}
												</Badge>
											{/if}
											{#if h.cr}
												<Badge variant="secondary" class="font-mono text-[10px]">CR {h.cr}</Badge>
											{/if}
										</div>
									</div>

									<div class="flex flex-wrap items-center gap-1.5">
										{#if h.level}
											<Badge variant="outline" class="font-mono text-[10px]">Lv {h.level}</Badge>
										{/if}
										{#if h.hp}
											<Badge variant="outline" class="font-mono text-[10px]">
												{h.hp} HP / {h.mp ?? '0'} MP
											</Badge>
										{/if}
										{#if xpVal > 0}
											<Badge variant="outline" class="font-mono text-[10px]">
												{xpVal.toLocaleString()} XP
											</Badge>
										{/if}
									</div>

									<div class="flex items-center justify-between gap-2 pt-1">
										<span class="truncate text-xs text-muted-foreground capitalize">
											{[h.size, h.type].filter(Boolean).join(' • ') || 'Creature'}
										</span>
										<div class="flex items-center gap-1">
											<Button
												variant="ghost"
												size="icon-xs"
												onclick={() => onInspectMonster(m)}
												aria-label={`Inspect ${m.name} statblock`}
												title="Inspect statblock"
											>
												<HugeiconsIcon icon={EyeIcon} strokeWidth={2} />
											</Button>
											<Button
												variant="secondary"
												size="xs"
												disabled={inRosterCount >= MAX_MONSTER_COUNT}
												onclick={() => onAddMonster(m)}
												aria-label={`Add ${m.name} to encounter`}
											>
												<HugeiconsIcon
													icon={PlusSignIcon}
													strokeWidth={2}
													data-icon="inline-start"
												/>
												<span>Add</span>
											</Button>
										</div>
									</div>
								</Card.Header>
							</Card.Root>
						{/each}
					</div>
				</ScrollArea.Root>

				{#if loading}
					<div
						{@attach trackLoadingDots}
						class="absolute inset-0 z-10 flex items-center justify-center rounded-lg bg-background/75 backdrop-blur-[2px]"
					>
						<div
							class="flex flex-col items-center justify-center gap-3.5 rounded-2xl border border-border bg-card px-8 py-6 shadow-lg"
						>
							<Spinner class="size-10 text-primary" />
							<p class="text-sm font-semibold text-foreground">
								Loading<span class="inline-block w-4 text-start">{loadingDots}</span>
							</p>
						</div>
					</div>
				{/if}
			</div>
		{:else}
			<div
				class="flex h-[calc(100dvh-23rem)] max-h-124 min-h-60 flex-col gap-0 overflow-hidden rounded-lg border border-border"
			>
				<!-- Fixed Table Header (outside ScrollArea) -->
				<div class="shrink-0 border-b border-border bg-muted/40">
					<Table.Root class="table-fixed">
						{@render colGroup()}
						<Table.Header class="[&_tr]:border-b-0">
							<Table.Row class="hover:bg-transparent">
								{@render sortHeader('name', 'Creature')}
								{@render sortHeader('cr', 'CR', 'text-center')}
								{@render sortHeader('level', 'Lv', 'hidden text-center sm:table-cell')}
								{@render sortHeader('hp', 'HP / MP', 'hidden text-center md:table-cell')}
								{@render sortHeader('xp', 'XP', 'hidden text-right sm:table-cell')}
								<Table.Head class="text-right">Actions</Table.Head>
							</Table.Row>
						</Table.Header>
					</Table.Root>
				</div>

				<!-- Scrollable Table Body Only -->
				<div class="relative flex min-h-0 flex-1 flex-col">
					<ScrollArea.Root bind:viewportRef orientation="both" class="min-h-0 flex-1">
						<Table.Root class="table-fixed">
							{@render colGroup()}
							<Table.Body aria-busy={loading}>
								{#each monsters as m (m.id)}
									{@const h = m.header ?? {}}
									{@const inRosterCount = rosterCounts[m.id] ?? 0}
									{@const xpVal = m.xp_value ?? 0}
									<Table.Row>
										<Table.Cell class="whitespace-normal">
											<div class="flex flex-col gap-0.5">
												<div class="flex flex-wrap items-center gap-1.5">
													<button
														type="button"
														onclick={() => onInspectMonster(m)}
														class="text-left font-bold text-foreground hover:text-primary hover:underline"
													>
														{m.name}
													</button>
													{#if inRosterCount > 0}
														<Badge variant="default" class="px-1.5 py-0 font-mono text-[10px]">
															&times;{inRosterCount}
														</Badge>
													{/if}
												</div>
												<span class="text-xs text-muted-foreground capitalize">
													{[h.size, h.type, h.alignment].filter(Boolean).join(' • ') || 'Creature'}
												</span>
											</div>
										</Table.Cell>
										<Table.Cell class="text-center font-mono text-xs font-semibold">
											{h.cr ?? '—'}
										</Table.Cell>
										<Table.Cell class="hidden text-center font-mono text-xs sm:table-cell">
											{h.level ?? '—'}
										</Table.Cell>
										<Table.Cell class="hidden text-center font-mono text-xs md:table-cell">
											{h.hp ?? '—'} / {h.mp ?? '0'}
										</Table.Cell>
										<Table.Cell class="hidden text-right font-mono text-xs sm:table-cell">
											{xpVal > 0 ? xpVal.toLocaleString() : '—'}
										</Table.Cell>
										<Table.Cell class="text-right">
											<div class="flex items-center justify-end gap-1">
												<Button
													variant="ghost"
													size="icon-xs"
													onclick={() => onInspectMonster(m)}
													aria-label={`Inspect ${m.name} statblock`}
													title="Inspect statblock"
												>
													<HugeiconsIcon icon={EyeIcon} strokeWidth={2} />
												</Button>
												<Button
													variant="secondary"
													size="xs"
													disabled={inRosterCount >= MAX_MONSTER_COUNT}
													onclick={() => onAddMonster(m)}
													aria-label={`Add ${m.name} to encounter`}
												>
													<HugeiconsIcon
														icon={PlusSignIcon}
														strokeWidth={2}
														data-icon="inline-start"
													/>
													<span>Add</span>
												</Button>
											</div>
										</Table.Cell>
									</Table.Row>
								{/each}
							</Table.Body>
						</Table.Root>
					</ScrollArea.Root>

					{#if loading}
						<div
							{@attach trackLoadingDots}
							class="absolute inset-0 z-10 flex items-center justify-center bg-background/75 backdrop-blur-[2px]"
						>
							<div
								class="flex flex-col items-center justify-center gap-3.5 rounded-2xl border border-border bg-card px-8 py-6 shadow-lg"
							>
								<Spinner class="size-10 text-primary" />
								<p class="text-sm font-semibold text-foreground">
									Loading<span class="inline-block w-4 text-start">{loadingDots}</span>
								</p>
							</div>
						</div>
					{/if}
				</div>
			</div>
		{/if}

		<!-- Pagination Row -->
		{#if monsters.length > 0 || offset > 0}
			<div class="flex items-center justify-between gap-2 pt-1">
				<span class="text-xs text-muted-foreground">
					Showing {offset + 1}–{offset + monsters.length}
				</span>
				<div class="flex items-center gap-1.5">
					<Button
						variant="outline"
						size="xs"
						disabled={offset === 0 || loading}
						onclick={() => onPageChange(Math.max(0, offset - pageSize))}
					>
						<HugeiconsIcon icon={ArrowLeft01Icon} strokeWidth={2} data-icon="inline-start" />
						Prev
					</Button>
					<Button
						variant="outline"
						size="xs"
						disabled={monsters.length < pageSize || loading}
						onclick={() => onPageChange(offset + pageSize)}
					>
						Next
						<HugeiconsIcon icon={ArrowRight01Icon} strokeWidth={2} data-icon="inline-end" />
					</Button>
				</div>
			</div>
		{/if}
	</Card.Content>
</Card.Root>
