<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Table from '#lib/components/ui/table/index.js';
	import {
		fetchCompendiumItemDetail,
		type ClassEntry,
		type ClassTalentTree,
		type SupplementalTalentTreeDetail
	} from '../types.js';
	import { entityLink, statPill } from './DetailPrimitives.svelte';

	interface Props {
		cls: ClassEntry;
		supplementalTrees?: SupplementalTalentTreeDetail[];
	}

	let { cls, supplementalTrees = [] }: Props = $props();

	let fetchedSupplementalTrees = $state.raw<SupplementalTalentTreeDetail[]>([]);

	let coreTrees = $derived<ClassTalentTree[]>(
		(cls.talent_trees ?? []).filter((t) => !t.is_supplemental)
	);

	let inlineSupplementalTrees = $derived<SupplementalTalentTreeDetail[]>(
		(cls.talent_trees ?? [])
			.filter((t) => Boolean(t.is_supplemental))
			.map((t, idx) => ({
				id: -(idx + 1),
				name: t.name,
				target_class: cls.name,
				target_class_tier: cls.class_tier ?? 'base',
				description: t.description,
				talents: t.talents,
				source: t.source_name ? { uuid: t.source_id ?? '', name: t.source_name } : null
			}))
	);

	let mergedSupplementalTrees = $derived.by(() => {
		const combined: SupplementalTalentTreeDetail[] = [
			...supplementalTrees,
			...(cls.supplemental_talent_trees ?? []),
			...inlineSupplementalTrees,
			...fetchedSupplementalTrees
		];
		const seen: Record<string, true> = {};
		const deduped: SupplementalTalentTreeDetail[] = [];
		for (const tree of combined) {
			const key = tree.name.trim().toLowerCase();
			if (!key || seen[key]) continue;
			seen[key] = true;
			deduped.push(tree);
		}
		return deduped;
	});

	$effect(() => {
		const target = cls;
		const hasExplicitSupplemental =
			supplementalTrees.length > 0 ||
			target.supplemental_talent_trees !== undefined ||
			inlineSupplementalTrees.length > 0;
		fetchedSupplementalTrees = [];
		if (hasExplicitSupplemental || (!target.id && !target.name)) {
			return;
		}
		const controller = new AbortController();
		const identifier = target.id != null ? String(target.id) : target.name;
		void fetchCompendiumItemDetail('classes', identifier, {
			source_id: target.source_id,
			signal: controller.signal
		})
			.then((detail) => {
				if (!controller.signal.aborted) {
					fetchedSupplementalTrees = detail.supplemental_talent_trees ?? [];
				}
			})
			.catch(() => {
				// Best-effort hydration when opened from a partial/offline class object
			});
		return () => controller.abort();
	});

	let req = $derived(cls.requirements ?? null);
	let hasRequirements = $derived(
		Boolean(
			req &&
			(req.min_level != null ||
				(req.trained_skills && req.trained_skills.length > 0) ||
				(req.technicks && req.technicks.length > 0) ||
				req.talents ||
				(req.special && req.special.length > 0) ||
				(req.raw && req.raw.length > 0))
		)
	);
	let hasStructuredRequirements = $derived(
		Boolean(
			req &&
			(req.min_level != null ||
				(req.trained_skills && req.trained_skills.length > 0) ||
				(req.technicks && req.technicks.length > 0) ||
				req.talents ||
				(req.special && req.special.length > 0))
		)
	);
	let hasStats = $derived(
		Boolean(
			cls.hit_points ||
			cls.mana_points ||
			cls.initiative ||
			cls.defence_bonuses ||
			cls.starting_gold ||
			cls.class_skills?.trained
		)
	);
</script>

{#if cls.description}
	<p
		class="text-sm leading-relaxed text-wrap wrap-break-word whitespace-pre-line text-foreground/90"
	>
		{cls.description}
	</p>
{/if}

{#if hasRequirements && req}
	<section class="flex min-w-0 flex-col gap-3 rounded-lg border border-border bg-muted/30 p-3.5">
		<h3 class="section-eyebrow section-eyebrow--muted">Entry Requirements</h3>
		<div class="flex flex-col gap-2.5 text-sm">
			{#if req.min_level != null}
				<div class="flex flex-wrap items-center gap-2">
					<span class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
						Minimum Level:
					</span>
					<Badge variant="secondary" class="font-mono">Level {req.min_level}+</Badge>
				</div>
			{/if}
			{#if req.trained_skills && req.trained_skills.length > 0}
				<div class="flex flex-col gap-1">
					<span class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
						Trained Skills
					</span>
					<div class="flex flex-wrap gap-x-3 gap-y-1">
						{#each req.trained_skills as skillName, idx (`req-skill-${skillName}-${idx}`)}
							{@render entityLink('skills', skillName, undefined, cls.source_id)}
						{/each}
					</div>
				</div>
			{/if}
			{#if req.technicks && req.technicks.length > 0}
				<div class="flex flex-col gap-1">
					<span class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
						Technicks
					</span>
					<div class="flex flex-wrap gap-x-3 gap-y-1">
						{#each req.technicks as techName, idx (`req-tech-${techName}-${idx}`)}
							{@render entityLink('technicks', techName, undefined, cls.source_id)}
						{/each}
					</div>
				</div>
			{/if}
			{#if req.talents}
				<div class="flex flex-col gap-0.5">
					<span class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
						Talents
					</span>
					<p class="text-sm text-wrap wrap-break-word text-foreground/90">{req.talents}</p>
				</div>
			{/if}
			{#if req.special && req.special.length > 0}
				<div class="flex flex-col gap-1.5">
					<span class="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
						Special
					</span>
					{#each req.special as sp, idx (`req-sp-${sp.name}-${idx}`)}
						<div class="rounded-md border border-border bg-card/70 px-3 py-2">
							{#if sp.name}
								<span class="text-xs font-semibold text-foreground">{sp.name}: </span>
							{/if}
							<span class="text-xs leading-relaxed text-muted-foreground">{sp.description}</span>
						</div>
					{/each}
				</div>
			{/if}
			{#if !hasStructuredRequirements && req.raw && req.raw.length > 0}
				<ul class="list-disc space-y-1 ps-4 text-sm text-foreground/90">
					{#each req.raw as line, idx (`req-raw-${idx}`)}
						<li class="text-wrap wrap-break-word">{line}</li>
					{/each}
				</ul>
			{/if}
		</div>
	</section>
{/if}

{#if hasStats}
	<section class="flex min-w-0 flex-col gap-3">
		<h3 class="section-eyebrow section-eyebrow--muted">Class Statistics</h3>
		<div class="flex flex-wrap items-stretch justify-evenly gap-2">
			{@render statPill('Hit Points', cls.hit_points, 'min-w-40 flex-1')}
			{@render statPill('Mana Points', cls.mana_points, 'min-w-40 flex-1')}
			{@render statPill('Initiative', cls.initiative, 'min-w-40 flex-1')}
			{@render statPill('Defence Bonuses', cls.defence_bonuses, 'min-w-40 flex-1')}
			{@render statPill('Starting Gold', cls.starting_gold, 'min-w-40 flex-1')}
			{@render statPill('Trained Skills', cls.class_skills?.trained, 'min-w-40 flex-1')}
		</div>
	</section>
{/if}

{#if cls.class_skills?.skills && cls.class_skills.skills.length > 0}
	<section class="flex flex-col gap-1.5">
		<h3 class="section-eyebrow section-eyebrow--muted">Class Skills</h3>
		<div class="flex flex-wrap gap-x-3 gap-y-1">
			{#each cls.class_skills.skills as skillName (skillName)}
				{@render entityLink('skills', skillName, undefined, cls.source_id)}
			{/each}
		</div>
	</section>
{/if}

{#if (cls.starting_technicks && cls.starting_technicks.length > 0) || (cls.bonus_technicks && cls.bonus_technicks.length > 0)}
	<section class="grid grid-cols-1 gap-4 sm:grid-cols-2">
		{#if cls.starting_technicks && cls.starting_technicks.length > 0}
			<div class="flex flex-col gap-1.5">
				<h3 class="section-eyebrow section-eyebrow--muted">Starting Technicks</h3>
				<div class="flex flex-wrap gap-x-3 gap-y-1">
					{#each cls.starting_technicks as tech (tech)}
						{@render entityLink('technicks', tech, undefined, cls.source_id)}
					{/each}
				</div>
			</div>
		{/if}
		{#if cls.bonus_technicks && cls.bonus_technicks.length > 0}
			<div class="flex flex-col gap-1.5">
				<h3 class="section-eyebrow section-eyebrow--muted">Bonus Technicks</h3>
				<div class="flex flex-wrap gap-x-3 gap-y-1">
					{#each cls.bonus_technicks as tech (tech)}
						{@render entityLink('technicks', tech, undefined, cls.source_id)}
					{/each}
				</div>
			</div>
		{/if}
	</section>
{/if}

{#if cls.progression && cls.progression.length > 0}
	<section class="flex flex-col gap-3">
		<h3 class="section-eyebrow section-eyebrow--muted">Level Progression</h3>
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
							<Table.Cell class="text-sm text-wrap wrap-break-word whitespace-normal">
								{row.features.length > 0 ? row.features.join(', ') : '—'}
							</Table.Cell>
						</Table.Row>
					{/each}
				</Table.Body>
			</Table.Root>
		</div>
	</section>
{/if}

{#if cls.class_features && cls.class_features.length > 0}
	<section class="flex min-w-0 flex-col gap-3">
		<h3 class="section-eyebrow section-eyebrow--muted">Class Features</h3>
		<div class="flex min-w-0 flex-col gap-2.5">
			{#each cls.class_features as feat, idx (`feat-${feat.name}-${idx}`)}
				<Card.Root class="min-w-0 py-3">
					<Card.Header class="px-4 py-0">
						<Card.Title class="text-sm font-semibold text-wrap wrap-break-word">
							{feat.name}
						</Card.Title>
					</Card.Header>
					{#if feat.description}
						<Card.Content class="px-4 pt-1.5 pb-0">
							<p
								class="text-sm leading-relaxed text-wrap wrap-break-word whitespace-pre-line text-muted-foreground"
							>
								{feat.description}
							</p>
						</Card.Content>
					{/if}
				</Card.Root>
			{/each}
		</div>
	</section>
{/if}

{#if cls.available_talent_trees && cls.available_talent_trees.length > 0}
	<section class="flex flex-col gap-2">
		<h3 class="section-eyebrow section-eyebrow--muted">Available Talent Trees</h3>
		<div class="flex flex-wrap gap-1.5">
			{#each cls.available_talent_trees as treeName, idx (`avail-tree-${treeName}-${idx}`)}
				<Badge variant="outline" class="text-xs">{treeName}</Badge>
			{/each}
		</div>
	</section>
{/if}

{#if coreTrees.length > 0}
	<section class="flex min-w-0 flex-col gap-4">
		<h3 class="section-eyebrow section-eyebrow--muted">Talent Trees</h3>
		{#each coreTrees as tree (tree.name)}
			<Card.Root class="min-w-0 py-4">
				<Card.Header class="px-4 py-0">
					<Card.Title class="text-base font-bold text-wrap wrap-break-word">{tree.name}</Card.Title>
					{#if tree.description}
						<Card.Description class="text-wrap wrap-break-word">{tree.description}</Card.Description
						>
					{/if}
				</Card.Header>
				<Card.Content class="flex min-w-0 flex-col gap-2.5 px-4 pt-3 pb-0">
					{#each tree.talents as talent (talent.name)}
						<div
							class="flex min-w-0 flex-col gap-1 overflow-hidden rounded-lg border border-border bg-muted/30 p-3"
						>
							<div class="flex flex-wrap items-center justify-between gap-2">
								<span class="text-sm font-semibold text-wrap wrap-break-word">{talent.name}</span>
								{#if talent.prerequisites && talent.prerequisites.length > 0}
									<Badge variant="outline">
										Requires: {talent.prerequisites.join(', ')}
									</Badge>
								{/if}
							</div>
							{#if talent.description}
								<p class="text-sm leading-relaxed text-wrap wrap-break-word text-muted-foreground">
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

{#if mergedSupplementalTrees.length > 0}
	<section class="flex min-w-0 flex-col gap-4">
		<h3 class="section-eyebrow section-eyebrow--muted">Supplemental Talent Trees</h3>
		{#each mergedSupplementalTrees as tree (tree.name)}
			<Card.Root class="min-w-0 py-4">
				<Card.Header class="px-4 py-0">
					<div class="flex flex-wrap items-center justify-between gap-2">
						<Card.Title class="text-base font-bold text-wrap wrap-break-word">
							{tree.name}
						</Card.Title>
						{#if tree.source?.name}
							<Badge variant="secondary" class="w-fit text-[10px]">
								{tree.source.name}
							</Badge>
						{/if}
					</div>
					{#if tree.description}
						<Card.Description class="pt-1 text-wrap wrap-break-word">
							{tree.description}
						</Card.Description>
					{/if}
				</Card.Header>
				<Card.Content class="flex min-w-0 flex-col gap-2.5 px-4 pt-3 pb-0">
					{#each tree.talents as talent, idx (`${tree.name}-${talent.name}-${idx}`)}
						<div
							class="flex min-w-0 flex-col gap-1 overflow-hidden rounded-lg border border-border bg-muted/30 p-3"
						>
							<div class="flex flex-wrap items-center justify-between gap-2">
								<span class="text-sm font-semibold text-wrap wrap-break-word">{talent.name}</span>
								{#if talent.prerequisites && talent.prerequisites.length > 0}
									<Badge variant="outline">
										Requires: {talent.prerequisites.join(', ')}
									</Badge>
								{/if}
							</div>
							{#if talent.description}
								<p class="text-sm leading-relaxed text-wrap wrap-break-word text-muted-foreground">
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

{#if cls.extra_sections && cls.extra_sections.length > 0}
	<section class="flex min-w-0 flex-col gap-3">
		{#each cls.extra_sections as sec, idx (`extra-${sec.title}-${idx}`)}
			<Card.Root class="min-w-0 py-3.5">
				<Card.Header class="px-4 py-0">
					<Card.Title class="text-sm font-bold text-wrap wrap-break-word">{sec.title}</Card.Title>
				</Card.Header>
				{#if sec.content}
					<Card.Content class="px-4 pt-1.5 pb-0">
						<p
							class="text-sm leading-relaxed text-wrap wrap-break-word whitespace-pre-line text-muted-foreground"
						>
							{sec.content}
						</p>
					</Card.Content>
				{/if}
			</Card.Root>
		{/each}
	</section>
{/if}
