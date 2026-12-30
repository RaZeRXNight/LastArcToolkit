<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import { ArrowUpRight01Icon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import CompendiumItemLink from '../CompendiumItemLink.svelte';
	import type { SupplementalTalentTreeEntry } from '../types.js';

	interface Props {
		tree: SupplementalTalentTreeEntry;
	}

	let { tree }: Props = $props();

	let tierLabel = $derived(
		tree.target_class_tier === 'advanced'
			? 'Advanced Class'
			: tree.target_class_tier === 'general'
				? 'General'
				: 'Base Class'
	);
	let isGeneral = $derived(
		tree.target_class_tier === 'general' || tree.target_class.trim().toLowerCase() === 'general'
	);
</script>

<section
	class="flex min-w-0 flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-muted/40 px-3.5 py-2.5"
>
	<div class="flex min-w-0 flex-col gap-0.5">
		<span class="field-eyebrow">Target Class</span>
		{#if isGeneral}
			<span class="text-sm font-semibold text-foreground">{tree.target_class}</span>
		{:else}
			<CompendiumItemLink
				type="classes"
				target={tree.target_class}
				class="group inline-flex items-center gap-1 text-sm font-semibold text-primary hover:underline"
			>
				<span>{tree.target_class}</span>
				<HugeiconsIcon
					icon={ArrowUpRight01Icon}
					strokeWidth={2}
					class="size-3.5 shrink-0 transition-transform group-hover:translate-x-0.5"
				/>
			</CompendiumItemLink>
		{/if}
	</div>
	<Badge variant={tree.target_class_tier === 'advanced' ? 'default' : 'outline'}>
		{tierLabel}
	</Badge>
</section>

{#if tree.description}
	<p
		class="text-sm leading-relaxed text-wrap wrap-break-word whitespace-pre-line text-foreground/90"
	>
		{tree.description}
	</p>
{/if}

{#if tree.talents && tree.talents.length > 0}
	<section class="flex min-w-0 flex-col gap-3">
		<h3 class="section-eyebrow section-eyebrow--muted">
			Talents ({tree.talents.length})
		</h3>
		<div class="flex min-w-0 flex-col gap-2.5">
			{#each tree.talents as talent, idx (`${talent.name}-${idx}`)}
				<Card.Root class="min-w-0 py-3">
					<Card.Header class="px-4 py-0">
						<div class="flex flex-wrap items-center justify-between gap-2">
							<Card.Title class="text-sm font-semibold text-wrap wrap-break-word">
								{talent.name}
							</Card.Title>
							{#if talent.prerequisites && talent.prerequisites.length > 0}
								<Badge variant="outline" class="text-[11px]">
									Requires: {talent.prerequisites.join(', ')}
								</Badge>
							{/if}
						</div>
					</Card.Header>
					{#if talent.description}
						<Card.Content class="px-4 pt-1.5 pb-0">
							<p
								class="text-sm leading-relaxed text-wrap wrap-break-word whitespace-pre-line text-muted-foreground"
							>
								{talent.description}
							</p>
						</Card.Content>
					{/if}
				</Card.Root>
			{/each}
		</div>
	</section>
{/if}
