<script lang="ts">
	import type { MagickEntry } from '../types.js';
	import { dcEffectsTable, statPill } from './DetailPrimitives.svelte';

	interface Props {
		spell: MagickEntry;
	}

	let { spell }: Props = $props();
</script>

<section class="grid grid-cols-2 gap-2 sm:grid-cols-4">
	{@render statPill('School', spell.school)}
	{@render statPill('MP Cost', spell.mp_cost)}
	{@render statPill('Casting Time', spell.time)}
	{@render statPill('Target', spell.target)}
</section>

{#if spell.check}
	{@render statPill('Spell Check', spell.check)}
{/if}

{#if spell.description}
	<section class="flex flex-col gap-2">
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
			Effect Overview
		</h3>
		<p class="text-sm leading-relaxed whitespace-pre-line text-foreground/90">
			{spell.description}
		</p>
	</section>
{/if}

{@render dcEffectsTable(spell.dc_effects)}

{#if spell.special}
	{@render statPill('Special', spell.special)}
{/if}
