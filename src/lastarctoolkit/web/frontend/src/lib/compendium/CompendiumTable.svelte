<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Table from '#lib/components/ui/table/index.js';
	import { cn } from '#lib/utils.js';
	import { ArrowDown01Icon, ArrowUp01Icon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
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
		onToggleSortColumn: (field: string) => void;
		onSelectEntry: (entry: CompendiumEntry) => void;
	}

	let {
		activeType,
		entries,
		selectedKey,
		sortBy,
		sortOrder,
		onToggleSortColumn,
		onSelectEntry
	}: Props = $props();
</script>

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

<Card.Root class="overflow-hidden py-0">
	<div class="overflow-x-auto">
		<Table.Root>
			<Table.Header>
				<Table.Row class="bg-muted/40">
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
						{@render sortHeader('category', 'Category')}
						{@render sortHeader('cost', 'Cost')}
						{@render sortHeader('availability', 'Availability', 'hidden sm:table-cell')}
						{@render sortHeader('bulk', 'Bulk', 'hidden md:table-cell')}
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
				</Table.Row>
			</Table.Header>

			<Table.Body>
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
							<span class="text-foreground">{entry.name}</span>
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
								{r.traits?.map((t) => t.name).join(', ') || '—'}
							</Table.Cell>
						{:else if activeType === 'equipage'}
							{@const eq = entry as EquipageEntry}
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
										{#each t.prerequisites as pre (pre)}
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
					</Table.Row>
				{/each}
			</Table.Body>
		</Table.Root>
	</div>
</Card.Root>
