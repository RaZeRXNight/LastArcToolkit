<script lang="ts">
	import { formatSignedModifier, type BreakGaugePenalties } from '#lib/characters/calculator.js';
	import {
		countAvailableSkillActions,
		truncateSkillActionDescription,
		type SkillActionGroup
	} from '#lib/characters/extraActions.js';
	import type { ComputedSkillEntry } from '#lib/characters/types.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Empty from '#lib/components/ui/empty/index.js';
	import * as InputGroup from '#lib/components/ui/input-group/index.js';
	import * as ScrollArea from '#lib/components/ui/scroll-area/index.js';
	import { cn } from '#lib/utils.js';
	import { Cancel01Icon, Compass01Icon, Search01Icon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { SvelteSet } from 'svelte/reactivity';

	interface Props {
		actionGroups: SkillActionGroup[];
		breakPenalties: BreakGaugePenalties;
		onInspectSkill: (skill: ComputedSkillEntry) => void;
	}

	let { actionGroups, breakPenalties, onInspectSkill }: Props = $props();

	let searchQuery = $state('');
	let trainingFilter = $state<'all' | 'trained' | 'untrained'>('all');
	const expandedActionIds = new SvelteSet<string>();

	function toggleActionExpanded(actionId: string) {
		if (expandedActionIds.has(actionId)) {
			expandedActionIds.delete(actionId);
		} else {
			expandedActionIds.add(actionId);
		}
	}

	let totalActionCount = $derived(countAvailableSkillActions(actionGroups));

	let filteredGroups = $derived.by(() => {
		const q = searchQuery.trim().toLowerCase();
		const result: SkillActionGroup[] = [];

		for (const group of actionGroups) {
			if (trainingFilter === 'trained' && !group.skill.trained) continue;
			if (trainingFilter === 'untrained' && group.skill.trained) continue;

			const skillMatches =
				!q ||
				group.skill.name.toLowerCase().includes(q) ||
				group.skill.attribute.toLowerCase().includes(q);

			const matchingActions = skillMatches
				? group.actions
				: group.actions.filter(
						(a) => a.name.toLowerCase().includes(q) || a.description.toLowerCase().includes(q)
					);

			if (matchingActions.length > 0) {
				result.push({
					...group,
					actions: matchingActions
				});
			}
		}

		return result;
	});

	let filteredActionCount = $derived(countAvailableSkillActions(filteredGroups));
</script>

<Card.Root
	class="flex min-w-0 flex-col gap-0 overflow-hidden rounded-xl border-border/80 py-0 lg:h-full lg:min-h-0"
>
	<Card.Header class="shrink-0 border-b border-border/70 bg-card/90 px-4 py-3 sm:px-5">
		<div class="flex flex-col gap-2.5">
			<div class="flex flex-wrap items-start justify-between gap-2">
				<div class="min-w-0">
					<div class="flex flex-wrap items-center gap-2">
						<Card.Title class="font-serif text-xl font-bold">Extra Actions</Card.Title>
						<Badge variant="secondary" class="font-mono text-xs tabular-nums">
							{filteredActionCount === totalActionCount
								? `${totalActionCount} Available`
								: `${filteredActionCount} / ${totalActionCount}`}
						</Badge>
					</div>
					<Card.Description class="text-xs">
						Skill actions available from your trained skills and untrained-accessible skills.
						{#if breakPenalties.roll_penalty < 0}
							<strong class="font-mono text-destructive tabular-nums">
								· Break Penalty {breakPenalties.roll_penalty}
							</strong>
						{/if}
					</Card.Description>
				</div>

				<div
					class="flex flex-wrap items-center gap-1 rounded-full border border-border bg-muted/35 p-0.5"
				>
					{#each [{ id: 'all' as const, label: 'All' }, { id: 'trained' as const, label: 'Trained' }, { id: 'untrained' as const, label: 'Untrained OK' }] as opt (opt.id)}
						<button
							type="button"
							aria-pressed={trainingFilter === opt.id}
							onclick={() => (trainingFilter = opt.id)}
							class={cn(
								'rounded-full px-2.5 py-1 text-[11px] font-semibold transition-colors',
								trainingFilter === opt.id
									? 'bg-secondary text-secondary-foreground'
									: 'text-muted-foreground hover:text-foreground'
							)}
						>
							{opt.label}
						</button>
					{/each}
				</div>
			</div>

			<InputGroup.Root class="w-full">
				<InputGroup.Addon align="inline-start">
					<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
				</InputGroup.Addon>
				<InputGroup.Input
					type="search"
					placeholder="Filter actions by name, skill, or description..."
					bind:value={searchQuery}
					aria-label="Filter extra actions"
				/>
				{#if searchQuery}
					<InputGroup.Addon align="inline-end">
						<InputGroup.Button
							type="button"
							variant="ghost"
							size="icon-xs"
							onclick={() => (searchQuery = '')}
							aria-label="Clear action search"
						>
							<HugeiconsIcon icon={Cancel01Icon} strokeWidth={2} />
						</InputGroup.Button>
					</InputGroup.Addon>
				{/if}
			</InputGroup.Root>
		</div>
	</Card.Header>

	<Card.Content class="flex min-h-0 flex-1 flex-col overflow-hidden p-0">
		<ScrollArea.Root orientation="vertical" class="min-h-0 flex-1 overflow-hidden">
			<div class="flex flex-col gap-4 p-4 sm:p-5">
				{#if totalActionCount === 0}
					<Empty.Root class="py-10">
						<Empty.Header>
							<Empty.Media variant="icon">
								<HugeiconsIcon icon={Compass01Icon} strokeWidth={2} />
							</Empty.Media>
							<Empty.Title>No skill actions loaded</Empty.Title>
							<Empty.Description>
								Skill action definitions require the rulebook skills catalog. If you are offline,
								reconnect to load full action details.
							</Empty.Description>
						</Empty.Header>
					</Empty.Root>
				{:else if filteredGroups.length === 0}
					<Empty.Root class="py-10">
						<Empty.Header>
							<Empty.Media variant="icon">
								<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
							</Empty.Media>
							<Empty.Title>No matching actions</Empty.Title>
							<Empty.Description>
								No available skill actions matched your current filter or search query.
							</Empty.Description>
						</Empty.Header>
						<Empty.Content>
							<Button
								type="button"
								variant="outline"
								size="sm"
								onclick={() => {
									searchQuery = '';
									trainingFilter = 'all';
								}}
							>
								Reset Filters
							</Button>
						</Empty.Content>
					</Empty.Root>
				{:else}
					{#each filteredGroups as group (group.skill.name)}
						{@const effectiveMod = group.skill.modifier + breakPenalties.roll_penalty}
						<section aria-label={`${group.skill.name} actions`} class="flex min-w-0 flex-col gap-2">
							<div
								class="flex flex-wrap items-center justify-between gap-2 border-b border-border/70 pb-1.5"
							>
								<div class="flex min-w-0 flex-wrap items-center gap-1.5">
									<button
										type="button"
										onclick={() => onInspectSkill(group.skill)}
										class="font-serif text-base font-bold text-foreground underline decoration-primary/35 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
									>
										{group.skill.name}
									</button>
									<Badge variant="outline" class="font-mono text-[10px]">
										{group.skill.attribute}
									</Badge>
									{#if group.skill.focused}
										<Badge variant="secondary" class="text-[10px]">Focus</Badge>
									{:else if group.skill.trained}
										<Badge variant="default" class="text-[10px]">Trained</Badge>
									{:else}
										<Badge variant="outline" class="text-[10px] text-muted-foreground">
											Untrained
										</Badge>
									{/if}
								</div>

								<span
									class={cn(
										'shrink-0 rounded-md px-2 py-0.5 font-mono text-xs font-bold tabular-nums',
										breakPenalties.roll_penalty < 0
											? 'bg-destructive text-destructive-foreground'
											: group.skill.trained
												? 'bg-primary text-primary-foreground'
												: 'bg-muted text-foreground'
									)}
									title={breakPenalties.roll_penalty < 0
										? `Base ${formatSignedModifier(group.skill.modifier)} (${breakPenalties.roll_penalty} Break Gauge)`
										: `${group.skill.name} check modifier`}
								>
									{formatSignedModifier(effectiveMod)}
								</span>
							</div>

							<div class="grid grid-cols-1 gap-2 sm:grid-cols-2">
								{#each group.actions as action (action.id)}
									<div
										class="flex min-w-0 flex-col gap-1 rounded-xl border border-border/80 bg-muted/20 p-3"
									>
										<div class="flex flex-wrap items-start justify-between gap-1.5">
											<span class="min-w-0 flex-1 text-sm font-bold break-words text-foreground">
												{action.name}
											</span>
											{#if action.actionTrainedOnly}
												<Badge variant="secondary" class="shrink-0 text-[10px]">
													Trained Action
												</Badge>
											{/if}
										</div>
										{#if action.description}
											{@const preview = truncateSkillActionDescription(action.description)}
											{@const isExpanded = expandedActionIds.has(action.id)}
											<div class="flex flex-col items-start gap-1">
												<p class="text-xs leading-relaxed break-words text-muted-foreground">
													{isExpanded || !preview.isTruncated ? action.description : preview.text}
												</p>
												{#if preview.isTruncated}
													<button
														type="button"
														aria-expanded={isExpanded}
														onclick={() => toggleActionExpanded(action.id)}
														class="text-xs font-semibold text-primary underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary/80 hover:decoration-primary"
													>
														{isExpanded ? 'Show less' : 'Read more'}
													</button>
												{/if}
											</div>
										{/if}
									</div>
								{/each}
							</div>
						</section>
					{/each}
				{/if}
			</div>
		</ScrollArea.Root>
	</Card.Content>
</Card.Root>
