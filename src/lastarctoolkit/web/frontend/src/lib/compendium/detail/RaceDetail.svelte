<script lang="ts">
	import * as Card from '#lib/components/ui/card/index.js';
	import type { RaceEntry } from '../types.js';
	import { entityLink, formatKeyLabel, statPill } from './DetailPrimitives.svelte';

	interface Props {
		race: RaceEntry;
	}

	let { race }: Props = $props();
</script>

{#if race.metadata && Object.keys(race.metadata).length > 0}
	<section class="flex min-w-0 flex-col gap-3">
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
			Racial Characteristics
		</h3>
		<div class="flex flex-wrap items-stretch justify-evenly gap-2">
			{#each Object.entries(race.metadata) as [metaKey, metaVal] (metaKey)}
				{@render statPill(formatKeyLabel(metaKey), metaVal, 'min-w-36 flex-1')}
			{/each}
		</div>
	</section>
{/if}

{#if race.traits && race.traits.length > 0}
	<section class="flex min-w-0 flex-col gap-3">
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
			Racial Traits
		</h3>
		<div class="flex min-w-0 flex-col gap-2.5">
			{#each race.traits as trait (trait.name)}
				<Card.Root class="min-w-0 py-3">
					<Card.Header class="px-4 py-0">
						<Card.Title class="text-sm font-semibold text-wrap wrap-break-word">
							{trait.name}
						</Card.Title>
					</Card.Header>
					{#if trait.description}
						<Card.Content class="px-4 pt-1 pb-0">
							<p class="text-sm leading-relaxed text-wrap wrap-break-word text-muted-foreground">
								{trait.description}
							</p>
						</Card.Content>
					{/if}
				</Card.Root>
			{/each}
		</div>
	</section>
{/if}

{#if race.technicks && race.technicks.length > 0}
	<section class="flex flex-col gap-1.5">
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
			Racial Technicks
		</h3>
		<div class="flex flex-wrap gap-x-3 gap-y-1">
			{#each race.technicks as techName (techName)}
				{@render entityLink('technicks', techName, undefined, race.source_id)}
			{/each}
		</div>
	</section>
{/if}
