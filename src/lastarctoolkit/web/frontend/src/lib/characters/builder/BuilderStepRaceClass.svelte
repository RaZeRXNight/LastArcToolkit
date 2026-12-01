<script lang="ts">
	import {
		ATTRIBUTES,
		ATTRIBUTE_ABBR,
		ATTRIBUTE_NAMES,
		parseClassRules,
		parseRaceRules
	} from '#lib/characters/calculator.js';
	import type {
		AttributeKey,
		CharacterBuildData,
		ClassOption,
		DefenceKey,
		RaceOption,
		RaceRules
	} from '#lib/characters/types.js';
	import type { CompendiumEntry, ElementType } from '#lib/compendium/types.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Field from '#lib/components/ui/field/index.js';
	import * as Select from '#lib/components/ui/select/index.js';
	import { cn } from '#lib/utils.js';

	interface Props {
		step: 2 | 3;
		build: CharacterBuildData;
		races: RaceOption[];
		classes: ClassOption[];
		selectedRace: RaceOption | null;
		selectedClass: ClassOption | null;
		raceRules: RaceRules;
		onOpenCompendiumEntry: (type: ElementType, entry: CompendiumEntry) => void;
		onInspectTechnick: (name: string) => void;
	}

	let {
		step,
		build,
		races,
		classes,
		selectedRace,
		selectedClass,
		raceRules,
		onOpenCompendiumEntry,
		onInspectTechnick
	}: Props = $props();
</script>

{#if step === 2}
	<Card.Root>
		<Card.Header class="pb-2">
			<Card.Title class="font-serif text-lg font-bold">Step 2: Select Your Race</Card.Title>
			<Card.Description class="text-xs">
				Choose from the playable races of Val’daera. Each race has attribute adjustments, attribute
				caps, base movement speed, known languages, and unique racial traits.
			</Card.Description>
		</Card.Header>

		<Card.Content class="flex flex-col gap-3">
			{#if raceRules.flexible_adjustment !== 0 || raceRules.has_elven_heritage}
				<div class="flex flex-col gap-2 rounded-xl border border-primary/50 bg-primary/10 p-3">
					<span class="text-xs font-bold text-foreground">
						{selectedRace?.name} Racial Choices
					</span>
					<div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
						{#if raceRules.flexible_adjustment !== 0}
							<Field.Field>
								<Field.FieldLabel for="racial-flex-attr" class="text-xs">
									Racial Attribute Adjustment (+{raceRules.flexible_adjustment} to any one attribute)
								</Field.FieldLabel>
								<Select.Root
									type="single"
									value={build.racial_attribute_choice}
									onValueChange={(v) => {
										if (v) build.racial_attribute_choice = v as AttributeKey;
									}}
								>
									<Select.Trigger id="racial-flex-attr" class="h-8 w-full bg-background text-xs">
										<span>
											+{raceRules.flexible_adjustment}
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
													label={`+${raceRules.flexible_adjustment} ${ATTRIBUTE_NAMES[attrKey]}`}
												>
													+{raceRules.flexible_adjustment}
													{ATTRIBUTE_NAMES[attrKey]} ({ATTRIBUTE_ABBR[attrKey]})
												</Select.Item>
											{/each}
										</Select.Group>
									</Select.Content>
								</Select.Root>
							</Field.Field>
						{/if}

						{#if raceRules.has_elven_heritage}
							<Field.Field>
								<Field.FieldLabel for="elven-heritage-def" class="text-xs">
									Elven Heritage (+2 to a single defence of your choice)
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
									<Select.Trigger id="elven-heritage-def" class="h-8 w-full bg-background text-xs">
										<span>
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
					</div>
				</div>
			{/if}

			<div
				class="grid max-h-[calc(100dvh-var(--nav-height)-19rem)] min-h-64 grid-cols-1 gap-2.5 overflow-y-auto pr-1 md:grid-cols-2"
			>
				{#each races as race (race.id)}
					{@const rRules = parseRaceRules(race)}
					{@const isSelected = selectedRace?.id === race.id}
					<div
						class={cn(
							'flex flex-col justify-between gap-2 rounded-xl border p-3 text-left transition-colors',
							isSelected
								? 'border-primary bg-primary/10 ring-1 ring-primary'
								: 'border-border bg-card hover:bg-muted/40'
						)}
					>
						<div class="flex flex-col gap-1.5">
							<div class="flex flex-wrap items-center justify-between gap-1.5">
								<button
									type="button"
									onclick={() =>
										onOpenCompendiumEntry('races', {
											name: race.name,
											metadata: race.metadata,
											traits: race.traits,
											technicks: race.technicks
										})}
									class="text-left font-serif text-base font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
								>
									{race.name}
								</button>
								<div class="flex flex-wrap items-center gap-1">
									<Badge variant="outline" class="font-mono text-[10px]">
										{rRules.size} · {rRules.base_speed} sq
									</Badge>
									{#if race.metadata?.attribute_adjustments}
										<Badge variant="secondary" class="font-mono text-[10px]">
											{race.metadata.attribute_adjustments}
										</Badge>
									{/if}
									{#if rRules.special_senses && rRules.special_senses !== 'None'}
										<Badge variant="outline" class="text-[10px]">
											{rRules.special_senses}
										</Badge>
									{/if}
									<Button
										type="button"
										variant={isSelected ? 'default' : 'outline'}
										size="xs"
										onclick={() => {
											build.race_id = race.id;
											build.race_name = race.name;
										}}
									>
										{isSelected ? 'Selected' : 'Select'}
									</Button>
								</div>
							</div>

							<div class="flex flex-col gap-1">
								{#each race.traits ?? [] as trait (trait.name)}
									<div class="text-[11px] leading-snug">
										<strong class="font-semibold text-foreground">{trait.name}:</strong>
										<span class="text-muted-foreground"> {trait.description}</span>
									</div>
								{/each}
							</div>
						</div>

						{#if race.metadata?.attribute_caps}
							<div
								class="border-t border-border/50 pt-1.5 font-mono text-[10px] text-muted-foreground"
							>
								Caps: {race.metadata.attribute_caps}
							</div>
						{/if}
					</div>
				{/each}
			</div>
		</Card.Content>
	</Card.Root>
{:else}
	<Card.Root>
		<Card.Header class="pb-2">
			<Card.Title class="font-serif text-lg font-bold">Step 3: Choose Your Base Class</Card.Title>
			<Card.Description class="text-xs">
				Your base class determines your Hit Points, Mana Points, Defence bonuses, Initiative die,
				Starting Gold, Class Skills, Starting Technicks, and Talent Trees.
			</Card.Description>
		</Card.Header>

		<Card.Content>
			<div
				class="grid max-h-[calc(100dvh-var(--nav-height)-18rem)] min-h-64 grid-cols-1 gap-2.5 overflow-y-auto pr-1 md:grid-cols-2"
			>
				{#each classes as cls (cls.id)}
					{@const cRules = parseClassRules(cls)}
					{@const isSelected = selectedClass?.id === cls.id}
					<div
						class={cn(
							'flex flex-col justify-between gap-2 rounded-xl border p-3 text-left transition-colors',
							isSelected
								? 'border-primary bg-primary/10 ring-1 ring-primary'
								: 'border-border bg-card hover:bg-muted/40'
						)}
					>
						<div class="flex flex-col gap-2">
							<div class="flex flex-wrap items-center justify-between gap-1.5">
								<button
									type="button"
									onclick={() =>
										onOpenCompendiumEntry('classes', {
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
									class="text-left font-serif text-base font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
								>
									{cls.name}
								</button>
								<div class="flex items-center gap-1">
									<Badge variant="secondary" class="font-mono text-[10px]">
										Init d{cRules.init_die}
									</Badge>
									<Badge variant="outline" class="font-mono text-[10px]">
										{cRules.starting_gold} gp
									</Badge>
									<Button
										type="button"
										variant={isSelected ? 'default' : 'outline'}
										size="xs"
										onclick={() => {
											const classChanged = build.class_id !== cls.id;
											build.class_id = cls.id;
											build.class_name = cls.name;
											if (classChanged) {
												build.talents = [];
											}
										}}
									>
										{isSelected ? 'Selected' : 'Select'}
									</Button>
								</div>
							</div>

							{#if cls.description}
								<p class="line-clamp-2 text-[11px] leading-snug text-muted-foreground">
									{cls.description}
								</p>
							{/if}

							<div class="grid grid-cols-2 gap-1.5 rounded-lg bg-muted/40 p-2 text-[11px]">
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
											cRules.defence_bonuses.fort ? `+${cRules.defence_bonuses.fort} Fort` : '',
											cRules.defence_bonuses.will ? `+${cRules.defence_bonuses.will} Will` : ''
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
										class="rounded-md border border-border bg-background/60 px-1.5 py-0.5 text-[10px] font-medium text-foreground transition-colors hover:border-primary hover:text-primary"
									>
										{st}
									</button>
								{/each}
							</div>

							<div class="flex flex-wrap items-center gap-1 text-[10px]">
								<span class="font-semibold text-foreground">Trees:</span>
								{#each cls.talent_trees ?? [] as tree (tree.name)}
									<Badge variant="secondary" class="h-4 px-1.5 text-[10px]">
										{tree.name} ({tree.talents.length})
									</Badge>
								{/each}
							</div>
						</div>
					</div>
				{/each}
			</div>
		</Card.Content>
	</Card.Root>
{/if}
