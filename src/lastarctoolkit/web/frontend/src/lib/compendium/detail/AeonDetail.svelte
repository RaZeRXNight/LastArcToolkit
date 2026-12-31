<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Table from '#lib/components/ui/table/index.js';
	import { SparklesIcon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import type { AeonEntry } from '../types.js';
	import { entityLink, statPill } from './DetailPrimitives.svelte';

	interface Props {
		aeon: AeonEntry;
	}

	let { aeon }: Props = $props();

	let categoryLabel = $derived(aeon.category === 'special_summon' ? 'Special Summon' : 'Primal');
	let hasIdol = $derived(
		Boolean(aeon.idol_name || aeon.idol_availability || aeon.idol_description)
	);
</script>

{#if aeon.title}
	<p class="font-serif text-sm font-medium text-muted-foreground italic">{aeon.title}</p>
{/if}

{#if aeon.description}
	<p
		class="text-sm leading-relaxed text-wrap wrap-break-word whitespace-pre-line text-foreground/90"
	>
		{aeon.description}
	</p>
{/if}

<section class="flex min-w-0 flex-col gap-3">
	<h3 class="section-eyebrow section-eyebrow--muted">Summon Profile</h3>
	<div class="flex flex-wrap items-stretch justify-evenly gap-2">
		{@render statPill('Summon Type', categoryLabel, 'min-w-28 flex-1')}
		{@render statPill('Affinity', aeon.affinity, 'min-w-28 flex-1')}
		{@render statPill('Summon Cost', aeon.summon_cost, 'min-w-28 flex-1')}
		{@render statPill('Speed', aeon.speed, 'min-w-36 flex-1')}
		{@render statPill('Size & Reach', aeon.size, 'min-w-36 flex-1')}
	</div>
</section>

{#if hasIdol}
	<section class="flex min-w-0 flex-col gap-2 rounded-lg border border-border bg-muted/35 p-3.5">
		<div class="flex flex-wrap items-center justify-between gap-2">
			<span class="section-eyebrow section-eyebrow--muted">
				{aeon.idol_name || 'Summoning Idol'}
			</span>
			{#if aeon.idol_availability}
				<Badge variant="secondary" class="text-[11px]">{aeon.idol_availability}</Badge>
			{/if}
		</div>
		{#if aeon.idol_description}
			<p class="text-sm leading-relaxed text-wrap wrap-break-word text-foreground/90">
				{aeon.idol_description}
			</p>
		{/if}
	</section>
{/if}

{#if aeon.spells && aeon.spells.length > 0}
	<section class="flex min-w-0 flex-col gap-2.5">
		<h3 class="section-eyebrow section-eyebrow--muted">Spells</h3>
		<div class="flex flex-col gap-2">
			{#each aeon.spells as tier, idx (`sp-tier-${tier.level}-${idx}`)}
				<div class="flex flex-col gap-1 rounded-lg border border-border bg-muted/30 px-3 py-2">
					<div class="flex flex-wrap items-center gap-2">
						<Badge variant="outline" class="font-mono text-[11px]">Lv. {tier.level}</Badge>
						{#if tier.spells && tier.spells.length > 0}
							<div class="flex flex-wrap gap-x-3 gap-y-0.5">
								{#each tier.spells as spellName, sIdx (`sp-${tier.level}-${spellName}-${sIdx}`)}
									{@render entityLink('magick', spellName, undefined, aeon.source_id)}
								{/each}
							</div>
						{/if}
					</div>
					{#if tier.text}
						<p class="text-xs leading-relaxed text-muted-foreground">{tier.text}</p>
					{/if}
				</div>
			{/each}
		</div>
	</section>
{/if}

{#if aeon.technicks && aeon.technicks.length > 0}
	<section class="flex min-w-0 flex-col gap-2.5">
		<h3 class="section-eyebrow section-eyebrow--muted">Technicks</h3>
		<div class="flex flex-col gap-2">
			{#each aeon.technicks as tier, idx (`tk-tier-${tier.level}-${idx}`)}
				<div class="flex flex-col gap-1 rounded-lg border border-border bg-muted/30 px-3 py-2">
					<div class="flex flex-wrap items-center gap-2">
						<Badge variant="outline" class="font-mono text-[11px]">Lv. {tier.level}</Badge>
						{#if tier.technicks && tier.technicks.length > 0}
							<div class="flex flex-wrap gap-x-3 gap-y-0.5">
								{#each tier.technicks as techName, tIdx (`tk-${tier.level}-${techName}-${tIdx}`)}
									{@render entityLink('technicks', techName, undefined, aeon.source_id)}
								{/each}
							</div>
						{/if}
					</div>
					{#if tier.text}
						<p class="text-xs leading-relaxed text-muted-foreground">{tier.text}</p>
					{/if}
				</div>
			{/each}
		</div>
	</section>
{/if}

{#if aeon.abilities && aeon.abilities.length > 0}
	<section class="flex min-w-0 flex-col gap-3">
		<h3 class="section-eyebrow section-eyebrow--muted">Abilities</h3>
		<div class="flex min-w-0 flex-col gap-2.5">
			{#each aeon.abilities as ability, idx (`ab-${ability.name}-${idx}`)}
				<Card.Root
					class={ability.is_ultimate
						? 'min-w-0 border-primary/50 bg-primary/5 py-3'
						: 'min-w-0 py-3'}
				>
					<Card.Header class="px-4 py-0">
						<div class="flex flex-wrap items-center justify-between gap-2">
							<Card.Title class="text-sm font-semibold text-wrap wrap-break-word">
								{ability.name}
							</Card.Title>
							{#if ability.is_ultimate}
								<Badge variant="default" class="gap-1 text-[10px]">
									<HugeiconsIcon icon={SparklesIcon} strokeWidth={2} class="size-3" />
									<span>Ultimate</span>
								</Badge>
							{/if}
						</div>
					</Card.Header>
					{#if ability.description}
						<Card.Content class="px-4 pt-1.5 pb-0">
							<p
								class="text-sm leading-relaxed text-wrap wrap-break-word whitespace-pre-line text-muted-foreground"
							>
								{ability.description}
							</p>
						</Card.Content>
					{/if}
				</Card.Root>
			{/each}
		</div>
	</section>
{/if}

{#if aeon.stat_progression && aeon.stat_progression.length > 0}
	<section class="flex min-w-0 flex-col gap-2.5">
		<h3 class="section-eyebrow section-eyebrow--muted">Stat Progression</h3>
		<div class="overflow-x-auto rounded-lg border border-border">
			<Table.Root>
				<Table.Header>
					<Table.Row class="bg-muted/40">
						<Table.Head class="text-start font-semibold">Lv</Table.Head>
						<Table.Head class="text-start font-semibold">HP</Table.Head>
						<Table.Head class="text-start font-semibold">MP</Table.Head>
						<Table.Head class="text-start font-semibold">Atk</Table.Head>
						<Table.Head class="text-start font-semibold">Damage</Table.Head>
						<Table.Head class="text-start font-semibold">Ref</Table.Head>
						<Table.Head class="text-start font-semibold">Fort</Table.Head>
						<Table.Head class="text-start font-semibold">Will</Table.Head>
						<Table.Head class="text-start font-semibold">DR</Table.Head>
						<Table.Head class="min-w-44 text-start font-semibold">Skills</Table.Head>
					</Table.Row>
				</Table.Header>
				<Table.Body>
					{#each aeon.stat_progression as row (row.level)}
						<Table.Row>
							<Table.Cell class="font-mono font-semibold tabular-nums">{row.level}</Table.Cell>
							<Table.Cell class="font-mono text-xs tabular-nums">{row.hp || '—'}</Table.Cell>
							<Table.Cell class="font-mono text-xs tabular-nums">{row.mp || '—'}</Table.Cell>
							<Table.Cell class="font-mono text-xs tabular-nums">{row.attack || '—'}</Table.Cell>
							<Table.Cell class="font-mono text-xs whitespace-nowrap">
								{row.damage || '—'}
							</Table.Cell>
							<Table.Cell class="font-mono text-xs tabular-nums">{row.ref || '—'}</Table.Cell>
							<Table.Cell class="font-mono text-xs tabular-nums">{row.fort || '—'}</Table.Cell>
							<Table.Cell class="font-mono text-xs tabular-nums">{row.will || '—'}</Table.Cell>
							<Table.Cell class="font-mono text-xs tabular-nums">{row.dr || '—'}</Table.Cell>
							<Table.Cell class="text-xs whitespace-normal text-muted-foreground">
								{row.skills || '—'}
							</Table.Cell>
						</Table.Row>
					{/each}
				</Table.Body>
			</Table.Root>
		</div>
		{#if aeon.table_notes && aeon.table_notes.length > 0}
			<div class="flex flex-col gap-0.5 text-xs text-muted-foreground">
				{#each aeon.table_notes as note, idx (`note-${idx}`)}
					<p>{note}</p>
				{/each}
			</div>
		{/if}
	</section>
{/if}
