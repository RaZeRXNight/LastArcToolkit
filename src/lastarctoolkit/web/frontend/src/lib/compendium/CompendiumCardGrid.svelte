<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import { cn } from '#lib/utils.js';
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
		onSelectEntry: (entry: CompendiumEntry) => void;
	}

	let { activeType, entries, selectedKey, onSelectEntry }: Props = $props();
</script>

{#snippet entrySummary(entry: CompendiumEntry)}
	{#if activeType === 'monsters'}
		{@const m = entry as MonsterEntry}
		{m.header?.description ||
			`${m.header?.size ?? ''} ${m.header?.type ?? ''} (${m.header?.alignment ?? 'unaligned'})`.trim()}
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

<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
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
				<p class="line-clamp-2 text-sm text-muted-foreground">
					{@render entrySummary(entry)}
				</p>
			</Card.Content>
		</Card.Root>
	{/each}
</div>
