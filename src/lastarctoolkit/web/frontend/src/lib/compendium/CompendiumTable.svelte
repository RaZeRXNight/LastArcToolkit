<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import * as Table from '#lib/components/ui/table/index.js';
	import { DOT_FRAMES, LOADING_DOTS_INTERVAL_MS } from '#lib/constants.js';
	import { cn } from '#lib/utils.js';
	import { resolve } from '$app/paths';
	import {
		ArrowDown01Icon,
		ArrowUp01Icon,
		ArrowUpDownIcon,
		CloudOffIcon,
		HardDriveIcon,
		RefreshIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import type { Snippet } from 'svelte';
	import {
		getEntryKey,
		type AeonEntry,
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
		type SupplementalTalentTreeEntry,
		type TechnickEntry
	} from './types.js';

	interface Props {
		activeType: ElementType;
		entries: CompendiumEntry[];
		selectedKey: string | null;
		sortBy: string;
		sortOrder: 'asc' | 'desc';
		loading?: boolean;
		offline?: boolean;
		compact?: boolean;
		layout?: 'bounded' | 'fill';
		preserveScroll?: boolean;
		scrollResetKey?: string | number;
		viewportRef?: HTMLElement | null;
		class?: string;
		rowAction?: Snippet<[CompendiumEntry]>;
		footer?: Snippet;
		onToggleSortColumn: (field: string) => void;
		onSelectEntry: (entry: CompendiumEntry) => void;
		onRetry?: () => void;
	}

	let {
		activeType,
		entries,
		selectedKey,
		sortBy,
		sortOrder,
		loading = false,
		offline = false,
		compact = false,
		layout = 'bounded',
		preserveScroll = false,
		scrollResetKey,
		viewportRef = $bindable<HTMLElement | null>(null),
		class: className,
		rowAction,
		footer,
		onToggleSortColumn,
		onSelectEntry,
		onRetry
	}: Props = $props();

	$effect(() => {
		if (preserveScroll) {
			void scrollResetKey;
		} else {
			void entries;
		}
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

{#snippet sortHeader(field: string, label: string, headClass?: string, alignEnd = false)}
	{@const isActive = sortBy === field}
	<Table.Head
		aria-sort={isActive ? (sortOrder === 'asc' ? 'ascending' : 'descending') : 'none'}
		class={cn(alignEnd ? 'text-end' : 'text-start', headClass)}
	>
		<button
			type="button"
			onclick={() => onToggleSortColumn(field)}
			aria-label={`Sort by ${label}${isActive ? ` (currently ${sortOrder === 'asc' ? 'ascending' : 'descending'})` : ''}`}
			class={cn(
				'group/sort inline-flex items-center gap-1 font-semibold transition-colors outline-none hover:text-foreground focus-visible:underline',
				alignEnd && 'ms-auto flex-row-reverse',
				isActive ? 'text-foreground' : 'text-muted-foreground'
			)}
		>
			<span>{label}</span>
			{#if isActive}
				{#if sortOrder === 'asc'}
					<HugeiconsIcon
						icon={ArrowUp01Icon}
						strokeWidth={2.25}
						class="size-3.5 shrink-0 text-primary"
					/>
				{:else}
					<HugeiconsIcon
						icon={ArrowDown01Icon}
						strokeWidth={2.25}
						class="size-3.5 shrink-0 text-primary"
					/>
				{/if}
			{:else}
				<HugeiconsIcon
					icon={ArrowUpDownIcon}
					strokeWidth={1.75}
					class="size-3.5 shrink-0 opacity-50 transition-opacity group-hover/sort:opacity-100"
				/>
			{/if}
		</button>
	</Table.Head>
{/snippet}

<Card.Root
	class={cn(
		'endless-scroll-shell gap-0 py-0',
		layout === 'fill' ? 'endless-scroll-shell--fill' : 'endless-scroll-shell--bounded',
		className
	)}
>
	<!-- Single unified responsive table with sticky header so columns always resize and align cleanly -->
	<div bind:this={viewportRef} class="endless-scroll-viewport endless-scroll-viewport--xy">
		<table data-slot="table" class="w-full caption-bottom border-collapse text-sm">
			<Table.Header class="endless-scroll-sticky-head">
				<Table.Row class="hover:bg-transparent">
					{@render sortHeader('name', 'Name', 'min-w-36')}

					{#if activeType === 'monsters'}
						{@render sortHeader('cr', 'CR', 'w-24')}
						{@render sortHeader('level', 'Level', 'hidden w-20 sm:table-cell')}
						{@render sortHeader('size', 'Size & Type', 'hidden md:table-cell')}
						{@render sortHeader('hp', 'HP / MP', 'hidden sm:table-cell')}
					{:else if activeType === 'aeons'}
						{@render sortHeader('category', 'Type', 'w-32')}
						{@render sortHeader('affinity', 'Affinity', 'w-28')}
						{@render sortHeader('idol_availability', 'Idol', 'hidden sm:table-cell')}
						<Table.Head class="hidden text-start font-semibold text-muted-foreground md:table-cell">
							Title
						</Table.Head>
					{:else if activeType === 'classes'}
						{@render sortHeader('class_tier', 'Type', 'w-28')}
						{@render sortHeader('hit_points', 'Hit Points')}
						{@render sortHeader('mana_points', 'Mana Points', 'hidden sm:table-cell')}
						{@render sortHeader('initiative', 'Initiative', 'hidden w-24 md:table-cell')}
					{:else if activeType === 'talents'}
						{@render sortHeader('target_class', 'Target Class')}
						{@render sortHeader('target_class_tier', 'Tier', 'w-28')}
						<Table.Head class="hidden text-start font-semibold text-muted-foreground sm:table-cell">
							Talents
						</Table.Head>
					{:else if activeType === 'races'}
						<Table.Head class="text-start font-semibold text-muted-foreground">
							Adjustments
						</Table.Head>
						<Table.Head class="hidden text-start font-semibold text-muted-foreground sm:table-cell">
							Traits
						</Table.Head>
					{:else if activeType === 'equipage'}
						{#if compact}
							{@render sortHeader('cost', 'Cost', 'w-24', true)}
						{:else}
							{@render sortHeader('category', 'Category')}
							{@render sortHeader('cost', 'Cost', 'w-24')}
							{@render sortHeader('availability', 'Availability', 'hidden sm:table-cell')}
							{@render sortHeader('bulk', 'Bulk', 'hidden md:table-cell')}
						{/if}
					{:else if activeType === 'magick'}
						{@render sortHeader('school', 'School')}
						{@render sortHeader('mp_cost', 'MP', 'w-20')}
						{@render sortHeader('time', 'Time', 'hidden sm:table-cell')}
						{@render sortHeader('target', 'Target', 'hidden md:table-cell')}
					{:else if activeType === 'performances'}
						{@render sortHeader('check', 'Check')}
						<Table.Head class="hidden text-start font-semibold text-muted-foreground sm:table-cell">
							DC Tiers
						</Table.Head>
					{:else if activeType === 'skills'}
						{@render sortHeader('attribute', 'Attribute', 'w-24')}
						{@render sortHeader('trained_only', 'Training')}
						<Table.Head class="hidden text-start font-semibold text-muted-foreground sm:table-cell">
							Actions
						</Table.Head>
					{:else if activeType === 'technicks'}
						<Table.Head class="text-start font-semibold text-muted-foreground">
							Prerequisites
						</Table.Head>
						<Table.Head class="hidden text-start font-semibold text-muted-foreground sm:table-cell">
							Summary
						</Table.Head>
					{:else}
						<Table.Head class="text-start font-semibold text-muted-foreground">
							Description
						</Table.Head>
					{/if}
					{#if rowAction}
						<Table.Head class="w-28 text-end font-semibold text-muted-foreground">
							Action
						</Table.Head>
					{/if}
				</Table.Row>
			</Table.Header>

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
						<Table.Cell class="font-semibold break-words whitespace-normal">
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
							<Table.Cell class="whitespace-nowrap">
								{#if m.header?.cr}
									<Badge variant="secondary">CR {m.header.cr}</Badge>
								{:else}
									<span class="text-muted-foreground">—</span>
								{/if}
							</Table.Cell>
							<Table.Cell class="hidden font-mono text-xs whitespace-nowrap sm:table-cell">
								{m.header?.level ? `Lv. ${m.header.level}` : '—'}
							</Table.Cell>
							<Table.Cell
								class="hidden text-xs break-words whitespace-normal text-muted-foreground capitalize md:table-cell"
							>
								{[m.header?.size, m.header?.type].filter(Boolean).join(' ') || '—'}
							</Table.Cell>
							<Table.Cell class="hidden font-mono text-xs whitespace-nowrap sm:table-cell">
								{m.header?.hp ?? '—'}{m.header?.mp ? ` / ${m.header.mp} MP` : ''}
							</Table.Cell>
						{:else if activeType === 'aeons'}
							{@const a = entry as AeonEntry}
							<Table.Cell class="whitespace-nowrap">
								<Badge variant={a.category === 'special_summon' ? 'secondary' : 'default'}>
									{a.category === 'special_summon' ? 'Special' : 'Primal'}
								</Badge>
							</Table.Cell>
							<Table.Cell class="whitespace-nowrap">
								{#if a.affinity}
									<Badge variant="outline">{a.affinity}</Badge>
								{:else}
									<span class="text-muted-foreground">—</span>
								{/if}
							</Table.Cell>
							<Table.Cell class="hidden text-xs whitespace-nowrap sm:table-cell">
								{a.idol_availability || a.idol_name || '—'}
							</Table.Cell>
							<Table.Cell
								class="hidden text-xs break-words whitespace-normal text-muted-foreground italic md:table-cell"
							>
								{a.title || '—'}
							</Table.Cell>
						{:else if activeType === 'classes'}
							{@const c = entry as ClassEntry}
							<Table.Cell class="whitespace-nowrap">
								<Badge variant={c.class_tier === 'advanced' ? 'default' : 'outline'}>
									{c.class_tier === 'advanced' ? 'Advanced' : 'Base'}
								</Badge>
							</Table.Cell>
							<Table.Cell class="text-xs break-words whitespace-normal">
								{c.hit_points || '—'}
							</Table.Cell>
							<Table.Cell class="hidden text-xs break-words whitespace-normal sm:table-cell">
								{c.mana_points || '—'}
							</Table.Cell>
							<Table.Cell class="hidden font-mono text-xs whitespace-nowrap md:table-cell">
								{c.initiative || '—'}
							</Table.Cell>
						{:else if activeType === 'talents'}
							{@const tr = entry as SupplementalTalentTreeEntry}
							<Table.Cell class="text-xs font-medium break-words whitespace-normal">
								{tr.target_class}
							</Table.Cell>
							<Table.Cell class="whitespace-nowrap">
								<Badge variant={tr.target_class_tier === 'advanced' ? 'default' : 'outline'}>
									{tr.target_class_tier === 'advanced'
										? 'Advanced'
										: tr.target_class_tier === 'general'
											? 'General'
											: 'Base'}
								</Badge>
							</Table.Cell>
							<Table.Cell
								class="hidden text-xs break-words whitespace-normal text-muted-foreground sm:table-cell"
							>
								{#if tr.talents?.length}
									<span class="line-clamp-2">
										{tr.talents.length} ({tr.talents.map((t) => t.name).join(', ')})
									</span>
								{:else}
									—
								{/if}
							</Table.Cell>
						{:else if activeType === 'races'}
							{@const r = entry as RaceEntry}
							<Table.Cell class="text-xs break-words whitespace-normal">
								{r.metadata?.attribute_adjustments || Object.values(r.metadata ?? {})[0] || '—'}
							</Table.Cell>
							<Table.Cell
								class="hidden text-xs break-words whitespace-normal text-muted-foreground sm:table-cell"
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
								<Table.Cell class="font-mono text-xs whitespace-nowrap">
									{eq.cost ? `${eq.cost} gil` : '—'}
								</Table.Cell>
								<Table.Cell class="hidden text-xs whitespace-nowrap sm:table-cell">
									{eq.availability || '—'}
								</Table.Cell>
								<Table.Cell
									class="hidden text-xs break-words whitespace-normal text-muted-foreground md:table-cell"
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
									<span class="text-muted-foreground">—</span>
								{/if}
							</Table.Cell>
							<Table.Cell class="whitespace-nowrap">
								<Badge variant="secondary">{sp.mp_cost ?? 0} MP</Badge>
							</Table.Cell>
							<Table.Cell class="hidden text-xs break-words whitespace-normal sm:table-cell">
								{sp.time || '—'}
							</Table.Cell>
							<Table.Cell
								class="hidden text-xs break-words whitespace-normal text-muted-foreground md:table-cell"
							>
								{sp.target || '—'}
							</Table.Cell>
						{:else if activeType === 'performances'}
							{@const p = entry as PerformanceEntry}
							<Table.Cell class="text-xs break-words whitespace-normal">
								{p.check || '—'}
							</Table.Cell>
							<Table.Cell class="hidden text-xs whitespace-nowrap sm:table-cell">
								{p.dc_effects?.length ? `${p.dc_effects.length} DC tiers` : '—'}
							</Table.Cell>
						{:else if activeType === 'skills'}
							{@const sk = entry as SkillEntry}
							<Table.Cell class="whitespace-nowrap">
								{#if sk.attribute}
									<Badge variant="secondary">{sk.attribute}</Badge>
								{:else}
									<span class="text-muted-foreground">—</span>
								{/if}
							</Table.Cell>
							<Table.Cell class="text-xs whitespace-nowrap">
								{sk.trained_only ? 'Trained Only' : 'Untrained'}
							</Table.Cell>
							<Table.Cell
								class="hidden text-xs whitespace-nowrap text-muted-foreground sm:table-cell"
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
								class="hidden text-xs break-words whitespace-normal text-muted-foreground sm:table-cell"
							>
								<span class="line-clamp-2">{t.description || '—'}</span>
							</Table.Cell>
						{:else}
							{@const nd = entry as NamedDescription}
							<Table.Cell class="text-xs break-words whitespace-normal text-muted-foreground">
								<span class="line-clamp-2">{nd.description || '—'}</span>
							</Table.Cell>
						{/if}
						{#if rowAction}
							<Table.Cell
								class="text-end whitespace-nowrap"
								onclick={(e) => e.stopPropagation()}
								onkeydown={(e) => e.stopPropagation()}
							>
								{@render rowAction(entry)}
							</Table.Cell>
						{/if}
					</Table.Row>
				{/each}
				{#if !loading && entries.length === 0 && offline}
					<Table.Row class="hover:bg-transparent">
						<Table.Cell colspan={6} class="py-12 text-center whitespace-normal">
							<div class="mx-auto flex max-w-md flex-col items-center gap-3">
								<div
									class="flex size-10 items-center justify-center rounded-xl bg-amber-500/15 text-amber-700 dark:text-amber-300"
								>
									<HugeiconsIcon icon={CloudOffIcon} strokeWidth={2} class="size-5" />
								</div>
								<div class="flex flex-col gap-1">
									<p class="font-serif text-base font-bold text-foreground">
										Compendium Server Offline
									</p>
									<p class="text-xs leading-relaxed text-muted-foreground">
										Rulebook table rows load from the Last Arc API server. You can retry when the
										server is back online, or open your locally stored characters in the meantime.
									</p>
								</div>
								<div class="flex flex-wrap items-center justify-center gap-2 pt-1">
									{#if onRetry}
										<Button variant="outline" size="xs" onclick={onRetry}>
											<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
											<span>Retry</span>
										</Button>
									{/if}
									<Button variant="secondary" size="xs" href={resolve('/characters')}>
										<HugeiconsIcon icon={HardDriveIcon} strokeWidth={2} data-icon="inline-start" />
										<span>Local Characters</span>
									</Button>
								</div>
							</div>
						</Table.Cell>
					</Table.Row>
				{/if}
			</Table.Body>
		</table>
		{#if footer}
			{@render footer()}
		{/if}
	</div>

	{#if loading}
		<!-- Darkening backdrop over the table body + centered rounded box -->
		<div {@attach trackLoadingDots} class="loading-overlay">
			<div class="loading-overlay-card">
				<Spinner class="size-10 text-primary" />
				<p class="text-sm font-semibold text-foreground">
					Loading<span class="inline-block w-4 text-start">{loadingDots}</span>
				</p>
			</div>
		</div>
	{/if}
</Card.Root>
