<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as ScrollArea from '#lib/components/ui/scroll-area/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import { DOT_FRAMES, LOADING_DOTS_INTERVAL_MS } from '#lib/constants.js';
	import { cn } from '#lib/utils.js';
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
		loading?: boolean;
		layout?: 'bounded' | 'fill';
		preserveScroll?: boolean;
		scrollResetKey?: string | number;
		viewportRef?: HTMLElement | null;
		class?: string;
		cardAction?: Snippet<[CompendiumEntry]>;
		footer?: Snippet;
		onSelectEntry: (entry: CompendiumEntry) => void;
	}

	let {
		activeType,
		entries,
		selectedKey,
		loading = false,
		layout = 'bounded',
		preserveScroll = false,
		scrollResetKey,
		viewportRef = $bindable<HTMLElement | null>(null),
		class: className,
		cardAction,
		footer,
		onSelectEntry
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

{#snippet entrySummary(entry: CompendiumEntry)}
	{#if activeType === 'monsters'}
		{@const m = entry as MonsterEntry}
		{m.header?.description ||
			`${m.header?.size ?? ''} ${m.header?.type ?? ''} (${m.header?.alignment ?? 'unaligned'})`.trim()}
	{:else if activeType === 'aeons'}
		{@const a = entry as AeonEntry}
		{a.description || a.title || (a.category === 'special_summon' ? 'Special Summon' : 'Primal')}
	{:else if activeType === 'classes'}
		{@const c = entry as ClassEntry}
		{c.description || `HP: ${c.hit_points ?? '—'} · MP: ${c.mana_points ?? '—'}`}
	{:else if activeType === 'talents'}
		{@const tr = entry as SupplementalTalentTreeEntry}
		{tr.description ||
			tr.talents?.map((t) => t.name).join(', ') ||
			`Supplemental talents for ${tr.target_class}`}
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

<div
	class={cn(
		'endless-scroll-shell rounded-2xl',
		layout === 'fill' ? 'endless-scroll-shell--fill' : 'endless-scroll-shell--bounded',
		className
	)}
>
	<ScrollArea.Root bind:viewportRef orientation="vertical" class="min-h-0 flex-1 lg:pe-3">
		<div class="grid min-w-0 grid-cols-1 gap-3 p-0.5 sm:grid-cols-2 sm:gap-4" aria-busy={loading}>
			{#each entries as entry (getEntryKey(activeType, entry))}
				{@const entryKey = getEntryKey(activeType, entry)}
				{@const isSelected = selectedKey === entryKey}
				<Card.Root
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
						'cursor-pointer py-4 transition-all hover:border-primary/50',
						isSelected && 'border-primary ring-2 ring-primary/30'
					)}
				>
					<Card.Header class="flex min-w-0 flex-col gap-2 px-4 py-0">
						<div class="flex flex-wrap items-start justify-between gap-2">
							<Card.Title class="min-w-0 text-base font-bold break-words">{entry.name}</Card.Title>
							{#if activeType === 'monsters'}
								{@const m = entry as MonsterEntry}
								{#if m.header?.cr}
									<Badge variant="secondary">CR {m.header.cr}</Badge>
								{/if}
							{:else if activeType === 'aeons'}
								{@const a = entry as AeonEntry}
								<Badge variant={a.category === 'special_summon' ? 'secondary' : 'default'}>
									{a.category === 'special_summon' ? 'Special' : 'Primal'}
								</Badge>
							{:else if activeType === 'classes'}
								{@const c = entry as ClassEntry}
								<Badge variant={c.class_tier === 'advanced' ? 'default' : 'outline'}>
									{c.class_tier === 'advanced' ? 'Advanced' : 'Base'}
								</Badge>
							{:else if activeType === 'talents'}
								{@const tr = entry as SupplementalTalentTreeEntry}
								<Badge variant="secondary">{tr.target_class}</Badge>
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
							{:else if activeType === 'performances'}
								{@const p = entry as PerformanceEntry}
								{#if p.dc_effects?.length}
									<Badge variant="secondary">{p.dc_effects.length} DC tiers</Badge>
								{/if}
							{/if}
						</div>

						<!-- Category Metadata Badges -->
						{#if activeType === 'monsters'}
							{@const m = entry as MonsterEntry}
							{@const sizeAndType = [m.header?.size, m.header?.type].filter(Boolean).join(' ')}
							<div class="flex flex-wrap items-center gap-1.5">
								{#if m.header?.level}
									<Badge variant="outline" class="font-mono text-[11px]">Lv. {m.header.level}</Badge
									>
								{/if}
								{#if sizeAndType}
									<Badge variant="outline" class="text-[11px] capitalize">{sizeAndType}</Badge>
								{/if}
								{#if m.header?.hp}
									<Badge variant="outline" class="font-mono text-[11px]">
										{m.header.hp} HP{m.header.mp ? ` / ${m.header.mp} MP` : ''}
									</Badge>
								{/if}
							</div>
						{:else if activeType === 'aeons'}
							{@const a = entry as AeonEntry}
							<div class="flex flex-wrap items-center gap-1.5">
								{#if a.affinity}
									<Badge variant="secondary" class="text-[11px]">{a.affinity}</Badge>
								{/if}
								{#if a.idol_availability}
									<Badge variant="outline" class="text-[11px]">{a.idol_availability}</Badge>
								{/if}
								{#if a.title}
									<span class="truncate text-xs text-muted-foreground italic">{a.title}</span>
								{/if}
							</div>
						{:else if activeType === 'classes'}
							{@const c = entry as ClassEntry}
							<div class="flex flex-wrap items-center gap-1.5">
								{#if c.requirements?.min_level != null}
									<Badge variant="secondary" class="font-mono text-[11px]">
										Lv. {c.requirements.min_level}+
									</Badge>
								{/if}
								{#if c.hit_points}
									<Badge variant="secondary" class="text-[11px]">HP: {c.hit_points}</Badge>
								{/if}
								{#if c.mana_points}
									<Badge variant="outline" class="text-[11px]">MP: {c.mana_points}</Badge>
								{/if}
								{#if c.initiative}
									<Badge variant="outline" class="text-[11px]">Init: {c.initiative}</Badge>
								{/if}
								{#if c.talent_trees?.length}
									<Badge variant="outline" class="text-[11px]">
										{c.talent_trees.length}
										{c.talent_trees.length === 1 ? 'tree' : 'trees'}
									</Badge>
								{/if}
							</div>
						{:else if activeType === 'talents'}
							{@const tr = entry as SupplementalTalentTreeEntry}
							<div class="flex flex-wrap items-center gap-1.5">
								<Badge
									variant={tr.target_class_tier === 'advanced' ? 'default' : 'outline'}
									class="text-[11px]"
								>
									{tr.target_class_tier === 'advanced'
										? 'Advanced Class'
										: tr.target_class_tier === 'general'
											? 'General'
											: 'Base Class'}
								</Badge>
								{#if tr.talents?.length}
									<Badge variant="outline" class="font-mono text-[11px]">
										{tr.talents.length}
										{tr.talents.length === 1 ? 'talent' : 'talents'}
									</Badge>
								{/if}
							</div>
						{:else if activeType === 'races'}
							{@const r = entry as RaceEntry}
							{@const adj = r.metadata?.attribute_adjustments || Object.values(r.metadata ?? {})[0]}
							{#if adj}
								<div class="flex flex-wrap items-center gap-1.5">
									<Badge variant="secondary" class="text-[11px]">{adj}</Badge>
								</div>
							{/if}
						{:else if activeType === 'equipage'}
							{@const eq = entry as EquipageEntry}
							{#if eq.cost || eq.availability || eq.bulk}
								<div class="flex flex-wrap items-center gap-1.5">
									{#if eq.cost}
										<Badge variant="secondary" class="font-mono text-[11px]">{eq.cost} gil</Badge>
									{/if}
									{#if eq.availability}
										<Badge variant="outline" class="text-[11px]">{eq.availability}</Badge>
									{/if}
									{#if eq.bulk}
										<Badge variant="outline" class="text-[11px]">{eq.bulk}</Badge>
									{/if}
								</div>
							{/if}
						{:else if activeType === 'magick'}
							{@const sp = entry as MagickEntry}
							{#if sp.school || sp.time || sp.target}
								<div class="flex flex-wrap items-center gap-1.5">
									{#if sp.school}
										<Badge variant="outline" class="text-[11px]">{sp.school}</Badge>
									{/if}
									{#if sp.time}
										<Badge variant="outline" class="text-[11px]">{sp.time}</Badge>
									{/if}
									{#if sp.target}
										<Badge variant="outline" class="text-[11px]">{sp.target}</Badge>
									{/if}
								</div>
							{/if}
						{:else if activeType === 'performances'}
							{@const p = entry as PerformanceEntry}
							{#if p.check}
								<div class="flex flex-wrap items-center gap-1.5">
									<Badge variant="outline" class="text-[11px]">{p.check}</Badge>
								</div>
							{/if}
						{:else if activeType === 'skills'}
							{@const sk = entry as SkillEntry}
							<div class="flex flex-wrap items-center gap-1.5">
								<Badge variant="outline" class="text-[11px]">
									{sk.trained_only ? 'Trained Only' : 'Untrained'}
								</Badge>
								{#if sk.actions?.length}
									<Badge variant="outline" class="text-[11px]">{sk.actions.length} actions</Badge>
								{/if}
								{#if sk.armour_check_penalty}
									<Badge variant="destructive" class="text-[11px]">ACP</Badge>
								{/if}
							</div>
						{:else if activeType === 'technicks'}
							{@const t = entry as TechnickEntry}
							<div class="flex flex-wrap items-center gap-1">
								{#if t.prerequisites && t.prerequisites.length > 0}
									{#each t.prerequisites as pre, idx (`${pre}-${idx}`)}
										<Badge variant="outline" class="text-[11px]">{pre}</Badge>
									{/each}
								{:else}
									<Badge variant="outline" class="text-[11px] text-muted-foreground">
										No Prerequisites
									</Badge>
								{/if}
							</div>
						{/if}
					</Card.Header>
					<Card.Content class="px-4 pt-2 pb-0">
						<p class="line-clamp-2 text-sm text-muted-foreground">
							{@render entrySummary(entry)}
						</p>
					</Card.Content>
					{#if cardAction}
						<Card.Footer
							class="flex items-center justify-end px-4 pt-2 pb-0"
							onclick={(e) => e.stopPropagation()}
							onkeydown={(e) => e.stopPropagation()}
						>
							{@render cardAction(entry)}
						</Card.Footer>
					{/if}
				</Card.Root>
			{/each}
		</div>
		{#if footer}
			{@render footer()}
		{/if}
	</ScrollArea.Root>

	{#if loading}
		<!-- Darkening backdrop over the card grid + centered rounded box -->
		<div {@attach trackLoadingDots} class="loading-overlay rounded-2xl">
			<div class="loading-overlay-card">
				<Spinner class="size-10 text-primary" />
				<p class="text-sm font-semibold text-foreground">
					Loading<span class="inline-block w-4 text-start">{loadingDots}</span>
				</p>
			</div>
		</div>
	{/if}
</div>
