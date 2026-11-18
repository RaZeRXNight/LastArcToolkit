<script lang="ts">
	import type { ElementType, EquipageEntry } from '../types.js';
	import { entityLink, formatKeyLabel, statPill } from './DetailPrimitives.svelte';

	interface Props {
		item: EquipageEntry;
		onNavigate?: (targetType: ElementType, name: string) => void;
	}

	let { item, onNavigate }: Props = $props();

	const EQUIPAGE_RESERVED_KEYS = new Set([
		'name',
		'category',
		'cost',
		'availability',
		'description',
		'crafting',
		'cursed_item',
		'bulk',
		'magicks'
	]);

	let extraProps = $derived.by(() => {
		const pairs: [string, string][] = [];
		for (const [key, val] of Object.entries(item)) {
			if (EQUIPAGE_RESERVED_KEYS.has(key) || val == null || val === '') continue;
			pairs.push([
				formatKeyLabel(key),
				typeof val === 'object' ? JSON.stringify(val) : String(val)
			]);
		}
		return pairs;
	});
</script>

<section class="grid grid-cols-1 gap-2 sm:grid-cols-3">
	{@render statPill('Category', item.category)}
	{@render statPill('Cost', item.cost ? `${item.cost} gil` : '—')}
	{@render statPill('Availability', item.availability)}
	{@render statPill('Bulk', item.bulk)}
	{#each extraProps as [label, val] (label)}
		{@render statPill(label, val)}
	{/each}
</section>

{#if item.description}
	<section class="flex flex-col gap-2">
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
			Description
		</h3>
		<p class="text-sm leading-relaxed whitespace-pre-line text-foreground/90">
			{item.description}
		</p>
	</section>
{/if}

{#if item.crafting}
	{@render statPill('Crafting Requirements', item.crafting)}
{/if}

{#if item.cursed_item}
	<div class="rounded-lg border border-destructive/40 bg-destructive/10 p-3">
		<span class="text-xs font-bold tracking-wider text-destructive uppercase">Cursed Item</span>
		<p class="mt-1 text-sm text-foreground">{item.cursed_item}</p>
	</div>
{/if}

{#if item.magicks && item.magicks.length > 0}
	<section class="flex flex-col gap-2">
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
			Associated Magick
		</h3>
		<div class="flex flex-wrap gap-1.5">
			{#each item.magicks as spellName (spellName)}
				{@render entityLink('magick', spellName, onNavigate)}
			{/each}
		</div>
	</section>
{/if}
