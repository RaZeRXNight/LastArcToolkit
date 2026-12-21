<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as ScrollArea from '#lib/components/ui/scroll-area/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import * as Table from '#lib/components/ui/table/index.js';
	import { DOT_FRAMES, LOADING_DOTS_INTERVAL_MS } from '#lib/constants.js';
	import { cn } from '#lib/utils.js';
	import { ArrowDown01Icon, ArrowUp01Icon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import type { Snippet } from 'svelte';
	import {
		getEntryKey,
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

	interface Props {
		activeType: ElementType;
		entries: CompendiumEntry[];
		selectedKey: string | null;
		sortBy: string;
		sortOrder: 'asc' | 'desc';
		loading?: boolean;
		compact?: boolean;
		class?: string;
		rowAction?: Snippet<[CompendiumEntry]>;
		onToggleSortColumn: (field: string) => void;
		onSelectEntry: (entry: CompendiumEntry) => void;
	}

	let {
		activeType,
		entries,
		selectedKey,
		sortBy,
		sortOrder,
		loading = false,
		compact = false,
		class: className,
		rowAction,
		onToggleSortColumn,
		onSelectEntry
	}: Props = $props();

	let viewportRef = $state<HTMLElement | null>(null);

	$effect(() => {
		void entries;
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
</script>

{#snippet colGroup()}
	<colgroup>
		{#if activeType === 'monsters'}
			<col class="w-[34%]" />
			<col class="w-[14%]" />
			<col class="hidden w-[12%] sm:table-column" />
			<col class="hidden w-[22%] md:table-column" />
			<col class="hidden w-[18%] sm:table-column" />
		{:else if activeType === 'classes'}
			<col class="w-[34%]" />
			<col class="w-[26%]" />
			<col class="w-[26%]" />
			<col class="hidden w-[14%] sm:table-column" />
		{:else if activeType === 'races'}
			<col class="w-[30%]" />
			<col class="w-[30%]" />
			<col class="hidden w-[40%] sm:table-column" />
		{:else if activeType === 'equipage'}
			{#if compact}
				<col />
				<col class="w-24" />
			{:else}
				<col class="w-[32%]" />
				<col class="w-[24%]" />
				<col class="w-[14%]" />
				<col class="hidden w-[16%] sm:table-column" />
				<col class="hidden w-[14%] md:table-column" />
			{/if}
		{:else if activeType === 'magick'}
			<col class="w-[30%]" />
			<col class="w-[22%]" />
			<col class="w-[14%]" />
			<col class="hidden w-[16%] sm:table-column" />
			<col class="hidden w-[18%] md:table-column" />
		{:else if activeType === 'performances'}
			<col class="w-[35%]" />
			<col class="w-[45%]" />
			<col class="hidden w-[20%] sm:table-column" />
		{:else if activeType === 'skills'}
			<col class="w-[34%]" />
			<col class="w-[18%]" />
			<col class="w-[24%]" />
			<col class="hidden w-[24%] sm:table-column" />
		{:else if activeType === 'technicks'}
			<col class="w-[32%]" />
			<col class="w-[30%]" />
			<col class="hidden w-[38%] sm:table-column" />
		{:else}
			<col class="w-[35%]" />
			<col class="w-[65%]" />
		{/if}
		{#if rowAction}
			<col class="w-28" />
		{/if}
	</colgroup>
{/snippet}

{#snippet sortHeader(field: string, label: string, className?: string)}
	{@const isActive = sortBy === field}
	<Table.Head class={cn('text-start', className)}>
		<button
			type="button"
			onclick={() => onToggleSortColumn(field)}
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

<Card.Root
	class={cn(
		'flex h-[calc(100dvh-23rem)] max-h-152 min-h-80 flex-col gap-0 overflow-hidden py-0',
		className
	)}
>
	<!-- Fixed Table Header (outside ScrollArea) -->
	<div class="shrink-0 border-b border-border bg-muted/40">
		<Table.Root class="table-fixed">
			{@render colGroup()}
			<Table.Header class="[&_tr]:border-b-0">
				<Table.Row class="hover:bg-transparent">
					{@render sortHeader('name', 'Name')}

					{#if activeType === 'monsters'}
						{@render sortHeader('cr', 'CR')}
						{@render sortHeader('level', 'Level', 'hidden sm:table-cell')}
						{@render sortHeader('size', 'Size & Type', 'hidden md:table-cell')}
						{@render sortHeader('hp', 'HP / MP', 'hidden sm:table-cell')}
					{:else if activeType === 'classes'}
						{@render sortHeader('hit_points', 'Hit Points')}
						{@render sortHeader('mana_points', 'Mana Points')}
						{@render sortHeader('initiative', 'Initiative', 'hidden sm:table-cell')}
					{:else if activeType === 'races'}
						<Table.Head class="text-start font-semibold">Adjustments</Table.Head>
						<Table.Head class="hidden text-start font-semibold sm:table-cell">Traits</Table.Head>
					{:else if activeType === 'equipage'}
						{#if compact}
							{@render sortHeader('cost', 'Cost', 'text-end')}
						{:else}
							{@render sortHeader('category', 'Category')}
							{@render sortHeader('cost', 'Cost')}
							{@render sortHeader('availability', 'Availability', 'hidden sm:table-cell')}
							{@render sortHeader('bulk', 'Bulk', 'hidden md:table-cell')}
						{/if}
					{:else if activeType === 'magick'}
						{@render sortHeader('school', 'School')}
						{@render sortHeader('mp_cost', 'MP')}
						{@render sortHeader('time', 'Time', 'hidden sm:table-cell')}
						{@render sortHeader('target', 'Target', 'hidden md:table-cell')}
					{:else if activeType === 'performances'}
						{@render sortHeader('check', 'Check')}
						<Table.Head class="hidden text-start font-semibold sm:table-cell">DC Tiers</Table.Head>
					{:else if activeType === 'skills'}
						{@render sortHeader('attribute', 'Attribute')}
						{@render sortHeader('trained_only', 'Training')}
						<Table.Head class="hidden text-start font-semibold sm:table-cell">Actions</Table.Head>
					{:else if activeType === 'technicks'}
						<Table.Head class="text-start font-semibold">Prerequisites</Table.Head>
						<Table.Head class="hidden text-start font-semibold sm:table-cell">Summary</Table.Head>
					{:else}
						<Table.Head class="text-start font-semibold">Description</Table.Head>
					{/if}
					{#if rowAction}
						<Table.Head class="text-end font-semibold">Action</Table.Head>
					{/if}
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
					{#each entries as entry (getEntryKey(activeType, entry))}
						{@const entryKey = getEntryKey(activeType, entry)}
						{@const isSelected = selectedKey === entryKey}
						<Table.Row
							onclick={() => onSelectEntry(entry)}
							onkeydown={(e) => {
								if (e.key === 'Enter' || e.key === ' ') {
									e.preventDefault();
									onSelectEntry(entry);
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
							<Table.Cell class="font-semibold whitespace-normal">
								{#if compact && activeType === 'equipage'}
									{@const eq = entry as EquipageEntry}
									<div class="flex min-w-0 flex-col gap-1">
										<span class="truncate text-foreground">{eq.name}</span>
										<div class="flex flex-wrap items-center gap-1.5 text-[11px] font-normal">
											<Badge variant="outline" class="h-4 px-1.5 text-[10px]">
												{eq.category}
											</Badge>
											{#if eq.availability}
												<span class="text-muted-foreground">{eq.availability}</span>
											{/if}
											{#if eq.bulk}
												<span class="text-muted-foreground">· {eq.bulk}</span>
											{/if}
										</div>
									</div>
								{:else}
									<span class="text-foreground">{entry.name}</span>
								{/if}
							</Table.Cell>

							{#if activeType === 'monsters'}
								{@const m = entry as MonsterEntry}
								<Table.Cell class="whitespace-normal">
									{#if m.header?.cr}
										<Badge variant="secondary">CR {m.header.cr}</Badge>
									{:else}
										<span class="text-muted-foreground">—</span>
									{/if}
								</Table.Cell>
								<Table.Cell class="hidden font-mono text-xs whitespace-normal sm:table-cell">
									{m.header?.level ? `Lv. ${m.header.level}` : '—'}
								</Table.Cell>
								<Table.Cell
									class="hidden text-xs whitespace-normal text-muted-foreground capitalize md:table-cell"
								>
									{[m.header?.size, m.header?.type].filter(Boolean).join(' ') || '—'}
								</Table.Cell>
								<Table.Cell class="hidden font-mono text-xs whitespace-normal sm:table-cell">
									{m.header?.hp ?? '—'}{m.header?.mp ? ` / ${m.header.mp} MP` : ''}
								</Table.Cell>
							{:else if activeType === 'classes'}
								{@const c = entry as ClassEntry}
								<Table.Cell class="text-xs whitespace-normal">
									{c.hit_points || '—'}
								</Table.Cell>
								<Table.Cell class="text-xs whitespace-normal">
									{c.mana_points || '—'}
								</Table.Cell>
								<Table.Cell class="hidden font-mono text-xs whitespace-normal sm:table-cell">
									{c.initiative || '—'}
								</Table.Cell>
							{:else if activeType === 'races'}
								{@const r = entry as RaceEntry}
								<Table.Cell class="text-xs whitespace-normal">
									{r.metadata?.attribute_adjustments || Object.values(r.metadata ?? {})[0] || '—'}
								</Table.Cell>
								<Table.Cell
									class="hidden text-xs whitespace-normal text-muted-foreground sm:table-cell"
								>
									{r.traits
										?.filter((t) => !/^(special senses|known languages?)$/i.test(t.name))
										.map((t) => t.name)
										.join(', ') || '—'}
								</Table.Cell>
							{:else if activeType === 'equipage'}
								{@const eq = entry as EquipageEntry}
								{#if compact}
									<Table.Cell class="text-end font-mono text-xs whitespace-nowrap">
										{eq.cost ? `${eq.cost} gil` : '—'}
									</Table.Cell>
								{:else}
									<Table.Cell class="whitespace-normal">
										<Badge variant="outline">{eq.category}</Badge>
									</Table.Cell>
									<Table.Cell class="font-mono text-xs whitespace-normal">
										{eq.cost ? `${eq.cost} gil` : '—'}
									</Table.Cell>
									<Table.Cell class="hidden text-xs whitespace-normal sm:table-cell">
										{eq.availability || '—'}
									</Table.Cell>
									<Table.Cell
										class="hidden text-xs whitespace-normal text-muted-foreground md:table-cell"
									>
										{eq.bulk || '—'}
									</Table.Cell>
								{/if}
							{:else if activeType === 'magick'}
								{@const sp = entry as MagickEntry}
								<Table.Cell class="whitespace-normal">
									{#if sp.school}
										<Badge variant="outline">{sp.school}</Badge>
									{:else}
										—
									{/if}
								</Table.Cell>
								<Table.Cell class="whitespace-normal">
									<Badge variant="secondary">{sp.mp_cost ?? 0} MP</Badge>
								</Table.Cell>
								<Table.Cell class="hidden text-xs whitespace-normal sm:table-cell">
									{sp.time || '—'}
								</Table.Cell>
								<Table.Cell
									class="hidden text-xs whitespace-normal text-muted-foreground md:table-cell"
								>
									{sp.target || '—'}
								</Table.Cell>
							{:else if activeType === 'performances'}
								{@const p = entry as PerformanceEntry}
								<Table.Cell class="text-xs whitespace-normal">
									{p.check || '—'}
								</Table.Cell>
								<Table.Cell class="hidden text-xs whitespace-normal sm:table-cell">
									{p.dc_effects?.length ? `${p.dc_effects.length} DC tiers` : '—'}
								</Table.Cell>
							{:else if activeType === 'skills'}
								{@const sk = entry as SkillEntry}
								<Table.Cell class="whitespace-normal">
									{#if sk.attribute}
										<Badge variant="secondary">{sk.attribute}</Badge>
									{:else}
										—
									{/if}
								</Table.Cell>
								<Table.Cell class="text-xs whitespace-normal">
									{sk.trained_only ? 'Trained Only' : 'Untrained'}
								</Table.Cell>
								<Table.Cell
									class="hidden text-xs whitespace-normal text-muted-foreground sm:table-cell"
								>
									{sk.actions?.length ? `${sk.actions.length} actions` : '—'}
								</Table.Cell>
							{:else if activeType === 'technicks'}
								{@const t = entry as TechnickEntry}
								<Table.Cell class="text-xs whitespace-normal">
									{#if t.prerequisites && t.prerequisites.length > 0}
										<div class="flex flex-wrap gap-1">
											{#each t.prerequisites as pre, idx (`${pre}-${idx}`)}
												<Badge variant="outline">{pre}</Badge>
											{/each}
										</div>
									{:else}
										<span class="text-muted-foreground">None</span>
									{/if}
								</Table.Cell>
								<Table.Cell
									class="hidden text-xs whitespace-normal text-muted-foreground sm:table-cell"
								>
									<span class="line-clamp-2">{t.description || '—'}</span>
								</Table.Cell>
							{:else}
								{@const nd = entry as NamedDescription}
								<Table.Cell class="text-xs whitespace-normal text-muted-foreground">
									<span class="line-clamp-2">{nd.description || '—'}</span>
								</Table.Cell>
							{/if}
							{#if rowAction}
								<Table.Cell
									class="text-end"
									onclick={(e) => e.stopPropagation()}
									onkeydown={(e) => e.stopPropagation()}
								>
									{@render rowAction(entry)}
								</Table.Cell>
							{/if}
						</Table.Row>
					{/each}
				</Table.Body>
			</Table.Root>
		</ScrollArea.Root>

		{#if loading}
			<!-- Darkening backdrop over the table body + centered rounded box -->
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
</Card.Root>
