<script lang="ts">
	import {
		ATTRIBUTES,
		ATTRIBUTE_ABBR,
		ATTRIBUTE_NAMES,
		formatSignedModifier,
		type BreakGaugePenalties
	} from '#lib/characters/calculator.js';
	import {
		buildGeneralCombatActions,
		countAvailableSkillActions,
		groupSkillActionGroupsByAttribute,
		truncateSkillActionDescription,
		type ExtraActionsAttributeFilter,
		type GeneralActionCost,
		type SkillActionGroup
	} from '#lib/characters/extraActions.js';
	import type {
		AttributeKey,
		ComputedCharacterSheet,
		ComputedSkillEntry,
		ShieldBlockSummary
	} from '#lib/characters/types.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Empty from '#lib/components/ui/empty/index.js';
	import * as InputGroup from '#lib/components/ui/input-group/index.js';
	import * as ScrollArea from '#lib/components/ui/scroll-area/index.js';
	import { cn } from '#lib/utils.js';
	import {
		ArrowDown01Icon,
		ArrowUp01Icon,
		Cancel01Icon,
		Compass01Icon,
		HeartCheckIcon,
		Search01Icon,
		Shield01Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { SvelteSet } from 'svelte/reactivity';

	interface Props {
		sheet: ComputedCharacterSheet;
		actionGroups: SkillActionGroup[];
		breakPenalties: BreakGaugePenalties;
		effectiveSpeed: number;
		activeShieldBlock?: ShieldBlockSummary | null;
		canEdit: boolean;
		saving: boolean;
		attributeFilter: ExtraActionsAttributeFilter;
		onInspectSkill: (skill: ComputedSkillEntry) => void;
		onTriggerSecondWind: () => void;
	}

	let {
		sheet,
		actionGroups,
		breakPenalties,
		effectiveSpeed,
		activeShieldBlock = null,
		canEdit,
		saving,
		attributeFilter = $bindable<ExtraActionsAttributeFilter>('all'),
		onInspectSkill,
		onTriggerSecondWind
	}: Props = $props();

	let searchQuery = $state('');
	let trainingFilter = $state<'all' | 'trained' | 'untrained'>('all');
	let generalActionsExpanded = $state(true);
	const expandedActionIds = new SvelteSet<string>();

	function toggleActionExpanded(actionId: string) {
		if (expandedActionIds.has(actionId)) {
			expandedActionIds.delete(actionId);
		} else {
			expandedActionIds.add(actionId);
		}
	}

	let secondWindRemaining = $derived(
		Math.max(0, sheet.stats.second_wind_uses - sheet.play_state.second_wind_used)
	);

	let generalActions = $derived(
		buildGeneralCombatActions({
			speed: effectiveSpeed,
			secondWindHeal: sheet.stats.second_wind_heal,
			secondWindRemaining,
			secondWindMax: sheet.stats.second_wind_uses,
			equippedShieldName: sheet.equipment.equipped_shield?.name ?? null,
			equippedShieldBlock: activeShieldBlock ?? sheet.equipment.equipped_shield_block
		})
	);

	let filteredGeneralActions = $derived.by(() => {
		const q = searchQuery.trim().toLowerCase();
		if (!q) return generalActions;
		return generalActions.filter(
			(a) =>
				a.name.toLowerCase().includes(q) ||
				a.actionCost.toLowerCase().includes(q) ||
				a.description.toLowerCase().includes(q)
		);
	});

	let showGeneralSection = $derived(attributeFilter === 'all' || attributeFilter === 'general');

	let totalSkillActionCount = $derived(countAvailableSkillActions(actionGroups));

	let attributeCounts = $derived.by(() => {
		const counts: Record<AttributeKey, number> = {
			str: 0,
			vit: 0,
			agi: 0,
			int: 0,
			mnd: 0,
			chr: 0
		};
		for (const section of groupSkillActionGroupsByAttribute(actionGroups)) {
			counts[section.attribute] = section.actionCount;
		}
		return counts;
	});

	let filteredSkillGroups = $derived.by(() => {
		if (attributeFilter === 'general') return [];
		const q = searchQuery.trim().toLowerCase();
		const result: SkillActionGroup[] = [];

		for (const group of actionGroups) {
			const groupAttrKey = group.skill.attribute.trim().toLowerCase() as AttributeKey;
			if (attributeFilter !== 'all' && groupAttrKey !== attributeFilter) continue;
			if (trainingFilter === 'trained' && !group.skill.trained) continue;
			if (trainingFilter === 'untrained' && group.skill.trained) continue;

			const attrFullName = groupAttrKey in ATTRIBUTE_NAMES ? ATTRIBUTE_NAMES[groupAttrKey] : '';
			const skillMatches =
				!q ||
				group.skill.name.toLowerCase().includes(q) ||
				group.skill.attribute.toLowerCase().includes(q) ||
				attrFullName.toLowerCase().includes(q);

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

	let filteredAttributeSections = $derived(groupSkillActionGroupsByAttribute(filteredSkillGroups));

	let filteredSkillActionCount = $derived(countAvailableSkillActions(filteredSkillGroups));

	let attributeFilterOptions = $derived<
		{ id: ExtraActionsAttributeFilter; label: string; count: number }[]
	>([
		{ id: 'all', label: 'All', count: totalSkillActionCount + generalActions.length },
		{ id: 'general', label: 'General', count: generalActions.length },
		...ATTRIBUTES.map((attr) => ({
			id: attr,
			label: ATTRIBUTE_ABBR[attr],
			count: attributeCounts[attr]
		}))
	]);

	function getActionCostBadgeVariant(cost: GeneralActionCost): 'default' | 'secondary' | 'outline' {
		if (cost === 'Primary Action' || cost === 'Primary + Secondary') return 'default';
		if (cost === 'Reaction' || cost === 'Minor Action' || cost === '3 Minor Actions') {
			return 'secondary';
		}
		return 'outline';
	}

	function resetAllFilters() {
		searchQuery = '';
		trainingFilter = 'all';
		attributeFilter = 'all';
	}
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
							{#if attributeFilter === 'general'}
								{filteredGeneralActions.length} General
							{:else if attributeFilter === 'all' && !searchQuery.trim() && trainingFilter === 'all'}
								{generalActions.length} General · {totalSkillActionCount} Skill
							{:else}
								{filteredSkillActionCount} Skill{showGeneralSection
									? ` · ${filteredGeneralActions.length} General`
									: ''}
							{/if}
						</Badge>
					</div>
					<Card.Description class="text-xs">
						General combat cheat sheet plus skill actions grouped by attribute.
						{#if breakPenalties.roll_penalty < 0}
							<strong class="font-mono text-destructive tabular-nums">
								· Break Penalty {breakPenalties.roll_penalty}
							</strong>
						{/if}
					</Card.Description>
				</div>

				{#if attributeFilter !== 'general'}
					<div
						class="flex flex-wrap items-center gap-1 rounded-full border border-border bg-muted/35 p-0.5"
					>
						{#each [{ id: 'all' as const, label: 'All' }, { id: 'trained' as const, label: 'Trained' }, { id: 'untrained' as const, label: 'Untrained OK' }] as opt (opt.id)}
							<button
								type="button"
								aria-pressed={trainingFilter === opt.id}
								onclick={() => (trainingFilter = opt.id)}
								class={cn(
									'rounded-full px-2.5 py-1 text-[11px] font-semibold transition-all duration-150',
									trainingFilter === opt.id
										? 'bg-secondary text-secondary-foreground shadow-2xs'
										: 'text-muted-foreground hover:bg-muted/60 hover:text-foreground'
								)}
							>
								{opt.label}
							</button>
						{/each}
					</div>
				{/if}
			</div>

			<!-- Attribute Filter Bar -->
			<div
				role="group"
				aria-label="Filter extra actions by attribute"
				class="flex flex-wrap items-center gap-1"
			>
				{#each attributeFilterOptions as opt (opt.id)}
					{@const isSelected = attributeFilter === opt.id}
					<button
						type="button"
						aria-pressed={isSelected}
						onclick={() => (attributeFilter = opt.id)}
						class={cn(
							'inline-flex items-center gap-1 rounded-full border px-2.5 py-1 font-mono text-[11px] font-semibold transition-all duration-150',
							isSelected
								? 'border-primary bg-primary text-primary-foreground shadow-2xs'
								: 'border-border/80 bg-background/70 text-muted-foreground hover:border-primary/50 hover:bg-muted/50 hover:text-foreground'
						)}
					>
						<span>{opt.label}</span>
						{#if opt.id !== 'all' && opt.id !== 'vit'}
							<span
								class={cn('text-[10px] tabular-nums', isSelected ? 'opacity-90' : 'opacity-70')}
							>
								{opt.count}
							</span>
						{/if}
					</button>
				{/each}
			</div>

			<InputGroup.Root class="w-full">
				<InputGroup.Addon align="inline-start">
					<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
				</InputGroup.Addon>
				<InputGroup.Input
					type="search"
					placeholder="Filter general or skill actions by name, attribute, or description..."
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
			<div class="flex flex-col gap-5 p-4 sm:p-5">
				<!-- SECTION 0: GENERAL ACTIONS CHEAT SHEET (TOP OF EXTRA ACTIONS) -->
				{#if showGeneralSection && filteredGeneralActions.length > 0}
					<section
						aria-label="General Actions Cheat Sheet"
						class="flex min-w-0 flex-col gap-2.5 rounded-xl border border-secondary/35 bg-card/80 p-3.5"
					>
						<div class="flex flex-wrap items-center justify-between gap-2">
							<div class="flex min-w-0 flex-wrap items-center gap-2">
								<span
									class="inline-flex items-center gap-1.5 font-serif text-base font-bold text-foreground"
								>
									<HugeiconsIcon
										icon={Shield01Icon}
										strokeWidth={2}
										class="size-4 shrink-0 text-secondary dark:text-accent"
									/>
									<span>General Actions</span>
								</span>
								<Badge variant="secondary" class="font-mono text-[10px] tabular-nums">
									Cheat Sheet · {filteredGeneralActions.length}
								</Badge>
							</div>

							<div class="flex flex-wrap items-center gap-2">
								<span class="hidden font-mono text-[11px] text-muted-foreground sm:inline">
									Turn: 1 Primary · 1 Secondary · 1 Minor
								</span>
								{#if attributeFilter === 'all'}
									<Button
										type="button"
										variant="outline"
										size="xs"
										onclick={() => (generalActionsExpanded = !generalActionsExpanded)}
										aria-expanded={generalActionsExpanded}
									>
										<span>{generalActionsExpanded ? 'Hide' : 'Show'}</span>
										<HugeiconsIcon
											icon={generalActionsExpanded ? ArrowUp01Icon : ArrowDown01Icon}
											strokeWidth={2}
											data-icon="inline-end"
										/>
									</Button>
								{/if}
							</div>
						</div>

						{#if attributeFilter === 'general' || generalActionsExpanded}
							<div class="grid grid-cols-1 gap-2 sm:grid-cols-2">
								{#each filteredGeneralActions as gAction (gAction.id)}
									{@const preview = truncateSkillActionDescription(gAction.description)}
									{@const isExpanded = expandedActionIds.has(gAction.id)}
									{@const isSecondWind = gAction.id === 'general::second-wind'}
									<div
										class={cn(
											'flex min-w-0 flex-col gap-1.5 rounded-xl border bg-background/70 p-3',
											isSecondWind ? 'border-secondary/45' : 'border-border/75'
										)}
									>
										<div class="flex flex-wrap items-start justify-between gap-1.5">
											<span class="min-w-0 flex-1 text-sm font-bold break-words text-foreground">
												{gAction.name}
											</span>
											<div class="flex shrink-0 flex-wrap items-center gap-1">
												<Badge
													variant={getActionCostBadgeVariant(gAction.actionCost)}
													class="shrink-0 font-mono text-[10px]"
												>
													{gAction.actionCost}
												</Badge>
												{#if isSecondWind && canEdit}
													<Button
														type="button"
														variant="default"
														size="xs"
														disabled={saving || secondWindRemaining <= 0}
														onclick={onTriggerSecondWind}
														title={secondWindRemaining > 0
															? `Use Second Wind (+${sheet.stats.second_wind_heal} HP)`
															: 'No Second Wind uses remaining today'}
														class="h-5 px-2 text-[10px] font-semibold"
													>
														<HugeiconsIcon
															icon={HeartCheckIcon}
															strokeWidth={2}
															data-icon="inline-start"
														/>
														<span>Use</span>
													</Button>
												{/if}
											</div>
										</div>

										<div class="flex flex-col items-start gap-1">
											<p class="text-xs leading-relaxed break-words text-muted-foreground">
												{isExpanded || !preview.isTruncated ? gAction.description : preview.text}
											</p>
											{#if preview.isTruncated}
												<button
													type="button"
													aria-expanded={isExpanded}
													onclick={() => toggleActionExpanded(gAction.id)}
													class="text-xs font-semibold text-primary underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary/80 hover:decoration-primary"
												>
													{isExpanded ? 'Show less' : 'Read more'}
												</button>
											{/if}
										</div>
									</div>
								{/each}
							</div>
						{/if}
					</section>
				{/if}

				<!-- SECTION 1+: ATTRIBUTE-SECTIONED SKILL ACTIONS -->
				{#if attributeFilter === 'general'}
					{#if filteredGeneralActions.length === 0}
						<Empty.Root class="py-10">
							<Empty.Header>
								<Empty.Media variant="icon">
									<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
								</Empty.Media>
								<Empty.Title>No matching general actions</Empty.Title>
								<Empty.Description>
									No general combat actions matched your search query.
								</Empty.Description>
							</Empty.Header>
							<Empty.Content>
								<Button type="button" variant="outline" size="sm" onclick={resetAllFilters}>
									Reset Filters
								</Button>
							</Empty.Content>
						</Empty.Root>
					{/if}
				{:else if attributeFilter === 'vit' && filteredAttributeSections.length === 0}
					<div
						class="flex flex-col gap-3 rounded-xl border border-border/80 bg-muted/20 p-4 text-xs"
					>
						<div class="flex flex-wrap items-center justify-between gap-2">
							<div class="flex items-center gap-2">
								<span class="font-serif text-lg font-bold text-foreground">
									Vitality ({ATTRIBUTE_ABBR.vit})
								</span>
								<Badge variant="outline" class="font-mono text-xs tabular-nums">
									{sheet.attributes_detail.vit.final} ({formatSignedModifier(
										sheet.attributes_detail.vit.modifier
									)})
								</Badge>
							</div>
							<Badge variant="secondary" class="font-mono text-[10px]">Combat &amp; Recovery</Badge>
						</div>
						<p class="leading-relaxed text-muted-foreground">
							Vitality does not have standalone skills in Last Arc Tactics. Instead, it governs your
							Hit Points, Fortitude Defence (<strong class="font-mono text-foreground"
								>{sheet.stats.defences.fort}</strong
							>), Break Threshold (<strong class="font-mono text-foreground"
								>{sheet.stats.break_threshold}</strong
							>), and recovery actions like <strong>Second Wind</strong> and
							<strong>Recovery Action</strong>.
						</p>
						<div class="flex flex-wrap items-center gap-2 pt-1">
							<Button
								type="button"
								variant="secondary"
								size="xs"
								onclick={() => (attributeFilter = 'general')}
							>
								View General Actions
							</Button>
							<Button type="button" variant="outline" size="xs" onclick={resetAllFilters}>
								Show All Actions
							</Button>
						</div>
					</div>
				{:else if totalSkillActionCount === 0}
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
				{:else if filteredAttributeSections.length === 0 && (!showGeneralSection || filteredGeneralActions.length === 0)}
					<Empty.Root class="py-10">
						<Empty.Header>
							<Empty.Media variant="icon">
								<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
							</Empty.Media>
							<Empty.Title>No matching actions</Empty.Title>
							<Empty.Description>
								No available skill actions matched your current attribute filter or search query.
							</Empty.Description>
						</Empty.Header>
						<Empty.Content>
							<Button type="button" variant="outline" size="sm" onclick={resetAllFilters}>
								Reset Filters
							</Button>
						</Empty.Content>
					</Empty.Root>
				{:else if filteredAttributeSections.length === 0}
					<div
						class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-dashed border-border bg-muted/20 px-4 py-3 text-xs text-muted-foreground"
					>
						<span>No skill actions matched your current filter.</span>
						<Button type="button" variant="outline" size="xs" onclick={resetAllFilters}>
							Reset Filters
						</Button>
					</div>
				{:else}
					{#each filteredAttributeSections as attrSection (attrSection.attribute)}
						{@const attrDetail = sheet.attributes_detail[attrSection.attribute]}
						<section
							aria-label={`${attrSection.label} skill actions`}
							class="flex min-w-0 flex-col gap-3"
						>
							<!-- Attribute Section Header -->
							<div
								class="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border/80 bg-muted/35 px-3 py-2"
							>
								<div class="flex min-w-0 flex-wrap items-center gap-2">
									<h3 class="font-serif text-base font-bold text-foreground">
										{attrSection.label}
									</h3>
									<Badge variant="secondary" class="font-mono text-[10px]">
										{attrSection.abbr}
										{attrDetail.final} ({formatSignedModifier(attrDetail.modifier)})
									</Badge>
								</div>
								<span
									class="font-mono text-[11px] font-semibold text-muted-foreground tabular-nums"
								>
									{attrSection.actionCount}
									{attrSection.actionCount === 1 ? 'action' : 'actions'}
								</span>
							</div>

							<!-- Skill Groups within this Attribute -->
							<div class="flex min-w-0 flex-col gap-3.5 ps-0.5 sm:ps-1">
								{#each attrSection.groups as group (group.skill.name)}
									{@const effectiveMod = group.skill.modifier + breakPenalties.roll_penalty}
									<div
										aria-label={`${group.skill.name} actions`}
										class="flex min-w-0 flex-col gap-2"
									>
										<div
											class="flex flex-wrap items-center justify-between gap-2 border-b border-border/70 pb-1.5"
										>
											<div class="flex min-w-0 flex-wrap items-center gap-1.5">
												<button
													type="button"
													onclick={() => onInspectSkill(group.skill)}
													class="font-serif text-sm font-bold text-foreground underline decoration-primary/35 underline-offset-4 transition-all duration-200 ease-[cubic-bezier(0.34,1.56,0.64,1)] hover:text-primary hover:decoration-primary motion-safe:hover:-translate-y-0.5"
												>
													{group.skill.name}
												</button>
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
														<span
															class="min-w-0 flex-1 text-sm font-bold break-words text-foreground"
														>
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
																{isExpanded || !preview.isTruncated
																	? action.description
																	: preview.text}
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
