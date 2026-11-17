<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Table from '#lib/components/ui/table/index.js';
	import type { ClassEntry, ElementType } from '../types.js';
	import { entityLink, statPill } from './DetailPrimitives.svelte';

	interface Props {
		cls: ClassEntry;
		onNavigate?: (targetType: ElementType, name: string) => void;
	}

	let { cls, onNavigate }: Props = $props();
</script>

{#if cls.description}
	<p class="text-sm leading-relaxed whitespace-pre-line text-foreground/90">
		{cls.description}
	</p>
{/if}

<section class="flex flex-col gap-3">
	<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
		Class Statistics
	</h3>
	<div class="grid grid-cols-1 gap-2 sm:grid-cols-2">
		{@render statPill('Hit Points', cls.hit_points)}
		{@render statPill('Mana Points', cls.mana_points)}
		{@render statPill('Initiative', cls.initiative)}
		{@render statPill('Defence Bonuses', cls.defence_bonuses)}
		{@render statPill('Starting Gold', cls.starting_gold)}
		{@render statPill('Trained Skills', cls.class_skills?.trained)}
	</div>
</section>

{#if cls.class_skills?.skills && cls.class_skills.skills.length > 0}
	<section class="flex flex-col gap-2">
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
			Class Skills
		</h3>
		<div class="flex flex-wrap gap-1.5">
			{#each cls.class_skills.skills as skillName (skillName)}
				{@render entityLink('skills', skillName, onNavigate)}
			{/each}
		</div>
	</section>
{/if}

{#if (cls.starting_technicks && cls.starting_technicks.length > 0) || (cls.bonus_technicks && cls.bonus_technicks.length > 0)}
	<section class="grid grid-cols-1 gap-4 sm:grid-cols-2">
		{#if cls.starting_technicks && cls.starting_technicks.length > 0}
			<div class="flex flex-col gap-2">
				<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
					Starting Technicks
				</h3>
				<div class="flex flex-wrap gap-1.5">
					{#each cls.starting_technicks as tech (tech)}
						{@render entityLink('technicks', tech, onNavigate)}
					{/each}
				</div>
			</div>
		{/if}
		{#if cls.bonus_technicks && cls.bonus_technicks.length > 0}
			<div class="flex flex-col gap-2">
				<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
					Bonus Technicks
				</h3>
				<div class="flex flex-wrap gap-1.5">
					{#each cls.bonus_technicks as tech (tech)}
						{@render entityLink('technicks', tech, onNavigate)}
					{/each}
				</div>
			</div>
		{/if}
	</section>
{/if}

{#if cls.progression && cls.progression.length > 0}
	<section class="flex flex-col gap-3">
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
			Level Progression
		</h3>
		<div class="overflow-x-auto rounded-lg border border-border">
			<Table.Root>
				<Table.Header>
					<Table.Row class="bg-muted/40">
						<Table.Head class="w-20 text-start font-semibold">Level</Table.Head>
						<Table.Head class="text-start font-semibold">Features</Table.Head>
					</Table.Row>
				</Table.Header>
				<Table.Body>
					{#each cls.progression as row (row.level)}
						<Table.Row>
							<Table.Cell class="font-mono font-semibold">Lv. {row.level}</Table.Cell>
							<Table.Cell class="text-sm whitespace-normal">
								{row.features.length > 0 ? row.features.join(', ') : '—'}
							</Table.Cell>
						</Table.Row>
					{/each}
				</Table.Body>
			</Table.Root>
		</div>
	</section>
{/if}

{#if cls.talent_trees && cls.talent_trees.length > 0}
	<section class="flex flex-col gap-4">
		<h3 class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
			Talent Trees
		</h3>
		{#each cls.talent_trees as tree (tree.name)}
			<Card.Root class="py-4">
				<Card.Header class="px-4 py-0">
					<Card.Title class="text-base font-bold">{tree.name}</Card.Title>
					{#if tree.description}
						<Card.Description>{tree.description}</Card.Description>
					{/if}
				</Card.Header>
				<Card.Content class="flex flex-col gap-2.5 px-4 pt-3 pb-0">
					{#each tree.talents as talent (talent.name)}
						<div class="flex flex-col gap-1 rounded-lg border border-border bg-muted/30 p-3">
							<div class="flex flex-wrap items-center justify-between gap-2">
								<span class="text-sm font-semibold">{talent.name}</span>
								{#if talent.prerequisites && talent.prerequisites.length > 0}
									<Badge variant="outline">
										Requires: {talent.prerequisites.join(', ')}
									</Badge>
								{/if}
							</div>
							{#if talent.description}
								<p class="text-sm leading-relaxed text-muted-foreground">
									{talent.description}
								</p>
							{/if}
						</div>
					{/each}
				</Card.Content>
			</Card.Root>
		{/each}
	</section>
{/if}
