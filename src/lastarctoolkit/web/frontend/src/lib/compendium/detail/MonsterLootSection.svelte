<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { cn } from '#lib/utils.js';
	import { ArrowUpRight01Icon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import CompendiumItemLink from '../CompendiumItemLink.svelte';
	import type { MonsterItems, MonsterLootItem } from '../types.js';

	interface Props {
		items?: MonsterItems | null;
		variant?: 'compact' | 'dossier';
	}

	let { items = null, variant = 'compact' }: Props = $props();

	const BUCKETS = [
		{ key: 'equipped', label: 'Equipped' },
		{ key: 'loot', label: 'Loot' },
		{ key: 'steal', label: 'Steal' }
	] as const;

	const CURRENCY_PATTERN = /^\d{1,3}(?:[,.]\d{3})*\s*(?:gp|gil)$|^\d+\s*(?:gp|gil)$/i;

	function isCurrencyEntry(name: string): boolean {
		return CURRENCY_PATTERN.test(name.trim());
	}

	function isNothingEntry(name: string): boolean {
		const low = name.trim().toLowerCase();
		return low === 'nothing' || low === 'none';
	}

	function isRareDropRate(rate?: string): boolean {
		if (!rate) return false;
		const match = /(\d+)/.exec(rate);
		if (!match) return false;
		return Number.parseInt(match[1], 10) <= 20;
	}

	let populatedBuckets = $derived.by(() => {
		if (!items) return [];
		return BUCKETS.map((bucket) => ({
			...bucket,
			entries: items[bucket.key] ?? []
		})).filter((bucket) => bucket.entries.length > 0);
	});
</script>

{#snippet lootChip(entry: MonsterLootItem)}
	{@const isLinked = entry.equipage_id != null}
	{@const isCurrency = !isLinked && isCurrencyEntry(entry.name)}
	{@const isNothing = !isLinked && isNothingEntry(entry.name)}

	{#if isLinked}
		<CompendiumItemLink
			type="equipage"
			target={{
				id: entry.equipage_id,
				name: entry.equipage_name ?? entry.name,
				slug: entry.equipage_slug
			}}
			sourceId={entry.equipage_source_id}
			title={entry.equipage_category
				? `View ${entry.equipage_category}: ${entry.equipage_name ?? entry.name}`
				: `View Equipage: ${entry.equipage_name ?? entry.name}`}
			class="group inline-flex max-w-full items-center gap-1.5 rounded-md border border-border bg-muted/40 px-2.5 py-1.5 text-xs font-medium text-foreground transition-colors hover:border-primary hover:bg-primary/5 hover:text-primary"
		>
			{#if entry.quantity}
				<span class="font-mono text-[11px] font-semibold text-muted-foreground tabular-nums">
					{entry.quantity}×
				</span>
			{/if}
			<span class="truncate">{entry.name}</span>
			{#if entry.drop_rate}
				<Badge
					variant={isRareDropRate(entry.drop_rate) ? 'default' : 'secondary'}
					class="h-4 px-1.5 py-0 font-mono text-[10px] tabular-nums"
				>
					{entry.drop_rate}
				</Badge>
			{/if}
			{#if entry.notes}
				<span class="text-[11px] text-muted-foreground italic">({entry.notes})</span>
			{/if}
			<HugeiconsIcon
				icon={ArrowUpRight01Icon}
				strokeWidth={2}
				class="size-3 shrink-0 text-muted-foreground transition-colors group-hover:text-primary"
			/>
		</CompendiumItemLink>
	{:else}
		<span
			class={cn(
				'inline-flex max-w-full items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-xs',
				isCurrency
					? 'border-secondary/35 bg-secondary/10 font-mono font-semibold text-secondary dark:text-accent'
					: isNothing
						? 'border-border/60 bg-muted/20 text-muted-foreground italic'
						: 'border-border bg-muted/30 text-foreground/90'
			)}
		>
			{#if entry.quantity}
				<span class="font-mono text-[11px] font-semibold text-muted-foreground tabular-nums">
					{entry.quantity}×
				</span>
			{/if}
			<span class="break-words">{entry.name}</span>
			{#if entry.drop_rate}
				<Badge
					variant={isRareDropRate(entry.drop_rate) ? 'secondary' : 'outline'}
					class="h-4 px-1.5 py-0 font-mono text-[10px] tabular-nums"
				>
					{entry.drop_rate}
				</Badge>
			{/if}
			{#if entry.notes}
				<span class="text-[11px] text-muted-foreground italic">({entry.notes})</span>
			{/if}
		</span>
	{/if}
{/snippet}

{#if populatedBuckets.length > 0}
	<div
		class={cn(
			'grid grid-cols-1 gap-3.5',
			variant === 'dossier' && populatedBuckets.length >= 2 && 'md:grid-cols-2',
			variant === 'dossier' && populatedBuckets.length === 3 && 'xl:grid-cols-3'
		)}
	>
		{#each populatedBuckets as bucket (bucket.key)}
			<div
				class={cn(
					'flex min-w-0 flex-col gap-2',
					variant === 'dossier' && 'rounded-md border border-border bg-muted/20 p-3'
				)}
			>
				<div class="flex items-center justify-between gap-2">
					<span class="text-[11px] font-semibold tracking-wider text-muted-foreground uppercase">
						{bucket.label}
					</span>
					<span class="font-mono text-[10px] text-muted-foreground tabular-nums">
						{bucket.entries.length}
					</span>
				</div>
				<div class="flex flex-wrap gap-1.5">
					{#each bucket.entries as entry, idx (`${bucket.key}-${entry.name}-${entry.drop_rate ?? ''}-${idx}`)}
						{@render lootChip(entry)}
					{/each}
				</div>
			</div>
		{/each}
	</div>
{/if}
