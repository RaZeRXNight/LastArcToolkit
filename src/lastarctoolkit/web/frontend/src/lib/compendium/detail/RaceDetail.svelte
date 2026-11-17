<script lang="ts">
	import * as Card from '#lib/components/ui/card/index.js';
	import type { ElementType, RaceEntry } from '../types.js';
	import { entityLink, formatKeyLabel, statPill } from './DetailPrimitives.svelte';

	interface Props {
		race: RaceEntry;
		onNavigate?: (targetType: ElementType, name: string) => void;
	}

	let { race, onNavigate }: Props = $props();
</script>

{#if race.metadata && Object.keys(race.metadata).length > 0}
	<section class="flex flex-col gap-3">
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
			Racial Characteristics
		</h3>
		<div class="grid grid-cols-1 gap-2 sm:grid-cols-2">
			{#each Object.entries(race.metadata) as [metaKey, metaVal] (metaKey)}
				{@render statPill(formatKeyLabel(metaKey), metaVal)}
			{/each}
		</div>
	</section>
{/if}

{#if race.traits && race.traits.length > 0}
	<section class="flex flex-col gap-3">
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
			Racial Traits
		</h3>
		<div class="flex flex-col gap-2.5">
			{#each race.traits as trait (trait.name)}
				<Card.Root class="py-3">
					<Card.Header class="px-4 py-0">
						<Card.Title class="text-sm font-semibold">{trait.name}</Card.Title>
					</Card.Header>
					{#if trait.description}
						<Card.Content class="px-4 pt-1 pb-0">
							<p class="text-sm leading-relaxed text-muted-foreground">{trait.description}</p>
						</Card.Content>
					{/if}
				</Card.Root>
			{/each}
		</div>
	</section>
{/if}

{#if race.technicks && race.technicks.length > 0}
	<section class="flex flex-col gap-2">
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
			Racial Technicks
		</h3>
		<div class="flex flex-wrap gap-1.5">
			{#each race.technicks as techName (techName)}
				{@render entityLink('technicks', techName, onNavigate)}
			{/each}
		</div>
	</section>
{/if}
