<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import type { SkillEntry } from '../types.js';
	import { entityLink, statPill } from './DetailPrimitives.svelte';

	interface Props {
		skill: SkillEntry;
	}

	let { skill }: Props = $props();
</script>

<section class="flex min-w-0 flex-wrap items-stretch justify-evenly gap-2">
	{@render statPill('Key Attribute', skill.attribute, 'min-w-28 flex-1')}
	{@render statPill('Trained Only', skill.trained_only ? 'Yes' : 'No', 'min-w-28 flex-1')}
	{@render statPill(
		'Armour Check Penalty',
		skill.armour_check_penalty ? 'Applies' : 'None',
		'min-w-36 flex-1'
	)}
</section>

{@render statPill('Action Time', skill.time)}

{#if skill.retry}
	{@render statPill('Retry', skill.retry)}
{/if}

{#if skill.description}
	<section class="flex min-w-0 flex-col gap-2">
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">Overview</h3>
		<p
			class="text-sm leading-relaxed text-wrap wrap-break-word whitespace-pre-line text-foreground/90"
		>
			{skill.description}
		</p>
	</section>
{/if}

{#if skill.actions && skill.actions.length > 0}
	<section class="flex min-w-0 flex-col gap-3">
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
			Skill Actions
		</h3>
		<div class="flex min-w-0 flex-col gap-2.5">
			{#each skill.actions as action (action.name)}
				<Card.Root class="min-w-0 py-3">
					<Card.Header class="px-4 py-0">
						<div class="flex flex-wrap items-center justify-between gap-2">
							<Card.Title class="text-sm font-semibold text-wrap wrap-break-word">
								{action.name}
							</Card.Title>
							{#if action.trained_only}
								<Badge variant="secondary">Trained Only</Badge>
							{/if}
						</div>
					</Card.Header>
					{#if action.description}
						<Card.Content class="px-4 pt-1 pb-0">
							<p class="text-sm leading-relaxed text-wrap wrap-break-word text-muted-foreground">
								{action.description}
							</p>
						</Card.Content>
					{/if}
				</Card.Root>
			{/each}
		</div>
	</section>
{/if}

{#if skill.additional}
	{@render statPill('Additional Rules', skill.additional)}
{/if}

{#if skill.classes && skill.classes.length > 0}
	<section class="flex flex-col gap-1.5">
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
			Class Skill For
		</h3>
		<div class="flex flex-wrap gap-x-3 gap-y-1">
			{#each skill.classes as className (className)}
				{@render entityLink('classes', className, undefined, skill.source_id)}
			{/each}
		</div>
	</section>
{/if}
