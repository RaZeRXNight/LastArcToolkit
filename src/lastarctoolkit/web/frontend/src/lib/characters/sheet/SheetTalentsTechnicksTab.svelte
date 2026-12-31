<script lang="ts">
	import { evaluatePrerequisites, parseClassRules } from '#lib/characters/calculator.js';
	import {
		detectMpCostFromText,
		detectUsageRuleFromText,
		resolveUnlockedClassFeatures,
		type DetectedUsageRule
	} from '#lib/characters/features.js';
	import type {
		CharacterEffect,
		CharacterFeatureUseState,
		ClassOption,
		ComputedCharacterSheet,
		FeatureUseReset,
		RaceOption
	} from '#lib/characters/types.js';
	import type { ClassTalentTree } from '#lib/compendium/types.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as InputGroup from '#lib/components/ui/input-group/index.js';
	import * as ScrollArea from '#lib/components/ui/scroll-area/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import { cn } from '#lib/utils.js';
	import {
		ArrowDown01Icon,
		ArrowRight01Icon,
		LockKeyIcon,
		Moon02Icon,
		PinIcon,
		PlusSignIcon,
		RefreshIcon,
		Search01Icon,
		SparklesIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

	export interface ResolvedTalentItem {
		name: string;
		treeName: string;
		description?: string;
		prerequisites?: string[];
	}

	export interface ResolvedTechnickItem {
		name: string;
		count: number;
		isStarting: boolean;
		description: string;
		special: string;
	}

	type FeatureFilterChip =
		'all' | 'trackable' | 'class_features' | 'talents' | 'technicks' | 'racial_traits';

	interface Props {
		sheet: ComputedCharacterSheet;
		classesCatalog: ClassOption[];
		selectedClass: ClassOption | null;
		resolvedTalents: ResolvedTalentItem[];
		resolvedTechnicks: ResolvedTechnickItem[];
		selectedRace: RaceOption | null;
		effectsBySource: Record<string, CharacterEffect[]>;
		canEdit: boolean;
		onInspectTechnick: (tech: ResolvedTechnickItem) => void;
		onToggleSituationalEffect: (effectId: string) => void;
		onSelectTalentTree?: (
			classKey: { classId?: number | null; className?: string | null },
			treeName: string | null
		) => void;
		onToggleTalent?: (
			classKey: { classId?: number | null; className?: string | null },
			treeName: string,
			talentName: string
		) => void;
		onSetFeatureUse?: (featureId: string, next: CharacterFeatureUseState | null) => void;
		onResetFeatureUses?: (scope: 'encounter' | 'day') => void;
		onTogglePinFeature?: (featureId: string) => void;
		onSpendMp?: (label: string, mpCost: number) => void;
	}

	let {
		sheet,
		classesCatalog,
		selectedClass,
		resolvedTalents,
		resolvedTechnicks,
		selectedRace,
		effectsBySource,
		canEdit,
		onInspectTechnick,
		onToggleSituationalEffect,
		onSelectTalentTree,
		onToggleTalent,
		onSetFeatureUse,
		onResetFeatureUses,
		onTogglePinFeature,
		onSpendMp
	}: Props = $props();

	let manageTalentsOpen = $state(false);
	let searchQuery = $state('');
	let activeFilter = $state<FeatureFilterChip>('all');

	let featureUsesMap = $derived(sheet.play_state.feature_uses ?? {});
	let pinnedSet = $derived(new Set(sheet.play_state.pinned_features ?? []));

	let unlockedClassFeatures = $derived(
		resolveUnlockedClassFeatures(sheet, classesCatalog, selectedClass)
	);

	function getEffectiveUsage(
		featureId: string,
		detected: DetectedUsageRule | null
	): CharacterFeatureUseState | null {
		const saved = featureUsesMap[featureId];
		if (saved) return saved;
		if (detected) {
			return { used: 0, max: detected.max, reset: detected.reset };
		}
		return null;
	}

	function isFeatureTrackable(
		featureId: string,
		detected: DetectedUsageRule | null,
		mpCost: number | null
	): boolean {
		return Boolean(
			featureUsesMap[featureId] || detected || mpCost != null || pinnedSet.has(featureId)
		);
	}

	function matchesSearch(name: string, extraText: string): boolean {
		const q = searchQuery.trim().toLowerCase();
		if (!q) return true;
		return `${name} ${extraText}`.toLowerCase().includes(q);
	}

	let visibleClassFeatures = $derived.by(() => {
		if (
			activeFilter !== 'all' &&
			activeFilter !== 'class_features' &&
			activeFilter !== 'trackable'
		) {
			return [];
		}
		return unlockedClassFeatures.filter((cf) => {
			if (activeFilter === 'trackable' && !isFeatureTrackable(cf.id, cf.detectedUses, cf.mpCost)) {
				return false;
			}
			return matchesSearch(cf.name, `${cf.className} ${cf.description}`);
		});
	});

	let visibleTalents = $derived.by(() => {
		if (activeFilter !== 'all' && activeFilter !== 'talents' && activeFilter !== 'trackable') {
			return [];
		}
		return resolvedTalents.filter((tal) => {
			const id = `talent:${tal.name.trim().toLowerCase()}`;
			const detected = detectUsageRuleFromText(tal.description);
			const mpCost = detectMpCostFromText(tal.description);
			if (activeFilter === 'trackable' && !isFeatureTrackable(id, detected, mpCost)) {
				return false;
			}
			return matchesSearch(tal.name, `${tal.treeName} ${tal.description ?? ''}`);
		});
	});

	let visibleTechnicks = $derived.by(() => {
		if (activeFilter !== 'all' && activeFilter !== 'technicks' && activeFilter !== 'trackable') {
			return [];
		}
		return resolvedTechnicks.filter((tech) => {
			const id = `technick:${tech.name.trim().toLowerCase()}`;
			const combined = `${tech.description} ${tech.special}`;
			const detected = detectUsageRuleFromText(combined);
			const mpCost = detectMpCostFromText(combined);
			if (activeFilter === 'trackable' && !isFeatureTrackable(id, detected, mpCost)) {
				return false;
			}
			return matchesSearch(tech.name, combined);
		});
	});

	let visibleRacialTraits = $derived.by(() => {
		if (
			activeFilter !== 'all' &&
			activeFilter !== 'racial_traits' &&
			activeFilter !== 'trackable'
		) {
			return [];
		}
		return (selectedRace?.traits ?? []).filter((trait) => {
			const id = `racial:${trait.name.trim().toLowerCase()}`;
			const detected = detectUsageRuleFromText(trait.description);
			const mpCost = detectMpCostFromText(trait.description);
			if (activeFilter === 'trackable' && !isFeatureTrackable(id, detected, mpCost)) {
				return false;
			}
			return matchesSearch(trait.name, trait.description ?? '');
		});
	});

	let hasSpentEncounterUses = $derived(
		Object.values(featureUsesMap).some((u) => u.reset === 'encounter' && u.used > 0)
	);
	let hasSpentDayUses = $derived(
		Object.values(featureUsesMap).some(
			(u) => (u.reset === 'day' || u.reset === 'encounter') && u.used > 0
		)
	);

	function togglePip(featureId: string, usage: CharacterFeatureUseState, pipIndex: number) {
		if (!canEdit || !onSetFeatureUse) return;
		const nextUsed = pipIndex < usage.used ? pipIndex : pipIndex + 1;
		onSetFeatureUse(featureId, {
			...usage,
			used: Math.min(usage.max, Math.max(0, nextUsed))
		});
	}

	function adjustTrackerMax(featureId: string, usage: CharacterFeatureUseState, delta: number) {
		if (!canEdit || !onSetFeatureUse) return;
		const nextMax = Math.min(12, Math.max(1, usage.max + delta));
		onSetFeatureUse(featureId, {
			...usage,
			max: nextMax,
			used: Math.min(nextMax, usage.used)
		});
	}

	function cycleResetMode(featureId: string, usage: CharacterFeatureUseState) {
		if (!canEdit || !onSetFeatureUse) return;
		const order: FeatureUseReset[] = ['encounter', 'day', 'custom'];
		const nextReset = order[(order.indexOf(usage.reset) + 1) % order.length];
		onSetFeatureUse(featureId, { ...usage, reset: nextReset });
	}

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
			const matched =
				(sheet.classes[0]?.class_id != null
					? classesCatalog.find((c) => c.id === sheet.classes[0].class_id)
					: undefined) ??
				(sheet.classes[0]?.class_name
					? classesCatalog.find((c) => c.name === sheet.classes[0].class_name)
					: undefined) ??
				selectedClass;
			const parsed = parseClassRules(matched);
			const allTrees = parsed.talent_trees;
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

	let hasAnyMultiTreeConflict = $derived(
		talentSectionsByClass.some((section) => section.usedTrees.length > 1)
	);

	const filterChips: { id: FeatureFilterChip; label: string }[] = [
		{ id: 'all', label: 'All' },
		{ id: 'trackable', label: 'Active / Trackable' },
		{ id: 'class_features', label: 'Class Features' },
		{ id: 'talents', label: 'Talents' },
		{ id: 'technicks', label: 'Technicks' },
		{ id: 'racial_traits', label: 'Racial Traits' }
	];
</script>

{#snippet sheetTalentTreeCard(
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
			'flex flex-col gap-2 rounded-lg border p-2.5 transition-opacity',
			isChosenTree
				? 'border-primary/70 bg-primary/5'
				: isLockedTree
					? 'border-border/60 bg-background/40 opacity-75'
					: 'border-border bg-background/80'
		)}
	>
		<div class="flex flex-wrap items-center justify-between gap-2">
			<div class="flex flex-wrap items-center gap-1.5">
				<span class="text-xs font-bold text-foreground">{tree.name} Tree</span>
				{#if tree.is_inherited}
					<Badge variant="outline" class="h-4 px-1.5 text-[10px] text-muted-foreground">
						{tree.origin_class_name ? `Shared · ${tree.origin_class_name}` : 'Shared Base Tree'}
					</Badge>
				{:else if tree.is_supplemental && tree.source_name}
					<Badge variant="secondary" class="h-4 px-1.5 text-[10px]">
						{tree.source_name}
					</Badge>
				{/if}
				{#if isLockedTree}
					<Badge variant="outline" class="h-4 gap-1 px-1.5 text-[10px]">
						<HugeiconsIcon icon={LockKeyIcon} strokeWidth={2} class="size-2.5" />
						Locked
					</Badge>
				{/if}
			</div>
			{#if !section.selectedTree}
				<Button
					type="button"
					variant="outline"
					size="xs"
					onclick={() => onSelectTalentTree?.(classKey, tree.name)}
				>
					Choose Tree
				</Button>
			{:else if isLockedTree}
				<Button
					type="button"
					variant="outline"
					size="xs"
					onclick={() => onSelectTalentTree?.(classKey, tree.name)}
				>
					Switch to {tree.name}
				</Button>
			{/if}
		</div>

		<div class="grid grid-cols-1 gap-1.5 sm:grid-cols-2">
			{#each tree.talents as tal (tal.name)}
				{@const isOwnedHere = assignedLows.has(tal.name.trim().toLowerCase())}
				{@const otherOwnerClass = isOwnedHere
					? null
					: findOtherOwnerClass(tal.name, section.sectionIndex)}
				{@const prereq = evaluatePrerequisites(tal.prerequisites, {
					level: sheet.level,
					finalAttributes: sheet.attributes,
					trainedSkills: sheet.skills.trained_skills,
					activeTechnicks: sheet.technicks.all,
					selectedTalents: sheet.talents.selected
				})}
				<div
					class={cn(
						'flex flex-col gap-1 rounded-lg border p-2',
						isOwnedHere
							? 'border-primary bg-primary/10'
							: otherOwnerClass
								? 'border-border/60 bg-muted/25 opacity-80'
								: 'border-border/70 bg-background'
					)}
				>
					<div class="flex items-center justify-between gap-1.5">
						<span class="text-xs font-semibold text-foreground">{tal.name}</span>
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
								onclick={() => onToggleTalent?.(classKey, tree.name, tal.name)}
							>
								{isOwnedHere ? 'Remove' : 'Select'}
							</Button>
						{/if}
					</div>
					{#if (tal.prerequisites ?? []).length > 0}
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
					{#if tal.description}
						<p class="text-[11px] leading-snug text-muted-foreground">
							{tal.description}
						</p>
					{/if}
				</div>
			{/each}
		</div>
	</div>
{/snippet}

{#snippet featureTrackerControls(
	featureId: string,
	featureName: string,
	detectedUses: DetectedUsageRule | null,
	mpCost: number | null
)}
	{@const usage = getEffectiveUsage(featureId, detectedUses)}
	{@const isPinned = pinnedSet.has(featureId)}
	{@const hasCustomEntry = Boolean(featureUsesMap[featureId])}
	<div class="flex flex-wrap items-center justify-between gap-1.5 border-t border-border/50 pt-2">
		<div class="flex flex-wrap items-center gap-1.5">
			{#if usage}
				<div class="inline-flex items-center gap-1">
					{#each Array.from({ length: usage.max }, (_, idx) => idx) as pipIdx (pipIdx)}
						{@const isSpent = pipIdx < usage.used}
						<button
							type="button"
							disabled={!canEdit || !onSetFeatureUse}
							onclick={() => togglePip(featureId, usage, pipIdx)}
							aria-label={`${featureName} use ${pipIdx + 1} (${isSpent ? 'spent' : 'available'})`}
							title={isSpent ? 'Click to restore use' : 'Click to mark use spent'}
							class={cn(
								'size-4 rounded-full border transition-colors',
								isSpent
									? 'border-muted-foreground/40 bg-muted-foreground/25'
									: 'border-primary bg-primary shadow-2xs',
								canEdit && onSetFeatureUse && 'hover:opacity-80'
							)}
						></button>
					{/each}
					<span class="ms-1 font-mono text-[10px] font-semibold text-muted-foreground tabular-nums">
						{usage.max - usage.used}/{usage.max}
					</span>
				</div>

				{#if canEdit && onSetFeatureUse}
					<button
						type="button"
						onclick={() => cycleResetMode(featureId, usage)}
						title="Click to cycle rest reset period (Encounter / Day / Custom)"
						class="rounded-md border border-border/70 bg-background px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground capitalize hover:border-primary hover:text-foreground"
					>
						/{usage.reset}
					</button>
					<div class="inline-flex items-center gap-0.5">
						<button
							type="button"
							disabled={usage.max <= 1}
							onclick={() => adjustTrackerMax(featureId, usage, -1)}
							title="Decrease max uses"
							class="flex size-4 items-center justify-center rounded border border-border/70 bg-background font-mono text-[10px] hover:border-primary disabled:opacity-40"
						>
							-
						</button>
						<button
							type="button"
							disabled={usage.max >= 12}
							onclick={() => adjustTrackerMax(featureId, usage, 1)}
							title="Increase max uses"
							class="flex size-4 items-center justify-center rounded border border-border/70 bg-background font-mono text-[10px] hover:border-primary disabled:opacity-40"
						>
							+
						</button>
					</div>
					{#if hasCustomEntry && !detectedUses}
						<button
							type="button"
							onclick={() => onSetFeatureUse(featureId, null)}
							class="text-[10px] text-muted-foreground hover:text-destructive"
							title="Remove custom use tracker"
						>
							Clear
						</button>
					{:else if hasCustomEntry && detectedUses && (usage.max !== detectedUses.max || usage.reset !== detectedUses.reset)}
						<button
							type="button"
							onclick={() =>
								onSetFeatureUse(featureId, {
									used: Math.min(detectedUses.max, usage.used),
									max: detectedUses.max,
									reset: detectedUses.reset
								})}
							class="text-[10px] text-muted-foreground hover:text-primary"
							title={`Reset tracker to rulebook default (${detectedUses.max}/${detectedUses.reset})`}
						>
							Reset
						</button>
					{/if}
				{:else}
					<Badge variant="outline" class="h-4 px-1.5 text-[9px] capitalize">
						/{usage.reset}
					</Badge>
				{/if}
			{:else if canEdit && onSetFeatureUse}
				<button
					type="button"
					onclick={() => onSetFeatureUse(featureId, { used: 0, max: 1, reset: 'encounter' })}
					class="inline-flex items-center gap-1 rounded-md border border-dashed border-border px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground transition-colors hover:border-primary hover:text-foreground"
				>
					<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} class="size-2.5" />
					<span>Track Uses</span>
				</button>
			{/if}
		</div>

		<div class="flex items-center gap-1">
			{#if mpCost != null && canEdit && onSpendMp}
				<Button
					type="button"
					variant="outline"
					size="xs"
					disabled={sheet.play_state.mp_current < mpCost}
					onclick={() => onSpendMp(featureName, mpCost)}
					title={sheet.play_state.mp_current >= mpCost
						? `Spend ${mpCost} MP to activate ${featureName}`
						: `Requires ${mpCost} MP (have ${sheet.play_state.mp_current} MP)`}
					class="h-6 px-2 font-mono text-[10px] text-teal-700 dark:text-teal-400"
				>
					<HugeiconsIcon icon={SparklesIcon} strokeWidth={2} class="size-3" />
					<span>-{mpCost} MP</span>
				</Button>
			{/if}
			{#if canEdit && onTogglePinFeature}
				<Button
					type="button"
					variant={isPinned ? 'secondary' : 'ghost'}
					size="xs"
					onclick={() => onTogglePinFeature(featureId)}
					title={isPinned ? 'Unpin from Combat tab' : 'Pin to Combat tab for quick access'}
					class="h-6 px-2 text-[10px]"
				>
					<HugeiconsIcon icon={PinIcon} strokeWidth={2} class="size-3" />
					<span>{isPinned ? 'Pinned' : 'Pin'}</span>
				</Button>
			{/if}
		</div>
	</div>
{/snippet}

<Card.Root
	class="flex min-w-0 flex-col gap-0 overflow-hidden rounded-xl border-border/80 py-0 lg:h-full lg:min-h-0"
>
	<Card.Header class="shrink-0 border-b border-border/70 bg-card/90 px-4 py-3.5 sm:px-5">
		<div class="flex flex-wrap items-start justify-between gap-2">
			<div class="flex flex-col gap-0.5">
				<Card.Title class="font-serif text-xl font-bold">
					Features, Talents &amp; Technicks
				</Card.Title>
				<Card.Description class="text-xs">
					{unlockedClassFeatures.length} Class Features · {resolvedTalents.length} Talents · {resolvedTechnicks.length}
					Technicks · {(selectedRace?.traits ?? []).length} Racial Traits
				</Card.Description>
			</div>

			{#if canEdit && onResetFeatureUses}
				<div class="flex flex-wrap items-center gap-1.5">
					<Button
						type="button"
						variant="outline"
						size="xs"
						disabled={!hasSpentEncounterUses}
						onclick={() => onResetFeatureUses('encounter')}
						title="Restore all per-encounter feature trackers"
					>
						<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
						<span>Reset Encounter</span>
					</Button>
					<Button
						type="button"
						variant="outline"
						size="xs"
						disabled={!hasSpentDayUses}
						onclick={() => onResetFeatureUses('day')}
						title="Restore all per-encounter and per-day feature trackers"
					>
						<HugeiconsIcon icon={Moon02Icon} strokeWidth={2} data-icon="inline-start" />
						<span>Long Rest Uses</span>
					</Button>
				</div>
			{/if}
		</div>

		<!-- Quick Search & Filter Chips -->
		<div class="mt-3 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
			<div class="flex flex-wrap items-center gap-1">
				{#each filterChips as chip (chip.id)}
					<button
						type="button"
						onclick={() => (activeFilter = chip.id)}
						class={cn(
							'rounded-full border px-2.5 py-1 text-[11px] font-semibold transition-colors',
							activeFilter === chip.id
								? 'border-primary bg-primary text-primary-foreground'
								: 'border-border bg-background text-muted-foreground hover:border-primary/50 hover:text-foreground'
						)}
					>
						{chip.label}
					</button>
				{/each}
			</div>

			<InputGroup.Root class="w-full sm:max-w-xs">
				<InputGroup.Addon align="inline-start">
					<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
				</InputGroup.Addon>
				<InputGroup.Input
					type="search"
					placeholder="Search features, talents, technicks..."
					bind:value={searchQuery}
				/>
			</InputGroup.Root>
		</div>
	</Card.Header>

	<Card.Content class="flex min-h-0 flex-1 flex-col overflow-hidden p-0">
		<ScrollArea.Root orientation="vertical" class="min-h-0 flex-1 overflow-hidden">
			<div class="flex flex-col gap-5 p-4 sm:p-5">
				<!-- Class Features (Unlocked from Level Perks & Advanced Classes) -->
				{#if activeFilter === 'all' || activeFilter === 'class_features' || (activeFilter === 'trackable' && visibleClassFeatures.length > 0)}
					<div class="flex flex-col gap-2.5">
						<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
							Class Features ({visibleClassFeatures.length})
						</span>
						{#if visibleClassFeatures.length === 0}
							<p class="text-xs text-muted-foreground">
								{unlockedClassFeatures.length === 0
									? 'No distinct class features unlocked at current class levels.'
									: 'No class features match your active filter.'}
							</p>
						{:else}
							<div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
								{#each visibleClassFeatures as cf (cf.id)}
									<div
										class="flex min-w-0 flex-col justify-between gap-2 rounded-xl border border-border/80 bg-muted/20 p-3.5"
									>
										<div class="flex flex-col gap-1.5">
											<div class="flex flex-wrap items-start justify-between gap-2">
												<span class="min-w-0 flex-1 text-sm font-bold break-words text-foreground">
													{cf.name}
													{#if cf.currentRank != null}
														<span class="font-mono text-xs text-primary">Rank {cf.currentRank}</span
														>
													{/if}
												</span>
												<div class="flex shrink-0 items-center gap-1">
													<Badge
														variant={cf.classTier === 'advanced' ? 'default' : 'secondary'}
														class="text-[10px]"
													>
														{cf.className} · Lv {cf.unlockedAtLevel}
													</Badge>
												</div>
											</div>
											{#if cf.description}
												<p class="text-xs leading-relaxed break-words text-muted-foreground">
													{cf.description}
												</p>
											{/if}
										</div>
										{@render featureTrackerControls(cf.id, cf.name, cf.detectedUses, cf.mpCost)}
									</div>
								{/each}
							</div>
						{/if}
					</div>
					<Separator />
				{/if}

				<!-- Class Talents -->
				{#if activeFilter === 'all' || activeFilter === 'talents' || (activeFilter === 'trackable' && visibleTalents.length > 0)}
					<div class="flex flex-col gap-2.5">
						<div class="flex flex-wrap items-center justify-between gap-2">
							<div class="flex flex-wrap items-center gap-2">
								<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
									Selected Class Talents ({resolvedTalents.length} / {sheet.talents.slots_total})
								</span>
								{#each talentSectionsByClass as sec (`sec-badge-${sec.classId ?? sec.className}`)}
									<Badge variant={sec.selectedTree ? 'secondary' : 'outline'} class="text-[10px]">
										{sec.className}: {sec.selectedTree
											? `${sec.selectedTree} Tree`
											: 'No Tree Chosen'}
									</Badge>
								{/each}
							</div>
							{#if canEdit && onToggleTalent && onSelectTalentTree}
								<Button
									type="button"
									variant={manageTalentsOpen ? 'secondary' : 'outline'}
									size="xs"
									onclick={() => (manageTalentsOpen = !manageTalentsOpen)}
								>
									{manageTalentsOpen ? 'Done Managing' : 'Manage Talents'}
								</Button>
							{/if}
						</div>

						{#if hasAnyMultiTreeConflict}
							<div
								class="rounded-lg border border-destructive/40 bg-destructive/10 px-3 py-2 text-xs text-destructive"
							>
								This character currently has talents from multiple talent trees in the same class.
								Each class is restricted to 1 talent tree — open <strong>Manage Talents</strong> to choose
								a single tree per class.
							</div>
						{/if}

						{#if manageTalentsOpen && canEdit && onToggleTalent && onSelectTalentTree}
							<div
								class="flex flex-col gap-3 rounded-xl border border-primary/30 bg-muted/20 p-3.5"
							>
								<p class="text-[11px] text-muted-foreground">
									Each class is restricted to <strong>1 talent tree</strong>. Switching trees clears
									talents previously selected from another tree in that class.
								</p>
								{#each talentSectionsByClass as section (`manage-${section.classId ?? section.className}`)}
									{@const classKey = { classId: section.classId, className: section.className }}
									<div class="flex flex-col gap-2.5">
										<div
											class="flex flex-wrap items-center justify-between gap-2 border-b border-border/70 pb-1"
										>
											<div class="flex flex-wrap items-center gap-1.5">
												<span class="font-serif text-sm font-bold text-foreground">
													{section.className} (Lv {section.level})
												</span>
												{#if section.selectedTree}
													<Badge variant="default" class="text-[10px]">
														Active: {section.selectedTree}
													</Badge>
												{/if}
											</div>
											<div class="flex items-center gap-1.5">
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
													{section.selectedCount} / {section.slotsTotal}
												</Badge>
											</div>
										</div>

										{#each section.classTrees as tree (`sheet-tree-${section.className}-${tree.name}`)}
											{@render sheetTalentTreeCard(section, classKey, tree)}
										{/each}

										{#if section.sharedTrees.length > 0}
											{@const sharedSectionKey = `sheet-${section.classId ?? section.className}-${section.sectionIndex}`}
											{@const activeIsShared =
												section.selectedTree != null &&
												section.sharedTrees.some(
													(t) => t.name.toLowerCase() === section.selectedTree?.toLowerCase()
												)}
											{@const sharedExpanded =
												activeIsShared || Boolean(expandedSharedTreesByClass[sharedSectionKey])}
											<div
												class="flex flex-col gap-2 rounded-lg border border-dashed border-border/80 bg-muted/15 p-2"
											>
												<button
													type="button"
													onclick={() => toggleSharedTreesForClass(sharedSectionKey)}
													class="flex w-full flex-wrap items-center justify-between gap-2 text-left"
												>
													<span
														class="flex items-center gap-1.5 text-xs font-semibold text-foreground"
													>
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
													<Badge variant="outline" class="h-5 px-2 text-[10px]">
														{sharedExpanded ? 'Hide' : 'Show'}
													</Badge>
												</button>
												{#if sharedExpanded}
													<div class="flex flex-col gap-2 pt-1">
														{#each section.sharedTrees as tree (`sheet-shared-${section.className}-${tree.name}`)}
															{@render sheetTalentTreeCard(section, classKey, tree)}
														{/each}
													</div>
												{/if}
											</div>
										{/if}
									</div>
								{/each}
							</div>
						{/if}

						{#if visibleTalents.length === 0}
							<p class="text-xs text-muted-foreground">
								{resolvedTalents.length === 0
									? 'No class talents selected.'
									: 'No talents match your active filter.'}
							</p>
						{:else}
							<div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
								{#each visibleTalents as tal (tal.name)}
									{@const talId = `talent:${tal.name.trim().toLowerCase()}`}
									{@const talEffects = effectsBySource[talId] ?? []}
									{@const detected = detectUsageRuleFromText(tal.description)}
									{@const mpCost = detectMpCostFromText(tal.description)}
									<div
										class="flex min-w-0 flex-col justify-between gap-2 rounded-xl border border-border/80 bg-muted/20 p-3.5"
									>
										<div class="flex flex-col gap-1.5">
											<div class="flex flex-wrap items-start justify-between gap-2">
												<span class="min-w-0 flex-1 text-sm font-bold break-words text-foreground">
													{tal.name}
												</span>
												<Badge variant="secondary" class="shrink-0 text-[10px]">
													{tal.treeName} Tree
												</Badge>
											</div>
											{#if talEffects.length > 0}
												<div class="flex flex-wrap items-center gap-1 pt-0.5">
													{#each talEffects as eff (eff.id)}
														{#if eff.toggleable && canEdit}
															<button
																type="button"
																onclick={() => onToggleSituationalEffect(eff.id)}
																title={`Click to ${eff.active ? 'deactivate' : 'activate'} situational effect`}
																class={cn(
																	'inline-flex h-5 items-center rounded-full border px-2 font-mono text-[10px] font-semibold transition-colors',
																	eff.active
																		? 'border-primary bg-primary text-primary-foreground'
																		: 'border-border bg-background text-muted-foreground hover:border-primary/60 hover:text-foreground'
																)}
															>
																{eff.active ? `Active: ${eff.label}` : `Toggle: ${eff.label}`}
															</button>
														{:else}
															<Badge
																variant={eff.active ? 'default' : 'outline'}
																class="h-5 px-2 font-mono text-[10px]"
																title={eff.condition ?? 'Applied to character sheet'}
															>
																{eff.active ? eff.label : `Situational: ${eff.label}`}
															</Badge>
														{/if}
													{/each}
												</div>
											{/if}
											{#if tal.description}
												<p class="text-xs leading-relaxed break-words text-muted-foreground">
													{tal.description}
												</p>
											{/if}
										</div>
										{@render featureTrackerControls(talId, tal.name, detected, mpCost)}
									</div>
								{/each}
							</div>
						{/if}
					</div>
					<Separator />
				{/if}

				<!-- Technicks -->
				{#if activeFilter === 'all' || activeFilter === 'technicks' || (activeFilter === 'trackable' && visibleTechnicks.length > 0)}
					<div class="flex flex-col gap-2.5">
						<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
							Technicks ({visibleTechnicks.length})
						</span>
						{#if visibleTechnicks.length === 0}
							<p class="text-xs text-muted-foreground">
								{resolvedTechnicks.length === 0
									? 'No technicks recorded.'
									: 'No technicks match your active filter.'}
							</p>
						{:else}
							<div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
								{#each visibleTechnicks as tech (tech.name)}
									{@const techId = `technick:${tech.name.trim().toLowerCase()}`}
									{@const techEffects = effectsBySource[techId] ?? []}
									{@const combinedText = `${tech.description} ${tech.special}`}
									{@const detected = detectUsageRuleFromText(combinedText)}
									{@const mpCost = detectMpCostFromText(combinedText)}
									<div
										class="flex min-w-0 flex-col justify-between gap-2 rounded-xl border border-border/80 bg-muted/20 p-3.5"
									>
										<div class="flex flex-col gap-1.5">
											<div class="flex flex-wrap items-start justify-between gap-2">
												<button
													type="button"
													onclick={() => onInspectTechnick(tech)}
													class="min-w-0 flex-1 text-left text-sm font-bold break-words text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
												>
													{tech.name}
													{tech.count > 1 ? `(×${tech.count})` : ''}
												</button>
												<Badge
													variant={tech.isStarting ? 'outline' : 'secondary'}
													class="shrink-0 text-[10px]"
												>
													{tech.isStarting ? 'Starting' : 'Selected'}
												</Badge>
											</div>
											{#if techEffects.length > 0}
												<div class="flex flex-wrap items-center gap-1 pt-0.5">
													{#each techEffects as eff (eff.id)}
														{#if eff.toggleable && canEdit}
															<button
																type="button"
																onclick={() => onToggleSituationalEffect(eff.id)}
																title={`Click to ${eff.active ? 'deactivate' : 'activate'} situational effect`}
																class={cn(
																	'inline-flex h-5 items-center rounded-full border px-2 font-mono text-[10px] font-semibold transition-colors',
																	eff.active
																		? 'border-primary bg-primary text-primary-foreground'
																		: 'border-border bg-background text-muted-foreground hover:border-primary/60 hover:text-foreground'
																)}
															>
																{eff.active ? `Active: ${eff.label}` : `Toggle: ${eff.label}`}
															</button>
														{:else}
															<Badge
																variant={eff.active ? 'default' : 'outline'}
																class="h-5 px-2 font-mono text-[10px]"
																title={eff.condition ?? 'Applied to character sheet'}
															>
																{eff.active ? eff.label : `Situational: ${eff.label}`}
															</Badge>
														{/if}
													{/each}
												</div>
											{/if}
											{#if tech.description}
												<p class="text-xs leading-relaxed break-words text-muted-foreground">
													{tech.description}
												</p>
											{/if}
											{#if tech.special}
												<p class="text-[11px] break-words text-muted-foreground italic">
													Special: {tech.special}
												</p>
											{/if}
										</div>
										{@render featureTrackerControls(techId, tech.name, detected, mpCost)}
									</div>
								{/each}
							</div>
						{/if}
					</div>
					<Separator />
				{/if}

				<!-- Racial Traits -->
				{#if activeFilter === 'all' || activeFilter === 'racial_traits' || (activeFilter === 'trackable' && visibleRacialTraits.length > 0)}
					<div class="flex flex-col gap-2.5">
						<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
							Racial Traits ({selectedRace?.name ?? 'Race'})
						</span>
						{#if visibleRacialTraits.length === 0}
							<p class="text-xs text-muted-foreground">
								{(selectedRace?.traits ?? []).length === 0
									? 'No racial traits available.'
									: 'No racial traits match your active filter.'}
							</p>
						{:else}
							<div class="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
								{#each visibleRacialTraits as trait (trait.name)}
									{@const traitId = `racial:${trait.name.trim().toLowerCase()}`}
									{@const detected = detectUsageRuleFromText(trait.description)}
									{@const mpCost = detectMpCostFromText(trait.description)}
									<div
										class="flex min-w-0 flex-col justify-between gap-2 rounded-xl border border-border/80 bg-muted/20 p-3.5"
									>
										<div class="flex flex-col gap-1">
											<span class="text-sm font-bold break-words text-foreground">
												{trait.name}
											</span>
											{#if trait.description}
												<p class="text-xs leading-relaxed break-words text-muted-foreground">
													{trait.description}
												</p>
											{/if}
										</div>
										{@render featureTrackerControls(traitId, trait.name, detected, mpCost)}
									</div>
								{/each}
							</div>
						{/if}
					</div>
				{/if}

				{#if activeFilter === 'trackable' && visibleClassFeatures.length === 0 && visibleTalents.length === 0 && visibleTechnicks.length === 0 && visibleRacialTraits.length === 0}
					<div class="rounded-xl border border-dashed border-border p-8 text-center">
						<p class="text-sm font-semibold text-foreground">No active or tracked abilities yet</p>
						<p class="mt-1 text-xs text-muted-foreground">
							Switch to <strong>All</strong> and click <strong>Track Uses</strong> or
							<strong>Pin</strong> on any ability to manage encounter/day uses here.
						</p>
					</div>
				{/if}
			</div>
		</ScrollArea.Root>
	</Card.Content>
</Card.Root>
