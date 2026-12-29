<script lang="ts">
	import { classifyShieldForWielder } from '#lib/characters/calculator.js';
	import { isShieldCategory } from '#lib/characters/equipSlots.js';
	import { EQUIPAGE_RESERVED_KEYS } from '#lib/constants.js';
	import ShieldRulesDisplay from '#lib/shared/ShieldRulesDisplay.svelte';
	import WeaponRangeDisplay from '#lib/shared/WeaponRangeDisplay.svelte';
	import { resolveEquipageWeaponRange } from '#lib/shared/weaponRanges.js';
	import type { EquipageEntry } from '../types.js';
	import { entityLink, formatKeyLabel, statPill } from './DetailPrimitives.svelte';

	interface Props {
		item: EquipageEntry;
	}

	let { item }: Props = $props();

	let isShield = $derived(isShieldCategory(item.category));
	let shieldSize = $derived(typeof item.size === 'string' ? item.size : undefined);
	let effectiveBulk = $derived(
		item.bulk || (isShield ? classifyShieldForWielder({ size: shieldSize }).bulk_label : undefined)
	);

	let weaponRange = $derived(
		resolveEquipageWeaponRange({
			name: item.name,
			category: item.category,
			size: shieldSize,
			description: item.description
		})
	);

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

<section class="flex min-w-0 flex-wrap items-stretch justify-evenly gap-2">
	{@render statPill('Category', item.category, 'min-w-28 flex-1')}
	{@render statPill('Cost', item.cost ? `${item.cost} gil` : '—', 'min-w-28 flex-1')}
	{@render statPill('Availability', item.availability, 'min-w-28 flex-1')}
	{@render statPill('Bulk', effectiveBulk, 'min-w-28 flex-1')}
	{#each extraProps as [label, val] (label)}
		{@render statPill(label, val, 'min-w-28 flex-1')}
	{/each}
</section>

{#if weaponRange}
	<WeaponRangeDisplay profile={weaponRange} variant="table" />
{/if}

{#if isShield}
	<ShieldRulesDisplay size={shieldSize} variant="card" />
{/if}

{#if item.description}
	<section class="flex min-w-0 flex-col gap-2">
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
			Description
		</h3>
		<p
			class="text-sm leading-relaxed text-wrap wrap-break-word whitespace-pre-line text-foreground/90"
		>
			{item.description}
		</p>
	</section>
{/if}

{#if item.crafting}
	{@render statPill('Crafting Requirements', item.crafting)}
{/if}

{#if item.cursed_item}
	<div class="overflow-hidden rounded-lg border border-destructive/40 bg-destructive/10 p-3">
		<span class="text-xs font-bold tracking-wider text-destructive uppercase">Cursed Item</span>
		<p class="mt-1 text-sm text-wrap wrap-break-word text-foreground">{item.cursed_item}</p>
	</div>
{/if}

{#if item.magicks && item.magicks.length > 0}
	<section class="flex flex-col gap-1.5">
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
			Associated Magick
		</h3>
		<div class="flex flex-wrap gap-x-3 gap-y-1">
			{#each item.magicks as spellName (spellName)}
				{@render entityLink('magick', spellName)}
			{/each}
		</div>
	</section>
{/if}
