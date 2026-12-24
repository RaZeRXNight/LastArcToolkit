<script lang="ts">
	import type { PerformanceEntry } from '../types.js';
	import { dcEffectsTable, statPill } from './DetailPrimitives.svelte';

	interface Props {
		perf: PerformanceEntry;
	}

	let { perf }: Props = $props();
</script>

{#if perf.check}
	{@render statPill('Perform Check', perf.check)}
{/if}

{#if perf.description}
	<section class="flex min-w-0 flex-col gap-2">
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
			Performance Effect
		</h3>
		<p
			class="text-sm leading-relaxed text-wrap wrap-break-word whitespace-pre-line text-foreground/90"
		>
			{perf.description}
		</p>
	</section>
{/if}

{@render dcEffectsTable(perf.dc_effects)}

{#if perf.special}
	{@render statPill('Special', perf.special)}
{/if}
