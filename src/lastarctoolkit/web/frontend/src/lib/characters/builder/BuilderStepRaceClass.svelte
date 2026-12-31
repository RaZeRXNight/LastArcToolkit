<script lang="ts">
	import ClassLevelControls from '#lib/characters/builder/ClassLevelControls.svelte';
	import { resolveClassCompendiumEntry } from '#lib/characters/CompendiumEntrySheet.svelte';
	import {
		ATTRIBUTES,
		ATTRIBUTE_ABBR,
		ATTRIBUTE_NAMES,
		buildTalentTreeLookup,
		compareClassesForCatalog,
		evaluateAdvancedClassRequirements,
		evaluatePrerequisites,
		matchesClassEntry,
		parseClassRules,
		parseRaceRules,
		type ClassCatalogSortMode
	} from '#lib/characters/calculator.js';
	import type {
		AttributeKey,
		CharacterBuildData,
		ClassOption,
		ComputedCharacterSheet,
		DefenceKey,
		RaceOption,
		RaceRules,
		TechnickOption
	} from '#lib/characters/types.js';
	import type { CompendiumEntry, ElementType } from '#lib/compendium/types.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Field from '#lib/components/ui/field/index.js';
	import * as InputGroup from '#lib/components/ui/input-group/index.js';
	import * as ScrollArea from '#lib/components/ui/scroll-area/index.js';
	import * as Select from '#lib/components/ui/select/index.js';
	import { cn } from '#lib/utils.js';
	import { PlusSignIcon, Search01Icon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

	interface Props {
		step: 2 | 3;
		build: CharacterBuildData;
		sheet: ComputedCharacterSheet;
		races: RaceOption[];
		classes: ClassOption[];
		technicksCatalog: TechnickOption[];
		selectedRace: RaceOption | null;
		selectedClass: ClassOption | null;
		raceRules: RaceRules;
		bookNameById?: Record<string, string>;
		onOpenCompendiumEntry: (type: ElementType, entry: CompendiumEntry) => void;
		onInspectTechnick: (name: string) => void;
		onSelectStartingClass: (cls: ClassOption) => void;
		onAddMulticlass: (cls: ClassOption) => void;
		onAdjustClassLevel: (index: number, delta: number) => void;
		onRemoveClass: (index: number) => void;
		onSetMulticlassStartingTechnick: (index: number, technickName: string) => void;
	}

	let {
		step,
		build,
		sheet,
		races,
		classes,
		technicksCatalog,
		selectedRace,
		selectedClass,
		raceRules,
		bookNameById = {},
		onOpenCompendiumEntry,
		onInspectTechnick,
		onSelectStartingClass,
		onAddMulticlass,
		onAdjustClassLevel,
		onRemoveClass,
		onSetMulticlassStartingTechnick
	}: Props = $props();

	let selectedRaceOutsideSources = $derived(
		Boolean(build.race_name) &&
			!races.some((r) => r.id === build.race_id || r.name === build.race_name)
	);
	let missingClassNames = $derived(
		sheet.classes
			.filter((entry) => entry.class_name && !classes.some((c) => matchesClassEntry(entry, c)))
			.map((entry) => entry.class_name!)
	);

	let classTierFilter = $state<'all' | 'base' | 'advanced'>('all');
	let classPrereqFilter = $state<'all' | 'met' | 'unmet'>('all');
	let classSort = $state<ClassCatalogSortMode>('default');
	let classSearch = $state('');
	let allowGmWaiver = $state(false);

	let baseClassCount = $derived(classes.filter((c) => c.class_tier !== 'advanced').length);
	let advancedClassCount = $derived(classes.filter((c) => c.class_tier === 'advanced').length);

	let talentTreesLookup = $derived(buildTalentTreeLookup(classes));

	function getClassMinLevel(cls: ClassOption | null | undefined): number {
		if (!cls || cls.class_tier !== 'advanced') return 0;
		const rawMin = parseClassRules(cls).requirements?.min_level;
		return typeof rawMin === 'number' && Number.isFinite(rawMin)
			? Math.max(0, Math.trunc(rawMin))
			: 0;
	}

	function getPriorLevelForClass(targetCls: ClassOption | null | undefined): number {
		const reqMin = getClassMinLevel(targetCls);
		if (reqMin <= 0) return sheet.level;
		let total = 0;
		for (const entry of sheet.classes) {
			const matched = classes.find((c) => matchesClassEntry(entry, c)) ?? null;
			if (targetCls && matched && matched.id === targetCls.id) continue;
			if (getClassMinLevel(matched) < reqMin) {
				total += entry.level;
			}
		}
		return total;
	}

	function evaluateAdvReqs(cls: ClassOption) {
		return evaluateAdvancedClassRequirements(cls, {
			level: getPriorLevelForClass(cls),
			trainedSkills: sheet.skills.trained_skills,
			activeTechnicks: sheet.technicks.all,
			selectedTalents: sheet.talents.selected,
			talentTreesByName: talentTreesLookup,
			focusedSkills: sheet.skills.focused_skills
		});
	}

	const CLASS_SORT_LABELS: Record<ClassCatalogSortMode, string> = {
		default: 'Default (Base First · Most Met)',
		prereqs_desc: 'Prerequisites: Most Met → Least',
		prereqs_asc: 'Prerequisites: Least → Most Met',
		name_asc: 'Name (A–Z)'
	};

	let tierAndSearchClasses = $derived.by(() => {
		const q = classSearch.trim().toLowerCase();
		return classes
			.filter((cls) => {
				const isAdv = cls.class_tier === 'advanced';
				if (classTierFilter === 'base' && isAdv) return false;
				if (classTierFilter === 'advanced' && !isAdv) return false;
				if (q) {
					const hay = `${cls.name} ${cls.description ?? ''}`.toLowerCase();
					if (!hay.includes(q)) return false;
				}
				return true;
			})
			.map((cls) => ({
				cls,
				evalResult: cls.class_tier === 'advanced' ? evaluateAdvReqs(cls) : null
			}));
	});

	let prereqMetCount = $derived(
		tierAndSearchClasses.filter(
			(item) => item.cls.class_tier !== 'advanced' || (item.evalResult?.mechanical_met ?? true)
		).length
	);
	let prereqUnmetCount = $derived(
		tierAndSearchClasses.filter(
			(item) => item.cls.class_tier === 'advanced' && !(item.evalResult?.mechanical_met ?? true)
		).length
	);

	let filteredClasses = $derived.by(() => {
		const matched = tierAndSearchClasses.filter((item) => {
			if (classPrereqFilter === 'met') {
				return item.cls.class_tier !== 'advanced' || (item.evalResult?.mechanical_met ?? true);
			}
			if (classPrereqFilter === 'unmet') {
				return item.cls.class_tier === 'advanced' && !(item.evalResult?.mechanical_met ?? true);
			}
			return true;
		});
		return [...matched].sort((a, b) => compareClassesForCatalog(a, b, classSort));
	});

	function getRaceVisionTag(race: RaceOption, rules: RaceRules): string | null {
		const senses = (rules.special_senses ?? '').trim();
		if (senses && senses.toLowerCase() !== 'none') {
			if (/dark\s*vision/i.test(senses) && senses.length > 24) {
				return 'Darkvision';
			}
			return senses;
		}
		const darkvisionTrait = (race.traits ?? []).find((t) => /dark\s*vision/i.test(t.name));
		if (darkvisionTrait) {
			return 'Darkvision';
		}
		return null;
	}

	function checkMulticlassTechnickPrereq(techName: string): boolean {
		const matched = technicksCatalog.find(
			(t) => t.name.trim().toLowerCase() === techName.trim().toLowerCase()
		);
		if (!matched?.prerequisites || matched.prerequisites.length === 0) return true;
		return evaluatePrerequisites(matched.prerequisites, {
			level: sheet.level,
			finalAttributes: sheet.attributes,
			trainedSkills: sheet.skills.trained_skills,
			activeTechnicks: sheet.technicks.all.filter(
				(t) => t.toLowerCase() !== techName.trim().toLowerCase()
			),
			selectedTalents: sheet.talents.selected
		}).met;
	}
</script>

{#snippet racialChoiceFields(rules: RaceRules, idPrefix: string)}
	<Field.FieldGroup class="flex flex-col gap-2.5">
		{#if rules.flexible_adjustment !== 0}
			<Field.Field>
				<Field.FieldLabel for={`${idPrefix}-flex-attr`} class="text-xs">
					Attribute Bonus (+{rules.flexible_adjustment} to any one attribute)
				</Field.FieldLabel>
				<Select.Root
					type="single"
					value={build.racial_attribute_choice}
					onValueChange={(v) => {
						if (v) build.racial_attribute_choice = v as AttributeKey;
					}}
				>
					<Select.Trigger
						id={`${idPrefix}-flex-attr`}
						class="min-h-10 w-full bg-background text-xs sm:min-h-8"
					>
						<span class="truncate">
							+{rules.flexible_adjustment}
							{ATTRIBUTE_NAMES[build.racial_attribute_choice]} ({ATTRIBUTE_ABBR[
								build.racial_attribute_choice
							]})
						</span>
					</Select.Trigger>
					<Select.Content>
						<Select.Group>
							{#each ATTRIBUTES as attrKey (attrKey)}
								<Select.Item
									value={attrKey}
									label={`+${rules.flexible_adjustment} ${ATTRIBUTE_NAMES[attrKey]}`}
								>
									+{rules.flexible_adjustment}
									{ATTRIBUTE_NAMES[attrKey]} ({ATTRIBUTE_ABBR[attrKey]})
								</Select.Item>
							{/each}
						</Select.Group>
					</Select.Content>
				</Select.Root>
			</Field.Field>
		{/if}

		{#if rules.has_elven_heritage}
			<Field.Field>
				<Field.FieldLabel for={`${idPrefix}-elven-heritage`} class="text-xs">
					Elven Heritage (+2 to one defence)
				</Field.FieldLabel>
				<Select.Root
					type="single"
					value={build.elven_heritage_defence}
					onValueChange={(v) => {
						if (v === 'fort' || v === 'ref' || v === 'will') {
							build.elven_heritage_defence = v as DefenceKey;
						}
					}}
				>
					<Select.Trigger
						id={`${idPrefix}-elven-heritage`}
						class="min-h-10 w-full bg-background text-xs sm:min-h-8"
					>
						<span class="truncate">
							{build.elven_heritage_defence === 'fort'
								? '+2 Fortitude (Dark Elf Heritage)'
								: build.elven_heritage_defence === 'ref'
									? '+2 Reflex (Wood Elf Heritage)'
									: '+2 Will (High Elf Heritage)'}
						</span>
					</Select.Trigger>
					<Select.Content>
						<Select.Group>
							<Select.Item value="will" label="+2 Will (High Elf Heritage)">
								+2 Will (High Elf Heritage)
							</Select.Item>
							<Select.Item value="ref" label="+2 Reflex (Wood Elf Heritage)">
								+2 Reflex (Wood Elf Heritage)
							</Select.Item>
							<Select.Item value="fort" label="+2 Fortitude (Dark Elf Heritage)">
								+2 Fortitude (Dark Elf Heritage)
							</Select.Item>
						</Select.Group>
					</Select.Content>
				</Select.Root>
			</Field.Field>
		{/if}
	</Field.FieldGroup>
{/snippet}

{#if step === 2}
	<Card.Root class="builder-step-card-fill rounded-2xl border-border/80">
		<Card.Header class="shrink-0 pb-3">
			<div class="flex flex-wrap items-center justify-between gap-2">
				<div class="flex flex-col gap-0.5">
					<span class="font-mono text-[11px] font-semibold tracking-wider text-primary uppercase">
						Step 2 of 10
					</span>
					<Card.Title class="font-serif text-xl font-bold sm:text-2xl">Select Your Race</Card.Title>
				</div>
				<Badge variant="outline" class="font-mono text-[11px]">
					{races.length} Available
				</Badge>
			</div>
			<Card.Description class="text-xs leading-relaxed">
				Choose from the playable races of Val’daera filtered by your enabled Source Books.
			</Card.Description>
		</Card.Header>

		<Card.Content class="flex min-h-0 flex-1 flex-col gap-3">
			{#if selectedRaceOutsideSources}
				<div
					class="shrink-0 rounded-xl border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-xs text-amber-700 dark:text-amber-300"
				>
					Your current race (<strong>{build.race_name}</strong>) is from a disabled source book.
					Your selection is preserved, or pick an enabled race below.
				</div>

				{#if raceRules.flexible_adjustment !== 0 || raceRules.has_elven_heritage}
					<div
						class="flex shrink-0 flex-col gap-2 rounded-xl border border-primary/50 bg-primary/10 p-3"
					>
						<span class="text-xs font-bold text-foreground">
							{selectedRace?.name ?? build.race_name} Racial Choices
						</span>
						{@render racialChoiceFields(raceRules, 'outside-racial')}
					</div>
				{/if}
			{/if}

			{#if races.length === 0}
				<div
					class="rounded-xl border border-dashed border-border p-8 text-center text-xs text-muted-foreground"
				>
					No races available in your currently enabled source books. Enable a rulebook in
					<strong>Sources</strong> above to browse races.
				</div>
			{:else}
				<ScrollArea.Root type="auto" orientation="vertical" class="builder-step-scroll-pane">
					<div class="grid grid-cols-1 gap-2.5 p-0.5 md:grid-cols-2">
						{#each races as race (race.id)}
							{@const rRules = parseRaceRules(race)}
							{@const isSelected = selectedRace?.id === race.id}
							{@const hasRacialChoices =
								rRules.flexible_adjustment !== 0 || rRules.has_elven_heritage}
							{@const sourceLabel = bookNameById[race.source_id]}
							{@const visionTag = getRaceVisionTag(race, rRules)}
							<div
								class={cn(
									'flex min-w-0 flex-col justify-between gap-3 rounded-2xl border p-3.5 text-left transition-colors',
									isSelected
										? 'border-primary bg-primary/10 ring-1 ring-primary'
										: 'border-border bg-card hover:bg-muted/40'
								)}
							>
								<div class="flex min-w-0 flex-col gap-2">
									<div class="flex flex-col gap-0.5">
										<button
											type="button"
											onclick={() =>
												onOpenCompendiumEntry('races', {
													id: race.id,
													source_id: race.source_id,
													name: race.name,
													metadata: race.metadata,
													traits: race.traits,
													technicks: race.technicks
												})}
											class="self-start text-left font-serif text-base font-bold break-words text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
										>
											{race.name}
										</button>
										{#if sourceLabel}
											<span class="font-mono text-[10px] text-muted-foreground">{sourceLabel}</span>
										{/if}
									</div>

									<div class="flex flex-wrap items-center gap-1">
										<Badge variant="outline" class="font-mono text-[10px]">
											{rRules.size} · {rRules.base_speed} sq
										</Badge>
										{#if race.metadata?.attribute_adjustments}
											<Badge variant="secondary" class="font-mono text-[10px]">
												{race.metadata.attribute_adjustments}
											</Badge>
										{/if}
										{#if visionTag}
											<Badge variant="outline" class="text-[10px]">
												{visionTag}
											</Badge>
										{/if}
									</div>
								</div>

								<div class="flex min-w-0 flex-col gap-2.5">
									{#if race.metadata?.attribute_caps}
										<div
											class="border-t border-border/50 pt-1.5 font-mono text-[10px] text-muted-foreground"
										>
											Caps: {race.metadata.attribute_caps}
										</div>
									{/if}

									{#if isSelected && hasRacialChoices}
										<div
											class="flex flex-col gap-2 rounded-xl border border-primary/40 bg-background/70 p-2.5"
										>
											<span
												class="text-[11px] font-bold tracking-wider text-muted-foreground uppercase"
											>
												Racial Adjustments
											</span>
											{@render racialChoiceFields(rRules, `race-${race.id}`)}
										</div>
									{/if}

									<Button
										type="button"
										variant={isSelected ? 'default' : 'outline'}
										size="sm"
										class="min-h-9 w-full justify-center font-semibold"
										onclick={() => {
											build.race_id = race.id;
											build.race_name = race.name;
											const racialLangs = new Set(rRules.known_languages);
											build.bonus_languages = build.bonus_languages.filter(
												(lang) => !racialLangs.has(lang)
											);
										}}
									>
										{isSelected ? 'Selected' : 'Select'}
									</Button>
								</div>
							</div>
						{/each}
					</div>
				</ScrollArea.Root>
			{/if}
		</Card.Content>
	</Card.Root>
{:else}
	<Card.Root class="builder-step-card-fill rounded-2xl border-border/80">
		<Card.Header class="shrink-0 pb-3">
			<div class="flex flex-wrap items-center justify-between gap-2">
				<div class="flex flex-col gap-0.5">
					<span class="font-mono text-[11px] font-semibold tracking-wider text-primary uppercase">
						Step 3 of 10
					</span>
					<Card.Title class="font-serif text-xl font-bold sm:text-2xl">
						Choose Your Class &amp; Multiclassing
					</Card.Title>
				</div>
				<Badge variant="default" class="font-mono tabular-nums">
					Total Lv {sheet.level} / 20
				</Badge>
			</div>
			<Card.Description class="text-xs leading-relaxed">
				Your <strong>Primary Class</strong> determines Level 1 HP/MP, Initiative Die (lowest roll acts
				first), starting gold, base skill slots, and all starting technicks. Multiclassing adds HP/MP
				per level, 1 chosen starting technick, class skills, highest defence bonuses, and odd-level class
				talents.
			</Card.Description>
		</Card.Header>

		<Card.Content class="flex min-h-0 flex-1 flex-col">
			<ScrollArea.Root type="auto" orientation="vertical" class="builder-step-scroll-pane">
				<div class="flex flex-col gap-4 p-0.5">
					{#if missingClassNames.length > 0}
						<div
							class="rounded-xl border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-xs text-amber-700 dark:text-amber-300"
						>
							Selected class(es) from a disabled source book: <strong
								>{missingClassNames.join(', ')}</strong
							>. They remain active on this hero unless changed.
						</div>
					{/if}

					<!-- Active Class Allocation / Multiclass Strip -->
					{#if sheet.classes.length > 0 && sheet.classes[0].class_name}
						<div class="flex flex-col gap-2.5">
							<div class="flex flex-wrap items-center justify-between gap-2">
								<span class="text-[11px] font-bold tracking-wider text-muted-foreground uppercase">
									Active Classes (Total Lv {sheet.level})
								</span>
								{#if sheet.is_multiclass}
									<Badge variant="secondary" class="font-mono text-[10px]">
										{sheet.class_summary}
									</Badge>
								{/if}
							</div>

							<div class="flex flex-col gap-2.5">
								{#each sheet.classes as clsEntry, idx (`${clsEntry.class_id ?? clsEntry.class_name}-${idx}`)}
									<div
										class={cn(
											'flex min-w-0 flex-col gap-2.5 rounded-2xl border p-3.5 transition-colors',
											idx === 0 ? 'border-primary/70 bg-primary/8' : 'border-border/80 bg-card/80'
										)}
									>
										<div class="flex flex-wrap items-center justify-between gap-2.5">
											<div class="flex min-w-0 flex-1 flex-col gap-1">
												<div class="flex flex-wrap items-center gap-1.5">
													<span class="font-serif text-base font-bold break-words text-foreground">
														{clsEntry.class_name}
													</span>
													<Badge variant={idx === 0 ? 'default' : 'secondary'} class="text-[10px]">
														{idx === 0 ? 'Primary Class' : 'Multiclass'}
													</Badge>
													{#if clsEntry.class_tier === 'advanced'}
														{@const matchedAdvCls =
															classes.find((c) => matchesClassEntry(clsEntry, c)) ?? null}
														{@const reqMinLvl = getClassMinLevel(matchedAdvCls)}
														{@const priorLvl = getPriorLevelForClass(matchedAdvCls)}
														<Badge
															variant="outline"
															class="border-primary/50 bg-primary/10 text-[10px] text-primary"
														>
															Advanced (Max {clsEntry.max_level ?? 10})
														</Badge>
														{#if reqMinLvl > 0 && priorLvl < reqMinLvl}
															<Badge
																variant="outline"
																class="border-amber-500/60 bg-amber-500/10 font-mono text-[10px] text-amber-700 dark:text-amber-300"
															>
																Needs {reqMinLvl} prior lv (have {priorLvl})
															</Badge>
														{/if}
													{/if}
													{#if idx === 0}
														<Badge variant="outline" class="font-mono text-[10px]">
															Init 1{sheet.stats.init_die}
														</Badge>
													{/if}
												</div>
												<span class="font-mono text-[11px] text-muted-foreground tabular-nums">
													{#if idx === 0}
														Lv 1 Base HP/MP &amp; Initiative ·
													{/if}
													{clsEntry.talent_slots}
													{clsEntry.talent_slots === 1 ? 'Talent' : 'Talents'}
													{#if clsEntry.bonus_technick_slots > 0}
														· {clsEntry.bonus_technick_slots} Bonus
														{clsEntry.bonus_technick_slots === 1 ? 'Technick' : 'Technicks'}
													{/if}
												</span>
											</div>

											<ClassLevelControls
												className={clsEntry.class_name ?? 'Class'}
												level={clsEntry.level}
												totalLevel={sheet.level}
												maxClassLevel={clsEntry.max_level ?? 20}
												onAdjustLevel={(delta) => onAdjustClassLevel(idx, delta)}
												onRemove={() => onRemoveClass(idx)}
											/>
										</div>

										{#if idx > 0 && clsEntry.available_starting_technicks.length > 0}
											<div
												class="flex flex-col gap-1.5 border-t border-border/50 pt-2.5 sm:flex-row sm:items-center sm:justify-between"
											>
												<span class="text-[11px] font-semibold text-muted-foreground">
													Starting Technick (pick 1):
												</span>
												<Select.Root
													type="single"
													value={clsEntry.starting_technick_choice ?? ''}
													onValueChange={(v) => {
														if (v) onSetMulticlassStartingTechnick(idx, v);
													}}
												>
													<Select.Trigger
														class="min-h-10 w-full bg-background text-xs sm:min-h-8 sm:w-64"
													>
														<span class="truncate">
															{clsEntry.starting_technick_choice ?? 'Choose 1 Starting Technick'}
														</span>
													</Select.Trigger>
													<Select.Content>
														<Select.Group>
															{#each clsEntry.available_starting_technicks as st (st)}
																{@const prereqMet = checkMulticlassTechnickPrereq(st)}
																<Select.Item
																	value={st}
																	label={prereqMet ? st : `${st} (Prerequisites not met)`}
																	disabled={!prereqMet}
																>
																	{prereqMet ? st : `${st} (Prerequisites not met)`}
																</Select.Item>
															{/each}
														</Select.Group>
													</Select.Content>
												</Select.Root>
											</div>
										{/if}
									</div>
								{/each}
							</div>
						</div>
					{/if}

					<div class="flex flex-col gap-2 pt-1">
						<div class="flex flex-wrap items-center justify-between gap-2">
							<span class="text-[11px] font-bold tracking-wider text-muted-foreground uppercase">
								Classes Catalog (Filtered by Sources)
							</span>
							<span class="font-mono text-[11px] text-muted-foreground">
								{filteredClasses.length} / {classes.length} Shown
							</span>
						</div>

						<div class="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
							<div class="flex flex-wrap items-center gap-1">
								<Button
									type="button"
									variant={classTierFilter === 'all' ? 'default' : 'outline'}
									size="xs"
									onclick={() => (classTierFilter = 'all')}
								>
									All ({classes.length})
								</Button>
								<Button
									type="button"
									variant={classTierFilter === 'base' ? 'default' : 'outline'}
									size="xs"
									onclick={() => (classTierFilter = 'base')}
								>
									Base ({baseClassCount})
								</Button>
								{#if advancedClassCount > 0}
									<Button
										type="button"
										variant={classTierFilter === 'advanced' ? 'default' : 'outline'}
										size="xs"
										onclick={() => (classTierFilter = 'advanced')}
									>
										Advanced ({advancedClassCount})
									</Button>
								{/if}
							</div>

							<InputGroup.Root class="w-full sm:max-w-xs">
								<InputGroup.Addon align="inline-start">
									<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
								</InputGroup.Addon>
								<InputGroup.Input
									type="search"
									placeholder="Filter classes..."
									bind:value={classSearch}
									aria-label="Filter classes"
								/>
							</InputGroup.Root>
						</div>

						{#if advancedClassCount > 0}
							<div
								class="flex flex-col gap-2 rounded-xl border border-border/60 bg-muted/20 p-2 sm:flex-row sm:items-center sm:justify-between"
							>
								<div class="flex flex-wrap items-center gap-1">
									<span
										class="mr-1 text-[10px] font-bold tracking-wider text-muted-foreground uppercase"
									>
										Prereqs:
									</span>
									<Button
										type="button"
										variant={classPrereqFilter === 'all' ? 'default' : 'outline'}
										size="xs"
										onclick={() => (classPrereqFilter = 'all')}
									>
										All
									</Button>
									<Button
										type="button"
										variant={classPrereqFilter === 'met' ? 'default' : 'outline'}
										size="xs"
										onclick={() => (classPrereqFilter = 'met')}
									>
										Met ({prereqMetCount})
									</Button>
									<Button
										type="button"
										variant={classPrereqFilter === 'unmet' ? 'default' : 'outline'}
										size="xs"
										onclick={() => (classPrereqFilter = 'unmet')}
									>
										Missing ({prereqUnmetCount})
									</Button>
									<Button
										type="button"
										variant={allowGmWaiver ? 'secondary' : 'outline'}
										size="xs"
										aria-pressed={allowGmWaiver}
										class={cn(
											'ms-1',
											allowGmWaiver &&
												'border-amber-500/60 bg-amber-500/15 text-amber-800 dark:text-amber-200'
										)}
										onclick={() => (allowGmWaiver = !allowGmWaiver)}
										title="Allow adding Advanced Classes before meeting minimum level or other prerequisites"
									>
										GM Waiver: {allowGmWaiver ? 'On' : 'Off'}
									</Button>
								</div>

								<div class="flex items-center gap-1.5 sm:min-w-56">
									<span
										class="shrink-0 text-[10px] font-bold tracking-wider text-muted-foreground uppercase"
									>
										Sort:
									</span>
									<Select.Root
										type="single"
										value={classSort}
										onValueChange={(v) => {
											if (
												v === 'default' ||
												v === 'prereqs_desc' ||
												v === 'prereqs_asc' ||
												v === 'name_asc'
											) {
												classSort = v;
											}
										}}
									>
										<Select.Trigger
											aria-label="Sort classes"
											class="min-h-8 w-full bg-background text-xs"
										>
											<span class="truncate">{CLASS_SORT_LABELS[classSort]}</span>
										</Select.Trigger>
										<Select.Content>
											<Select.Group>
												<Select.Item value="default" label={CLASS_SORT_LABELS.default}>
													{CLASS_SORT_LABELS.default}
												</Select.Item>
												<Select.Item value="prereqs_desc" label={CLASS_SORT_LABELS.prereqs_desc}>
													{CLASS_SORT_LABELS.prereqs_desc}
												</Select.Item>
												<Select.Item value="prereqs_asc" label={CLASS_SORT_LABELS.prereqs_asc}>
													{CLASS_SORT_LABELS.prereqs_asc}
												</Select.Item>
												<Select.Item value="name_asc" label={CLASS_SORT_LABELS.name_asc}>
													{CLASS_SORT_LABELS.name_asc}
												</Select.Item>
											</Select.Group>
										</Select.Content>
									</Select.Root>
								</div>
							</div>
						{/if}
					</div>

					{#if filteredClasses.length === 0}
						<div
							class="rounded-xl border border-dashed border-border p-8 text-center text-xs text-muted-foreground"
						>
							No matching classes in your currently enabled source books.
						</div>
					{:else}
						<div class="grid grid-cols-1 gap-2.5">
							{#each filteredClasses as { cls, evalResult } (cls.id)}
								{@const cRules = parseClassRules(cls)}
								{@const isAdvanced = cRules.class_tier === 'advanced'}
								{@const advReqs = isAdvanced ? evalResult : null}
								{@const classIdx = sheet.classes.findIndex((c) => matchesClassEntry(c, cls))}
								{@const isStarting =
									classIdx === 0 || (classIdx === -1 && selectedClass?.id === cls.id)}
								{@const isMulticlassed = classIdx > 0}
								{@const resolvedIdx = classIdx >= 0 ? classIdx : isStarting ? 0 : -1}
								{@const activeEntry = classIdx >= 0 ? sheet.classes[classIdx] : null}
								{@const sourceLabel = bookNameById[cls.source_id]}
								{@const ownTrees = (cls.talent_trees ?? []).filter((t) => !t.is_inherited)}
								{@const inheritedTrees = (cls.talent_trees ?? []).filter((t) =>
									Boolean(t.is_inherited)
								)}
								<div
									class={cn(
										'flex min-w-0 flex-col justify-between gap-2.5 rounded-2xl border p-3.5 text-left transition-colors',
										isStarting
											? 'border-primary bg-primary/10 ring-1 ring-primary'
											: isMulticlassed
												? 'border-primary/60 bg-primary/5'
												: 'border-border bg-card hover:bg-muted/40'
									)}
								>
									<div class="flex min-w-0 flex-col gap-2">
										<div class="flex flex-wrap items-center gap-1.5">
											<button
												type="button"
												onclick={() =>
													onOpenCompendiumEntry('classes', resolveClassCompendiumEntry(cls))}
												class="text-left font-serif text-base font-bold break-words text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
											>
												{cls.name}
											</button>
											{#if isAdvanced}
												<Badge variant="default" class="bg-primary/90 font-mono text-[10px]">
													Advanced · Max Lv {cRules.max_level}
												</Badge>
											{:else}
												<Badge variant="secondary" class="font-mono text-[10px]">
													Init 1d{cRules.init_die}
												</Badge>
												<Badge variant="outline" class="font-mono text-[10px]">
													{cRules.starting_gold} gp
												</Badge>
											{/if}
											{#if sourceLabel}
												<Badge variant="outline" class="text-[10px] text-muted-foreground">
													{sourceLabel}
												</Badge>
											{/if}
										</div>

										{#if cls.description}
											<p class="line-clamp-2 text-xs leading-snug text-muted-foreground">
												{cls.description}
											</p>
										{/if}

										<div
											class={cn(
												'grid gap-1.5 rounded-xl bg-muted/35 p-2.5 text-[11px]',
												isAdvanced ? 'grid-cols-1 sm:grid-cols-3' : 'grid-cols-2 sm:grid-cols-4'
											)}
										>
											<div>
												<span class="font-semibold text-foreground">HP:</span>
												<span class="font-mono text-muted-foreground">
													{#if isAdvanced}
														+{cRules.hp_per_level}+Vit / Lv
													{:else}
														{cRules.base_hp}+Vit (+{cRules.hp_per_level}/Lv)
													{/if}
												</span>
											</div>
											<div>
												<span class="font-semibold text-foreground">MP:</span>
												<span class="font-mono text-muted-foreground">
													{#if isAdvanced}
														+{cRules.mp_per_level}+Mnd / Lv
													{:else}
														{cRules.base_mp}+Mnd (+{cRules.mp_per_level}/Lv)
													{/if}
												</span>
											</div>
											<div>
												<span class="font-semibold text-foreground">Defences:</span>
												<span class="font-mono text-muted-foreground">
													{[
														cRules.defence_bonuses.ref ? `+${cRules.defence_bonuses.ref} Ref` : '',
														cRules.defence_bonuses.fort
															? `+${cRules.defence_bonuses.fort} Fort`
															: '',
														cRules.defence_bonuses.will
															? `+${cRules.defence_bonuses.will} Will`
															: ''
													]
														.filter(Boolean)
														.join(', ')}
												</span>
											</div>
											{#if !isAdvanced}
												<div>
													<span class="font-semibold text-foreground">Skills:</span>
													<span class="font-mono text-muted-foreground">
														{cRules.base_trained_skills} + Int
													</span>
												</div>
											{/if}
										</div>

										{#if isAdvanced && advReqs && advReqs.items.length > 0}
											<div
												class="flex flex-col gap-1 rounded-xl border border-border/70 bg-background/60 p-2"
											>
												<div class="flex items-center justify-between gap-2">
													<span
														class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase"
													>
														Prerequisites
													</span>
													<Badge
														variant={advReqs.mechanical_met ? 'secondary' : 'outline'}
														class={cn(
															'h-4 px-1.5 font-mono text-[10px]',
															advReqs.mechanical_met
																? 'border-emerald-500/60 bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'
																: 'border-amber-500/60 bg-amber-500/10 text-amber-700 dark:text-amber-300'
														)}
													>
														{advReqs.mechanical_met
															? `Prerequisites Met (${advReqs.mechanical_met_count}/${advReqs.mechanical_total_count})`
															: allowGmWaiver
																? `${advReqs.mechanical_met_count}/${advReqs.mechanical_total_count} Met · GM Waiver Enabled`
																: `${advReqs.mechanical_met_count}/${advReqs.mechanical_total_count} Met · GM Waiver Required`}
													</Badge>
												</div>
												<div class="flex flex-wrap gap-1">
													{#each advReqs.items as reqItem (`${cls.id}-${reqItem.kind}-${reqItem.text}`)}
														<Badge
															variant={reqItem.kind === 'special'
																? 'outline'
																: reqItem.met
																	? 'secondary'
																	: 'outline'}
															class={cn(
																'h-auto max-w-full px-1.5 py-0.5 text-left text-[10px] whitespace-normal',
																reqItem.kind !== 'special' &&
																	!reqItem.met &&
																	'border-amber-500/60 text-amber-700 dark:text-amber-300'
															)}
															title={reqItem.text}
														>
															{reqItem.kind === 'special' ? '★' : reqItem.met ? '✓' : '✗'}
															{reqItem.kind === 'talent' ? reqItem.text : reqItem.label}
														</Badge>
													{/each}
												</div>
											</div>
										{/if}

										{#if cRules.starting_technicks.length > 0}
											<div class="flex flex-wrap items-center gap-1 text-[10px]">
												<span class="font-semibold text-foreground">Technicks:</span>
												{#each cRules.starting_technicks as st (st)}
													<button
														type="button"
														onclick={() => onInspectTechnick(st)}
														class="rounded-md border border-border bg-background/60 px-2 py-0.5 text-[10px] font-medium text-foreground transition-colors hover:border-primary hover:text-primary"
													>
														{st}
													</button>
												{/each}
											</div>
										{/if}

										{#if (cRules.class_features ?? []).length > 0}
											<div class="flex flex-wrap items-center gap-1 text-[10px]">
												<span class="font-semibold text-foreground">Features:</span>
												{#each cRules.class_features ?? [] as feat (feat.name)}
													<Badge variant="outline" class="h-4 px-1.5 text-[10px]">
														{feat.name}
													</Badge>
												{/each}
											</div>
										{/if}

										<div class="flex flex-wrap items-end justify-between gap-2 pt-0.5">
											<div class="flex flex-col gap-1 text-[10px]">
												<div class="flex flex-wrap items-center gap-1">
													<span class="font-semibold text-foreground">Trees:</span>
													{#each ownTrees as tree (tree.name)}
														<Badge
															variant={tree.is_supplemental ? 'outline' : 'secondary'}
															class="h-4 px-1.5 text-[10px]"
															title={tree.source_name
																? `${tree.name} (${tree.source_name})`
																: tree.name}
														>
															{tree.name} ({tree.talents.length})
														</Badge>
													{/each}
												</div>
												{#if inheritedTrees.length > 0}
													<div class="flex flex-wrap items-center gap-1 text-muted-foreground">
														<span class="font-semibold">Shared Base:</span>
														{#each inheritedTrees as tree (tree.name)}
															<Badge
																variant="outline"
																class="h-4 px-1.5 text-[10px] text-muted-foreground"
																title={tree.origin_class_name
																	? `Shared from ${tree.origin_class_name}`
																	: 'Shared base-class talent tree'}
															>
																{tree.name}
															</Badge>
														{/each}
													</div>
												{/if}
											</div>

											<Card.Root
												size="sm"
												class="w-full flex-row flex-wrap items-center justify-between gap-2 rounded-2xl border border-border/80 bg-background/90 px-2.5 py-1.5 shadow-xs ring-0 sm:ml-auto sm:w-auto sm:justify-end"
											>
												{#if isStarting && resolvedIdx >= 0}
													<Badge variant="default" class="h-7 px-2.5 font-mono text-[11px]">
														Primary
													</Badge>
													<ClassLevelControls
														className={cls.name}
														level={activeEntry?.level ?? sheet.level}
														totalLevel={sheet.level}
														maxClassLevel={cRules.max_level}
														compact={true}
														onAdjustLevel={(delta) => onAdjustClassLevel(resolvedIdx, delta)}
														onRemove={() => onRemoveClass(resolvedIdx)}
													/>
												{:else if isMulticlassed && resolvedIdx >= 0}
													<div class="flex flex-wrap items-center gap-1.5">
														<Badge variant="secondary" class="h-7 px-2.5 font-mono text-[11px]">
															{isAdvanced ? 'Advanced' : 'Multiclass'}
														</Badge>
														{#if !isAdvanced}
															<Button
																type="button"
																variant="outline"
																size="xs"
																class="min-h-8 sm:min-h-7"
																onclick={() => onSelectStartingClass(cls)}
															>
																Make Primary
															</Button>
														{/if}
													</div>
													<ClassLevelControls
														className={cls.name}
														level={activeEntry?.level ?? 1}
														totalLevel={sheet.level}
														maxClassLevel={cRules.max_level}
														compact={true}
														onAdjustLevel={(delta) => onAdjustClassLevel(resolvedIdx, delta)}
														onRemove={() => onRemoveClass(resolvedIdx)}
													/>
												{:else}
													<div
														class="flex w-full flex-wrap items-center justify-end gap-1.5 sm:w-auto"
													>
														{#if !isAdvanced}
															<Button
																type="button"
																variant="outline"
																size="sm"
																class="min-h-9"
																onclick={() => onSelectStartingClass(cls)}
															>
																Set Primary
															</Button>
														{/if}
														{#if selectedClass}
															{@const unmetLevelReq =
																isAdvanced && advReqs
																	? advReqs.items.find((it) => it.kind === 'level' && !it.met)
																	: undefined}
															{@const addBlocked =
																isAdvanced &&
																Boolean(advReqs && !advReqs.mechanical_met) &&
																!allowGmWaiver}
															<Button
																type="button"
																variant={isAdvanced && advReqs && !advReqs.mechanical_met
																	? 'outline'
																	: 'secondary'}
																size="sm"
																class="min-h-9"
																disabled={addBlocked}
																title={addBlocked
																	? `Prerequisites not met${unmetLevelReq ? ` (${unmetLevelReq.text})` : ''}. Enable GM Waiver above to bypass.`
																	: undefined}
																onclick={() => onAddMulticlass(cls)}
															>
																<HugeiconsIcon
																	icon={PlusSignIcon}
																	strokeWidth={2}
																	data-icon="inline-start"
																/>
																<span>
																	{isAdvanced
																		? advReqs && !advReqs.mechanical_met
																			? allowGmWaiver
																				? 'Add (GM Waiver)'
																				: unmetLevelReq
																					? `Requires Lv ${getClassMinLevel(cls)}+`
																					: 'Prereqs Unmet'
																			: 'Add Advanced'
																		: 'Add'}
																</span>
															</Button>
														{/if}
													</div>
												{/if}
											</Card.Root>
										</div>
									</div>
								</div>
							{/each}
						</div>
					{/if}
				</div>
			</ScrollArea.Root>
		</Card.Content>
	</Card.Root>
{/if}
