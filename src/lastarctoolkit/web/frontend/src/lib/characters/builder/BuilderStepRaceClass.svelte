<script lang="ts">
	import ClassLevelControls from '#lib/characters/builder/ClassLevelControls.svelte';
	import {
		ATTRIBUTES,
		ATTRIBUTE_ABBR,
		ATTRIBUTE_NAMES,
		evaluatePrerequisites,
		matchesClassEntry,
		parseClassRules,
		parseRaceRules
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
	import * as ScrollArea from '#lib/components/ui/scroll-area/index.js';
	import * as Select from '#lib/components/ui/select/index.js';
	import { cn } from '#lib/utils.js';
	import { PlusSignIcon } from '@hugeicons/core-free-icons';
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
	<Card.Root class="rounded-2xl border-border/80 lg:h-full lg:min-h-0">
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
				<ScrollArea.Root
					type="auto"
					orientation="vertical"
					class="min-h-0 flex-1 lg:overflow-hidden lg:pe-3"
				>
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
	<Card.Root class="rounded-2xl border-border/80 lg:h-full lg:min-h-0">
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
			<ScrollArea.Root
				type="auto"
				orientation="vertical"
				class="min-h-0 flex-1 lg:overflow-hidden lg:pe-3"
			>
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

					<div class="flex items-center justify-between gap-2 pt-1">
						<span class="text-[11px] font-bold tracking-wider text-muted-foreground uppercase">
							Base Classes Catalog (Filtered by Sources)
						</span>
						<span class="font-mono text-[11px] text-muted-foreground">
							{classes.length} Available
						</span>
					</div>

					{#if classes.length === 0}
						<div
							class="rounded-xl border border-dashed border-border p-8 text-center text-xs text-muted-foreground"
						>
							No base classes available in your currently enabled source books. Enable a rulebook in
							<strong>Sources</strong> above to browse classes.
						</div>
					{:else}
						<div class="grid grid-cols-1 gap-2.5">
							{#each classes as cls (cls.id)}
								{@const cRules = parseClassRules(cls)}
								{@const classIdx = sheet.classes.findIndex((c) => matchesClassEntry(c, cls))}
								{@const isStarting =
									classIdx === 0 || (classIdx === -1 && selectedClass?.id === cls.id)}
								{@const isMulticlassed = classIdx > 0}
								{@const resolvedIdx = classIdx >= 0 ? classIdx : isStarting ? 0 : -1}
								{@const activeEntry = classIdx >= 0 ? sheet.classes[classIdx] : null}
								{@const sourceLabel = bookNameById[cls.source_id]}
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
													onOpenCompendiumEntry('classes', {
														id: cls.id,
														source_id: cls.source_id,
														name: cls.name,
														description: cls.description,
														progression: cls.progression,
														class_skills: cls.class_skills,
														hit_points: cls.hit_points,
														mana_points: cls.mana_points,
														defence_bonuses: cls.defence_bonuses,
														initiative: cls.initiative,
														starting_technicks: cls.starting_technicks,
														bonus_technicks: cls.bonus_technicks,
														talent_trees: cls.talent_trees,
														starting_gold: cls.starting_gold
													})}
												class="text-left font-serif text-base font-bold break-words text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
											>
												{cls.name}
											</button>
											<Badge variant="secondary" class="font-mono text-[10px]">
												Init 1d{cRules.init_die}
											</Badge>
											<Badge variant="outline" class="font-mono text-[10px]">
												{cRules.starting_gold} gp
											</Badge>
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
											class="grid grid-cols-2 gap-1.5 rounded-xl bg-muted/35 p-2.5 text-[11px] sm:grid-cols-4"
										>
											<div>
												<span class="font-semibold text-foreground">HP:</span>
												<span class="font-mono text-muted-foreground">
													{cRules.base_hp}+Vit (+{cRules.hp_per_level}/Lv)
												</span>
											</div>
											<div>
												<span class="font-semibold text-foreground">MP:</span>
												<span class="font-mono text-muted-foreground">
													{cRules.base_mp}+Mnd (+{cRules.mp_per_level}/Lv)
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
											<div>
												<span class="font-semibold text-foreground">Skills:</span>
												<span class="font-mono text-muted-foreground">
													{cRules.base_trained_skills} + Int
												</span>
											</div>
										</div>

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

										<div class="flex flex-wrap items-end justify-between gap-2 pt-0.5">
											<div class="flex flex-wrap items-center gap-1 text-[10px]">
												<span class="font-semibold text-foreground">Trees:</span>
												{#each cls.talent_trees ?? [] as tree (tree.name)}
													<Badge variant="secondary" class="h-4 px-1.5 text-[10px]">
														{tree.name} ({tree.talents.length})
													</Badge>
												{/each}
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
														compact={true}
														onAdjustLevel={(delta) => onAdjustClassLevel(resolvedIdx, delta)}
														onRemove={() => onRemoveClass(resolvedIdx)}
													/>
												{:else if isMulticlassed && resolvedIdx >= 0}
													<div class="flex flex-wrap items-center gap-1.5">
														<Badge variant="secondary" class="h-7 px-2.5 font-mono text-[11px]">
															Multiclass
														</Badge>
														<Button
															type="button"
															variant="outline"
															size="xs"
															class="min-h-8 sm:min-h-7"
															onclick={() => onSelectStartingClass(cls)}
														>
															Make Primary
														</Button>
													</div>
													<ClassLevelControls
														className={cls.name}
														level={activeEntry?.level ?? 1}
														totalLevel={sheet.level}
														compact={true}
														onAdjustLevel={(delta) => onAdjustClassLevel(resolvedIdx, delta)}
														onRemove={() => onRemoveClass(resolvedIdx)}
													/>
												{:else}
													<div
														class="flex w-full flex-wrap items-center justify-end gap-1.5 sm:w-auto"
													>
														<Button
															type="button"
															variant="outline"
															size="sm"
															class="min-h-9"
															onclick={() => onSelectStartingClass(cls)}
														>
															Set Primary
														</Button>
														{#if selectedClass}
															<Button
																type="button"
																variant="secondary"
																size="sm"
																class="min-h-9"
																onclick={() => onAddMulticlass(cls)}
															>
																<HugeiconsIcon
																	icon={PlusSignIcon}
																	strokeWidth={2}
																	data-icon="inline-start"
																/>
																<span>Add</span>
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
