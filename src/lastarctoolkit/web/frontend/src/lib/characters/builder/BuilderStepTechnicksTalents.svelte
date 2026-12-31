<script lang="ts">
	import { evaluatePrerequisites, parseClassRules } from '#lib/characters/calculator.js';
	import { previewEntryEffects } from '#lib/characters/effects.js';
	import type {
		ClassOption,
		ClassRules,
		ComputedCharacterSheet,
		TechnickOption
	} from '#lib/characters/types.js';
	import type { ClassTalentTree } from '#lib/compendium/types.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as InputGroup from '#lib/components/ui/input-group/index.js';
	import * as ScrollArea from '#lib/components/ui/scroll-area/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import * as Tabs from '#lib/components/ui/tabs/index.js';
	import { Toggle } from '#lib/components/ui/toggle/index.js';
	import { cn } from '#lib/utils.js';
	import {
		ArrowDown01Icon,
		ArrowRight01Icon,
		LockKeyIcon,
		PlusSignIcon,
		Search01Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { onDestroy, untrack } from 'svelte';

	interface Props {
		step: 7 | 8;
		sheet: ComputedCharacterSheet;
		selectedClass: ClassOption | null;
		classesCatalog: ClassOption[];
		classRules: ClassRules;
		multiTakeTechnicks: Set<string>;
		deferredLoading: boolean;
		totalTechnicksCount: number;
		filteredCharacterTechnicks: TechnickOption[];
		filteredClassBonusTechnicks: TechnickOption[];
		bookNameById?: Record<string, string>;
		technickTab: 'character' | 'class_bonus';
		technickSearch: string;
		technickOnlyMet: boolean;
		onInspectTechnick: (techOrName: TechnickOption | string) => void;
		onAddTechnick: (name: string, pool: 'character' | 'class_bonus') => void;
		onRemoveTechnickAt: (index: number, pool: 'character' | 'class_bonus') => void;
		onSelectTalentTree: (
			classKey: { classId?: number | null; className?: string | null },
			treeName: string | null
		) => void;
		onToggleTalent: (
			classKey: { classId?: number | null; className?: string | null },
			treeName: string,
			talentName: string
		) => void;
		onJumpToStep?: (step: number) => void;
	}

	let {
		step,
		sheet,
		selectedClass,
		classesCatalog,
		classRules,
		multiTakeTechnicks,
		deferredLoading,
		totalTechnicksCount,
		filteredCharacterTechnicks,
		filteredClassBonusTechnicks,
		bookNameById = {},
		technickTab = $bindable<'character' | 'class_bonus'>('character'),
		technickSearch = $bindable(''),
		technickOnlyMet = $bindable(false),
		onInspectTechnick,
		onAddTechnick,
		onRemoveTechnickAt,
		onSelectTalentTree,
		onToggleTalent,
		onJumpToStep
	}: Props = $props();

	const TECHNICK_PAGE_STEP = 20;
	const SCROLL_LOAD_THRESHOLD = 0.95;
	const SCROLL_LOAD_DEBOUNCE_MS = 180;

	let visibleTechnickLimit = $state(TECHNICK_PAGE_STEP);
	let loadingMoreTechnicks = $state(false);
	let technickViewport = $state<HTMLElement | null>(null);
	let loadMoreTimer: ReturnType<typeof setTimeout> | null = null;

	let showSourceBadge = $derived(Object.keys(bookNameById).length > 1);
	let skillNames = $derived(sheet.skills.list.map((s) => s.name));
	let activeTechList = $derived(
		technickTab === 'class_bonus' && sheet.technicks.class_bonus_slots_total > 0
			? filteredClassBonusTechnicks
			: filteredCharacterTechnicks
	);
	let visibleTechnicks = $derived(activeTechList.slice(0, visibleTechnickLimit));

	function hasReachedLoadThreshold(el: HTMLElement): boolean {
		const maxScroll = el.scrollHeight - el.clientHeight;
		if (maxScroll <= 0) return true;
		return el.scrollTop / maxScroll >= SCROLL_LOAD_THRESHOLD;
	}

	function clearLoadMoreTimer() {
		if (loadMoreTimer) {
			clearTimeout(loadMoreTimer);
			loadMoreTimer = null;
		}
		loadingMoreTechnicks = false;
	}

	function loadMoreTechnicks() {
		clearLoadMoreTimer();
		visibleTechnickLimit = Math.min(
			activeTechList.length,
			visibleTechnickLimit + TECHNICK_PAGE_STEP
		);
	}

	function scheduleLoadMoreTechnicks() {
		if (visibleTechnickLimit >= activeTechList.length || loadMoreTimer !== null) return;
		loadingMoreTechnicks = true;
		loadMoreTimer = setTimeout(() => {
			loadMoreTimer = null;
			visibleTechnickLimit = Math.min(
				activeTechList.length,
				visibleTechnickLimit + TECHNICK_PAGE_STEP
			);
			loadingMoreTechnicks = false;
		}, SCROLL_LOAD_DEBOUNCE_MS);
	}

	$effect(() => {
		void technickSearch;
		void technickOnlyMet;
		void technickTab;
		clearLoadMoreTimer();
		visibleTechnickLimit = TECHNICK_PAGE_STEP;
		untrack(() => {
			if (technickViewport) {
				technickViewport.scrollTop = 0;
			}
		});
	});

	$effect(() => {
		const el = technickViewport;
		if (!el) return;
		const handleScroll = () => {
			if (visibleTechnickLimit >= activeTechList.length) return;
			if (hasReachedLoadThreshold(el)) {
				scheduleLoadMoreTechnicks();
			}
		};
		el.addEventListener('scroll', handleScroll, { passive: true });
		return () => el.removeEventListener('scroll', handleScroll);
	});

	$effect(() => {
		const el = technickViewport;
		const currentLimit = visibleTechnickLimit;
		const total = activeTechList.length;
		if (!el || currentLimit >= total || loadingMoreTechnicks) return;
		const rafId = requestAnimationFrame(() => {
			if (el.clientHeight > 0 && el.scrollHeight <= el.clientHeight + 4) {
				scheduleLoadMoreTechnicks();
			}
		});
		return () => cancelAnimationFrame(rafId);
	});

	onDestroy(clearLoadMoreTimer);

	const SKILLS_BUILDER_STEP = 6;

	function getSkillTechnickRedirect(
		techName: string,
		isTaken: boolean
	): { label: string; highlight: boolean } | null {
		const norm = techName
			.replace(/\s*\([^)]*\)\s*$/, '')
			.trim()
			.toLowerCase();
		if (norm === 'skill focus') {
			const openFocus = Math.max(0, sheet.skills.focus_slots_total - sheet.skills.focus_slots_used);
			if (isTaken && openFocus > 0) {
				return {
					label: `Assign Skill Focus in Skills (${openFocus} open)`,
					highlight: true
				};
			}
			return {
				label: isTaken ? 'Manage Skill Focus in Skills' : 'Go to Skills Step',
				highlight: false
			};
		}
		if (norm === 'skill training') {
			const openTrained = Math.max(0, sheet.skills.slots_remaining);
			if (isTaken && openTrained > 0) {
				return {
					label: `Train Skill in Skills (${openTrained} open)`,
					highlight: true
				};
			}
			return {
				label: isTaken ? 'Manage Trained Skills in Skills' : 'Go to Skills Step',
				highlight: false
			};
		}
		return null;
	}

	let hasSkillStepTechnick = $derived(
		sheet.technicks.all.some((t) => {
			const norm = t.trim().toLowerCase();
			return norm === 'skill focus' || norm === 'skill training';
		})
	);
	let openSkillTrainingSlots = $derived(Math.max(0, sheet.skills.slots_remaining));
	let openSkillFocusSlots = $derived(
		Math.max(0, sheet.skills.focus_slots_total - sheet.skills.focus_slots_used)
	);

	let expandedSharedTreesByClass = $state<Record<string, boolean>>({});

	function toggleSharedTreesForClass(sectionKey: string) {
		expandedSharedTreesByClass = {
			...expandedSharedTreesByClass,
			[sectionKey]: !expandedSharedTreesByClass[sectionKey]
		};
	}

	function findOtherOwnerClass(talentName: string, currentSectionIndex: number): string | null {
		const targetLow = talentName.trim().toLowerCase();
		if (!targetLow) return null;
		for (let i = 0; i < sheet.talents.by_class.length; i += 1) {
			if (i === currentSectionIndex) continue;
			const budget = sheet.talents.by_class[i];
			const assigned = budget.assigned_talents ?? [];
			if (assigned.some((t) => t.trim().toLowerCase() === targetLow)) {
				return budget.class_name ?? 'Another Class';
			}
		}
		return null;
	}

	let talentSectionsByClass = $derived.by(() => {
		if (!sheet.is_multiclass || sheet.classes.length <= 1) {
			const primaryBudget = sheet.talents.by_class[0] ?? null;
			const allTrees = classRules.talent_trees;
			return [
				{
					sectionIndex: 0,
					classId: sheet.classes[0]?.class_id ?? selectedClass?.id ?? null,
					className: selectedClass?.name ?? sheet.class_name ?? 'Class',
					level: sheet.level,
					slotsTotal: sheet.talents.slots_total,
					selectedCount: sheet.talents.selected.length,
					selectedTree:
						primaryBudget?.selected_talent_tree ?? sheet.classes[0]?.selected_talent_tree ?? null,
					usedTrees: primaryBudget?.used_talent_trees ?? [],
					assignedTalents: primaryBudget?.assigned_talents ?? sheet.talents.selected,
					classTrees: allTrees.filter((t) => !t.is_inherited),
					sharedTrees: allTrees.filter((t) => Boolean(t.is_inherited))
				}
			];
		}
		return sheet.classes.map((clsEntry, idx) => {
			const matched =
				classesCatalog.find((c) => c.id === clsEntry.class_id) ??
				classesCatalog.find((c) => c.name === clsEntry.class_name) ??
				null;
			const parsed = parseClassRules(matched);
			const budget = sheet.talents.by_class[idx] ?? null;
			const allTrees = parsed.talent_trees;
			return {
				sectionIndex: idx,
				classId: clsEntry.class_id,
				className: clsEntry.class_name ?? parsed.name ?? 'Class',
				level: clsEntry.level,
				slotsTotal: clsEntry.talent_slots,
				selectedCount: clsEntry.talents_selected,
				selectedTree: budget?.selected_talent_tree ?? clsEntry.selected_talent_tree ?? null,
				usedTrees: budget?.used_talent_trees ?? [],
				assignedTalents: budget?.assigned_talents ?? [],
				classTrees: allTrees.filter((t) => !t.is_inherited),
				sharedTrees: allTrees.filter((t) => Boolean(t.is_inherited))
			};
		});
	});
</script>

{#snippet talentTreePanel(
	section: (typeof talentSectionsByClass)[number],
	classKey: { classId?: number | null; className?: string | null },
	tree: ClassTalentTree
)}
	{@const isChosenTree =
		section.selectedTree != null && section.selectedTree.toLowerCase() === tree.name.toLowerCase()}
	{@const isLockedTree = section.selectedTree != null && !isChosenTree}
	{@const assignedLows = new Set(section.assignedTalents.map((t) => t.trim().toLowerCase()))}
	<div
		class={cn(
			'flex flex-col gap-2 rounded-xl border p-3 transition-opacity',
			isChosenTree
				? 'border-primary/70 bg-primary/5'
				: isLockedTree
					? 'border-border/60 bg-muted/10 opacity-75'
					: 'border-border bg-muted/20'
		)}
	>
		<div class="flex flex-wrap items-start justify-between gap-2">
			<div class="flex min-w-0 flex-col gap-0.5">
				<div class="flex flex-wrap items-center gap-1.5">
					<h3 class="font-serif text-sm font-bold text-foreground">
						{tree.name} Talent Tree
					</h3>
					{#if tree.is_inherited}
						<Badge variant="outline" class="h-4 px-1.5 text-[10px] text-muted-foreground">
							{tree.origin_class_name ? `Shared · ${tree.origin_class_name}` : 'Shared Base Tree'}
						</Badge>
					{:else if tree.is_supplemental && (tree.source_name || (tree.source_id && bookNameById[tree.source_id]))}
						<Badge variant="secondary" class="h-4 px-1.5 text-[10px]">
							{tree.source_name ?? (tree.source_id ? bookNameById[tree.source_id] : '')}
						</Badge>
					{/if}
					{#if isChosenTree}
						<Badge variant="default" class="h-4 px-1.5 text-[10px]">Active Tree</Badge>
					{:else if isLockedTree}
						<Badge variant="outline" class="h-4 gap-1 px-1.5 text-[10px]">
							<HugeiconsIcon icon={LockKeyIcon} strokeWidth={2} class="size-2.5" />
							Locked (1 tree/class)
						</Badge>
					{/if}
				</div>
				{#if tree.description}
					<p class="text-[11px] text-muted-foreground">{tree.description}</p>
				{/if}
			</div>
			<div class="shrink-0">
				{#if !section.selectedTree}
					<Button
						type="button"
						variant="outline"
						size="xs"
						onclick={() => onSelectTalentTree(classKey, tree.name)}
					>
						Choose Tree
					</Button>
				{:else if isLockedTree}
					<Button
						type="button"
						variant="outline"
						size="xs"
						onclick={() => onSelectTalentTree(classKey, tree.name)}
					>
						Switch to {tree.name}
					</Button>
				{/if}
			</div>
		</div>

		<div class="grid grid-cols-1 gap-2 sm:grid-cols-2">
			{#each tree.talents as talent (talent.name)}
				{@const isOwnedHere = assignedLows.has(talent.name.trim().toLowerCase())}
				{@const otherOwnerClass = isOwnedHere
					? null
					: findOtherOwnerClass(talent.name, section.sectionIndex)}
				{@const prereq = evaluatePrerequisites(talent.prerequisites, {
					level: sheet.level,
					finalAttributes: sheet.attributes,
					trainedSkills: sheet.skills.trained_skills,
					activeTechnicks: sheet.technicks.all,
					selectedTalents: sheet.talents.selected
				})}
				{@const previewEffects = previewEntryEffects({
					sourceType: 'talent',
					name: talent.name,
					description: talent.description,
					level: sheet.level,
					intMod: sheet.attribute_modifiers.int,
					knownSkillNames: skillNames
				})}
				<div
					class={cn(
						'flex flex-col justify-between gap-1.5 rounded-xl border p-2.5',
						isOwnedHere
							? 'border-primary bg-primary/10'
							: otherOwnerClass
								? 'border-border/60 bg-muted/25 opacity-80'
								: 'border-border bg-background'
					)}
				>
					<div class="flex flex-col gap-1">
						<div class="flex items-center justify-between gap-1.5">
							<span class="text-xs font-bold text-foreground">{talent.name}</span>
							{#if otherOwnerClass}
								<Badge variant="secondary" class="h-5 px-1.5 text-[10px]">
									Taken via {otherOwnerClass}
								</Badge>
							{:else}
								<Button
									type="button"
									variant={isOwnedHere ? 'default' : 'outline'}
									size="xs"
									disabled={!isOwnedHere && (isLockedTree || !prereq.met)}
									title={isLockedTree && !isOwnedHere
										? `Restricted to 1 talent tree per class (active: ${section.selectedTree})`
										: undefined}
									onclick={() => onToggleTalent(classKey, tree.name, talent.name)}
								>
									{isOwnedHere ? 'Remove' : 'Select'}
								</Button>
							{/if}
						</div>

						{#if previewEffects.length > 0}
							<div class="flex flex-wrap gap-1">
								{#each previewEffects as eff (eff.id)}
									<Badge
										variant={eff.active ? 'secondary' : 'outline'}
										class="h-auto max-w-full px-1.5 py-0.5 text-left font-mono text-[10px] leading-tight whitespace-normal"
										title={eff.condition ?? 'Applies automatically to character sheet'}
									>
										{eff.active ? eff.label : `Situational: ${eff.label}`}
									</Badge>
								{/each}
							</div>
						{/if}

						{#if (talent.prerequisites ?? []).length > 0}
							<div class="flex flex-wrap gap-1">
								{#each prereq.items as reqItem (reqItem.text)}
									<Badge
										variant={reqItem.met ? 'secondary' : 'outline'}
										class={cn(
											'h-4 px-1.5 text-[10px]',
											!reqItem.met && 'border-destructive/50 text-destructive'
										)}
									>
										{reqItem.met ? '✓' : '✗'}
										{reqItem.text}
									</Badge>
								{/each}
							</div>
						{/if}

						<p class="text-[11px] leading-snug text-muted-foreground">
							{talent.description}
						</p>
					</div>
				</div>
			{/each}
		</div>
	</div>
{/snippet}

{#if step === 7}
	<Card.Root class="builder-step-card-fill rounded-2xl border-border/80">
		<Card.Header class="shrink-0 pb-2">
			<div class="flex flex-wrap items-center justify-between gap-2">
				<Card.Title class="font-serif text-lg font-bold">Step 7: Select Technicks</Card.Title>
				<div class="flex flex-wrap items-center gap-1.5">
					<Badge
						variant={sheet.technicks.character_selected.length <=
						sheet.technicks.character_slots_total
							? 'default'
							: 'destructive'}
						class="font-mono"
					>
						Character: {sheet.technicks.character_selected.length} / {sheet.technicks
							.character_slots_total}
					</Badge>
					{#if sheet.technicks.class_bonus_slots_total > 0}
						<Badge
							variant={sheet.technicks.class_bonus_selected.length <=
							sheet.technicks.class_bonus_slots_total
								? 'secondary'
								: 'destructive'}
							class="font-mono"
						>
							Class Bonus: {sheet.technicks.class_bonus_selected.length} / {sheet.technicks
								.class_bonus_slots_total}
						</Badge>
					{/if}
				</div>
			</div>
			<Card.Description class="text-xs">
				Lv 1 begins with 1 character technick (humans gain +1 from Versatile), +1 character technick
				every odd level, and +1 class bonus technick every even level.
			</Card.Description>
		</Card.Header>

		<Card.Content class="flex min-h-0 flex-1 flex-col gap-3">
			<!-- Compact Starting & Selected Technicks Strip -->
			<div
				class="flex shrink-0 flex-col gap-2 rounded-xl border border-border bg-muted/25 p-2.5 text-xs"
			>
				<div class="flex flex-wrap items-center gap-1">
					<span class="font-bold text-muted-foreground">
						Starting ({sheet.class_summary ?? selectedClass?.name ?? 'Class'}):
					</span>
					{#each sheet.technicks.starting as st (st)}
						<button
							type="button"
							onclick={() => onInspectTechnick(st)}
							class="rounded-md border border-border bg-secondary px-1.5 py-0.5 text-[10px] font-medium text-secondary-foreground transition-opacity hover:opacity-85"
						>
							{st}
						</button>
					{/each}
				</div>

				<div class="flex flex-wrap items-center gap-1.5">
					<span class="font-bold text-foreground">
						Character ({sheet.technicks.character_selected.length}/{sheet.technicks
							.character_slots_total}):
					</span>
					{#if sheet.technicks.character_selected.length === 0}
						<span class="text-muted-foreground">None selected</span>
					{:else}
						{#each sheet.technicks.character_selected as ct, idx (`ct-${idx}-${ct}`)}
							<Badge
								variant="default"
								class="h-6 gap-1 px-2 text-[11px] sm:h-5 sm:px-1.5 sm:text-[10px]"
							>
								<button type="button" onclick={() => onInspectTechnick(ct)} class="hover:underline">
									{ct}
								</button>
								<button
									type="button"
									onclick={() => onRemoveTechnickAt(idx, 'character')}
									class="ml-0.5 rounded px-0.5 hover:bg-primary-foreground/20"
									aria-label={`Remove ${ct}`}
								>
									×
								</button>
							</Badge>
						{/each}
					{/if}
				</div>

				{#if sheet.technicks.class_bonus_slots_total > 0 || sheet.technicks.class_bonus_selected.length > 0}
					<div class="flex flex-wrap items-center gap-1.5">
						<span class="font-bold text-foreground">
							Class Bonus ({sheet.technicks.class_bonus_selected.length}/{sheet.technicks
								.class_bonus_slots_total}):
						</span>
						{#if sheet.technicks.class_bonus_selected.length === 0}
							<span class="text-muted-foreground">None selected</span>
						{:else}
							{#each sheet.technicks.class_bonus_selected as bt, idx (`bt-${idx}-${bt}`)}
								<Badge
									variant="secondary"
									class="h-6 gap-1 px-2 text-[11px] sm:h-5 sm:px-1.5 sm:text-[10px]"
								>
									<button
										type="button"
										onclick={() => onInspectTechnick(bt)}
										class="hover:underline"
									>
										{bt}
									</button>
									<button
										type="button"
										onclick={() => onRemoveTechnickAt(idx, 'class_bonus')}
										class="ml-0.5 rounded px-0.5 hover:bg-secondary-foreground/20"
										aria-label={`Remove ${bt}`}
									>
										×
									</button>
								</Badge>
							{/each}
						{/if}
					</div>
				{/if}
				{#if hasSkillStepTechnick && onJumpToStep}
					<div
						class="flex flex-wrap items-center justify-between gap-2 border-t border-border/60 pt-2"
					>
						<span class="text-[11px] text-muted-foreground">
							{#if openSkillTrainingSlots > 0 || openSkillFocusSlots > 0}
								Unassigned skill selections ready:
								<strong class="text-foreground">
									{[
										openSkillTrainingSlots > 0 ? `${openSkillTrainingSlots} trained` : '',
										openSkillFocusSlots > 0 ? `${openSkillFocusSlots} focus` : ''
									]
										.filter(Boolean)
										.join(', ')}
								</strong>
							{:else}
								Skill Training / Skill Focus selections are configured in Step 6 (Skills).
							{/if}
						</span>
						<Button
							type="button"
							variant={openSkillTrainingSlots > 0 || openSkillFocusSlots > 0
								? 'default'
								: 'outline'}
							size="xs"
							onclick={() => onJumpToStep(SKILLS_BUILDER_STEP)}
						>
							<span>Go to Skills Step</span>
							<HugeiconsIcon icon={ArrowRight01Icon} strokeWidth={2} data-icon="inline-end" />
						</Button>
					</div>
				{/if}
			</div>

			<!-- Technick Pool Tabs & Search -->
			<div
				class="flex shrink-0 flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between"
			>
				{#if sheet.technicks.class_bonus_slots_total > 0}
					<Tabs.Root
						class="w-full sm:w-auto"
						value={technickTab}
						onValueChange={(v) => {
							if (v === 'character' || v === 'class_bonus') technickTab = v;
						}}
					>
						<Tabs.List class="grid h-auto w-full grid-cols-2 sm:inline-flex sm:h-9 sm:w-fit">
							<Tabs.Trigger
								value="character"
								class="min-w-0 px-2 py-1.5 text-xs sm:px-3 sm:py-1 sm:text-sm"
							>
								<span class="truncate sm:hidden">Character (Any)</span>
								<span class="hidden sm:inline">Character Technicks (Any)</span>
							</Tabs.Trigger>
							<Tabs.Trigger
								value="class_bonus"
								class="min-w-0 px-2 py-1.5 text-xs sm:px-3 sm:py-1 sm:text-sm"
							>
								<span class="truncate sm:hidden">{selectedClass?.name ?? 'Class'} Bonus</span>
								<span class="hidden sm:inline">
									{selectedClass?.name ?? 'Class'} Bonus Technicks
								</span>
							</Tabs.Trigger>
						</Tabs.List>
					</Tabs.Root>
				{/if}

				<div
					class="flex w-full flex-col gap-2 sm:w-auto sm:flex-1 sm:flex-row sm:items-center sm:justify-end"
				>
					<InputGroup.Root class="w-full min-w-0 sm:max-w-xs sm:flex-1">
						<InputGroup.Addon align="inline-start">
							<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
						</InputGroup.Addon>
						<InputGroup.Input
							type="search"
							placeholder="Search technicks..."
							bind:value={technickSearch}
							aria-label="Search technicks"
						/>
					</InputGroup.Root>

					<Toggle
						variant="outline"
						size="sm"
						class="w-full shrink-0 justify-center sm:w-auto"
						pressed={technickOnlyMet}
						onPressedChange={(v) => (technickOnlyMet = v)}
					>
						<span>Prerequisites Met Only</span>
					</Toggle>
				</div>
			</div>

			{#if deferredLoading && totalTechnicksCount === 0}
				<div class="flex items-center justify-center gap-2 py-12 text-xs text-muted-foreground">
					<Spinner class="size-5 text-primary" />
					<span>Loading technicks catalog...</span>
				</div>
			{:else}
				<ScrollArea.Root
					bind:viewportRef={technickViewport}
					type="auto"
					orientation="vertical"
					class="builder-step-scroll-list"
				>
					<div class="grid grid-cols-1 gap-2.5 p-0.5 sm:grid-cols-2">
						{#each visibleTechnicks as tech (tech.id)}
							{@const prereq = evaluatePrerequisites(tech.prerequisites, {
								level: sheet.level,
								finalAttributes: sheet.attributes,
								trainedSkills: sheet.skills.trained_skills,
								activeTechnicks: sheet.technicks.all,
								selectedTalents: sheet.talents.selected
							})}
							{@const isAlreadyTaken = sheet.technicks.all.some(
								(t) => t.toLowerCase() === tech.name.toLowerCase()
							)}
							{@const canTakeMulti = multiTakeTechnicks.has(tech.name.toLowerCase())}
							{@const previewEffects = previewEntryEffects({
								sourceType: 'technick',
								name: tech.name,
								description: tech.description,
								special: tech.special,
								level: sheet.level,
								intMod: sheet.attribute_modifiers.int,
								knownSkillNames: skillNames
							})}
							{@const skillRedirect = onJumpToStep
								? getSkillTechnickRedirect(tech.name, isAlreadyTaken)
								: null}
							<div
								class={cn(
									'flex flex-col justify-between gap-2 rounded-xl border p-2.5',
									isAlreadyTaken ? 'border-primary bg-primary/10' : 'border-border bg-card'
								)}
							>
								<div class="flex flex-col gap-1">
									<div class="flex flex-wrap items-center justify-between gap-1.5">
										<button
											type="button"
											onclick={() => onInspectTechnick(tech)}
											class="min-w-0 text-left text-xs font-bold break-words text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
										>
											{tech.name}
										</button>
										<div class="flex shrink-0 items-center gap-1">
											{#if isAlreadyTaken}
												<Badge variant="default" class="h-4 px-1.5 text-[10px]">Active</Badge>
											{/if}
											<Button
												type="button"
												variant={isAlreadyTaken && !canTakeMulti ? 'secondary' : 'outline'}
												size="xs"
												disabled={!prereq.met || (isAlreadyTaken && !canTakeMulti)}
												onclick={() =>
													onAddTechnick(
														tech.name,
														technickTab === 'class_bonus' &&
															sheet.technicks.class_bonus_slots_total > 0
															? 'class_bonus'
															: 'character'
													)}
											>
												<HugeiconsIcon
													icon={PlusSignIcon}
													strokeWidth={2}
													data-icon="inline-start"
												/>
												<span>
													{isAlreadyTaken ? (canTakeMulti ? 'Take Again' : 'Selected') : 'Select'}
												</span>
											</Button>
										</div>
									</div>

									{#if showSourceBadge && bookNameById[tech.source_id]}
										<span
											class="block truncate font-mono text-[10px] text-muted-foreground"
											title={bookNameById[tech.source_id]}
										>
											{bookNameById[tech.source_id]}
										</span>
									{/if}

									{#if previewEffects.length > 0}
										<div class="flex flex-wrap gap-1">
											{#each previewEffects as eff (eff.id)}
												<Badge
													variant={eff.active ? 'default' : 'outline'}
													class="h-4 px-1.5 font-mono text-[10px]"
													title={eff.condition ?? 'Applies automatically to character sheet'}
												>
													{eff.active ? eff.label : `Situational: ${eff.label}`}
												</Badge>
											{/each}
										</div>
									{/if}

									{#if (tech.prerequisites ?? []).length > 0}
										<div class="flex flex-wrap gap-1">
											{#each prereq.items as reqItem (reqItem.text)}
												<Badge
													variant={reqItem.met ? 'secondary' : 'outline'}
													class={cn(
														'h-4 px-1.5 text-[10px]',
														!reqItem.met && 'border-destructive/50 text-destructive'
													)}
												>
													{reqItem.met ? '✓' : '✗'}
													{reqItem.text}
												</Badge>
											{/each}
										</div>
									{/if}

									{#if tech.description}
										<p class="text-[11px] leading-snug text-muted-foreground">
											{tech.description}
										</p>
									{/if}
									{#if tech.special}
										<p class="text-[10px] text-muted-foreground italic">
											Special: {tech.special}
										</p>
									{/if}
								</div>

								{#if skillRedirect && onJumpToStep}
									<div class="flex justify-end border-t border-border/50 pt-2">
										<Button
											type="button"
											variant={skillRedirect.highlight ? 'default' : 'outline'}
											size="xs"
											onclick={() => onJumpToStep(SKILLS_BUILDER_STEP)}
										>
											<span>{skillRedirect.label}</span>
											<HugeiconsIcon
												icon={ArrowRight01Icon}
												strokeWidth={2}
												data-icon="inline-end"
											/>
										</Button>
									</div>
								{/if}
							</div>
						{/each}
						{#if activeTechList.length > visibleTechnickLimit}
							<div
								class="col-span-full flex items-center justify-center gap-2 py-2.5 text-xs text-muted-foreground"
							>
								{#if loadingMoreTechnicks}
									<Spinner class="size-4 text-primary" />
									<span>Loading more technicks...</span>
								{:else}
									<span>
										Showing {visibleTechnicks.length} of {activeTechList.length} technicks
									</span>
									<Button type="button" variant="outline" size="xs" onclick={loadMoreTechnicks}>
										Load more
									</Button>
								{/if}
							</div>
						{/if}
					</div>
				</ScrollArea.Root>
			{/if}
		</Card.Content>
	</Card.Root>
{:else}
	<Card.Root class="builder-step-card-fill rounded-2xl border-border/80">
		<Card.Header class="shrink-0 pb-2">
			<div class="flex flex-wrap items-center justify-between gap-2">
				<Card.Title class="font-serif text-lg font-bold">
					Step 8: Select Class Talents ({sheet.class_summary ?? selectedClass?.name ?? 'Class'})
				</Card.Title>
				<div class="flex flex-wrap items-center gap-1.5">
					{#if sheet.is_multiclass}
						{#each sheet.talents.by_class as tc (`tb-${tc.class_id ?? tc.class_name}`)}
							<Badge
								variant={tc.selected_count <= tc.slots_total ? 'secondary' : 'destructive'}
								class="font-mono text-[10px]"
							>
								{tc.class_name}: {tc.selected_count}/{tc.slots_total}
							</Badge>
						{/each}
					{/if}
					<Badge
						variant={sheet.talents.selected.length <= sheet.talents.slots_total
							? 'default'
							: 'destructive'}
						class="font-mono"
					>
						Total: {sheet.talents.selected.length} / {sheet.talents.slots_total}
					</Badge>
				</div>
			</div>
			<Card.Description class="text-xs">
				Choose <strong>1 talent tree per class</strong>. At 1st level and every odd class level,
				select a talent from your chosen tree for which you meet the prerequisites.
			</Card.Description>
		</Card.Header>

		<Card.Content class="flex min-h-0 flex-1 flex-col">
			<ScrollArea.Root type="auto" orientation="vertical" class="builder-step-scroll-pane">
				<div class="flex flex-col gap-4 p-0.5">
					{#each talentSectionsByClass as section (section.className)}
						{@const classKey = { classId: section.classId, className: section.className }}
						{@const hasMultiTreeConflict = section.usedTrees.length > 1}
						<div class="flex flex-col gap-3">
							<div
								class="flex flex-wrap items-center justify-between gap-2 border-b border-border/70 pb-1.5"
							>
								<div class="flex flex-wrap items-center gap-2">
									<span class="font-serif text-sm font-bold text-foreground">
										{section.className} (Lv {section.level})
									</span>
									{#if section.selectedTree}
										<Badge variant="default" class="text-[10px]">
											Tree: {section.selectedTree}
										</Badge>
									{:else}
										<Badge variant="outline" class="text-[10px]">Choose 1 Talent Tree</Badge>
									{/if}
								</div>
								<div class="flex flex-wrap items-center gap-1.5">
									{#if section.selectedTree}
										<Button
											type="button"
											variant="ghost"
											size="xs"
											class="h-6 px-2 text-[11px]"
											onclick={() => onSelectTalentTree(classKey, null)}
										>
											Change Tree
										</Button>
									{/if}
									<Badge
										variant={section.selectedCount <= section.slotsTotal
											? 'outline'
											: 'destructive'}
										class="font-mono text-[10px]"
									>
										{section.selectedCount} / {section.slotsTotal} Talents
									</Badge>
								</div>
							</div>

							{#if hasMultiTreeConflict}
								<div
									class="rounded-lg border border-destructive/40 bg-destructive/10 px-3 py-2 text-xs text-destructive"
								>
									Multiple {section.className} talent trees currently have selected talents ({section.usedTrees.join(
										', '
									)}). Choose one tree below to resolve this conflict.
								</div>
							{/if}

							{#each section.classTrees as tree (`${section.className}-${tree.name}`)}
								{@render talentTreePanel(section, classKey, tree)}
							{/each}

							{#if section.sharedTrees.length > 0}
								{@const sharedSectionKey = `${section.classId ?? section.className}-${section.sectionIndex}`}
								{@const activeIsShared =
									section.selectedTree != null &&
									section.sharedTrees.some(
										(t) => t.name.toLowerCase() === section.selectedTree?.toLowerCase()
									)}
								{@const sharedExpanded =
									activeIsShared || Boolean(expandedSharedTreesByClass[sharedSectionKey])}
								<div
									class="flex flex-col gap-2.5 rounded-xl border border-dashed border-border/80 bg-muted/15 p-2.5"
								>
									<button
										type="button"
										onclick={() => toggleSharedTreesForClass(sharedSectionKey)}
										class="flex w-full flex-wrap items-center justify-between gap-2 text-left"
									>
										<div class="flex min-w-0 flex-col gap-0.5">
											<span class="flex items-center gap-1.5 text-xs font-semibold text-foreground">
												<HugeiconsIcon
													icon={sharedExpanded ? ArrowDown01Icon : ArrowRight01Icon}
													strokeWidth={2}
													class="size-3.5 text-muted-foreground"
												/>
												<span>
													Shared Base Trees ({section.sharedTrees.length}):
													{section.sharedTrees.map((t) => t.name).join(', ')}
												</span>
											</span>
											<span class="pl-5 text-[11px] text-muted-foreground">
												Per rulebook, {section.className} may optionally pick one of these base-class
												trees instead of a {section.className} tree.
											</span>
										</div>
										<Badge variant="outline" class="h-5 px-2 text-[10px]">
											{sharedExpanded ? 'Hide' : 'Show'}
										</Badge>
									</button>

									{#if sharedExpanded}
										<div class="flex flex-col gap-2.5 pt-1">
											{#each section.sharedTrees as tree (`${section.className}-shared-${tree.name}`)}
												{@render talentTreePanel(section, classKey, tree)}
											{/each}
										</div>
									{/if}
								</div>
							{/if}
						</div>
					{/each}
				</div>
			</ScrollArea.Root>
		</Card.Content>
	</Card.Root>
{/if}
