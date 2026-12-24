<script lang="ts">
	import type { MagickEntry } from '../types.js';
	import { dcEffectsTable, statPill } from './DetailPrimitives.svelte';

	interface Props {
		spell: MagickEntry;
	}

	let { spell }: Props = $props();
</script>

<section class="flex min-w-0 flex-wrap items-stretch justify-evenly gap-2">
	{@render statPill('School', spell.school, 'min-w-28 flex-1')}
	{@render statPill('MP Cost', spell.mp_cost, 'min-w-28 flex-1')}
	{@render statPill('Casting Time', spell.time, 'min-w-28 flex-1')}
	{@render statPill('Target', spell.target, 'min-w-36 flex-1')}
</section>

{#if spell.check}
	{@render statPill('Spell Check', spell.check)}
{/if}

{#if spell.description}
	<section class="flex min-w-0 flex-col gap-2">
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
			Effect Overview
		</h3>
		<p
			class="text-sm leading-relaxed text-wrap wrap-break-word whitespace-pre-line text-foreground/90"
		>
			{spell.description}
		</p>
	</section>
{/if}

{@render dcEffectsTable(spell.dc_effects)}

{#if spell.special}
	{@render statPill('Special', spell.special)}
{/if}
