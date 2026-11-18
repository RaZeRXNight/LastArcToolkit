<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import type { ElementType, SkillEntry } from '../types.js';
	import { entityLink, statPill } from './DetailPrimitives.svelte';

	interface Props {
		skill: SkillEntry;
		onNavigate?: (targetType: ElementType, name: string) => void;
	}

	let { skill, onNavigate }: Props = $props();
</script>

<section class="grid grid-cols-1 gap-2 sm:grid-cols-4">
	{@render statPill('Key Attribute', skill.attribute)}
	{@render statPill('Trained Only', skill.trained_only ? 'Yes' : 'No')}
	{@render statPill('Armour Check Penalty', skill.armour_check_penalty ? 'Applies' : 'None')}
</section>

{@render statPill('Action Time', skill.time)}

{#if skill.retry}
	{@render statPill('Retry', skill.retry)}
{/if}

{#if skill.description}
	<section class="flex flex-col gap-2">
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">Overview</h3>
		<p class="text-sm leading-relaxed whitespace-pre-line text-foreground/90">
			{skill.description}
		</p>
	</section>
{/if}

{#if skill.actions && skill.actions.length > 0}
	<section class="flex flex-col gap-3">
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
			Skill Actions
		</h3>
		<div class="flex flex-col gap-2.5">
			{#each skill.actions as action (action.name)}
				<Card.Root class="py-3">
					<Card.Header class="px-4 py-0">
						<div class="flex flex-wrap items-center justify-between gap-2">
							<Card.Title class="text-sm font-semibold">{action.name}</Card.Title>
							{#if action.trained_only}
								<Badge variant="secondary">Trained Only</Badge>
							{/if}
						</div>
					</Card.Header>
					{#if action.description}
						<Card.Content class="px-4 pt-1 pb-0">
							<p class="text-sm leading-relaxed text-muted-foreground">{action.description}</p>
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
	<section class="flex flex-col gap-2">
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
			Class Skill For
		</h3>
		<div class="flex flex-wrap gap-1.5">
			{#each skill.classes as className (className)}
				{@render entityLink('classes', className, onNavigate)}
			{/each}
		</div>
	</section>
{/if}
