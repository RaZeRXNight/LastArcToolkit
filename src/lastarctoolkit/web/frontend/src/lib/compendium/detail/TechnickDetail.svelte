<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import type { TechnickEntry } from '../types.js';
	import { statPill } from './DetailPrimitives.svelte';

	interface Props {
		tech: TechnickEntry;
	}

	let { tech }: Props = $props();
</script>

{#if tech.prerequisites && tech.prerequisites.length > 0}
	<section class="flex flex-col gap-2">
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
			Prerequisites
		</h3>
		<div class="flex flex-wrap gap-1.5">
			{#each tech.prerequisites as prereq, idx (`${prereq}-${idx}`)}
				<Badge variant="outline">{prereq}</Badge>
			{/each}
		</div>
	</section>
{/if}

{#if tech.description}
	<section class="flex min-w-0 flex-col gap-2">
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">Benefit</h3>
		<p
			class="text-sm leading-relaxed text-wrap wrap-break-word whitespace-pre-line text-foreground/90"
		>
			{tech.description}
		</p>
	</section>
{/if}

{#if tech.special}
	{@render statPill('Special', tech.special)}
{/if}
