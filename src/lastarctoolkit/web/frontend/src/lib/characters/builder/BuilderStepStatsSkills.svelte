<script lang="ts">
	import { formatSignedModifier } from '#lib/characters/calculator.js';
	import type {
		CharacterBuildData,
		ClassRules,
		ComputedCharacterSheet,
		ComputedSkillEntry,
		RaceOption
	} from '#lib/characters/types.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Field from '#lib/components/ui/field/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import * as InputGroup from '#lib/components/ui/input-group/index.js';
	import * as ScrollArea from '#lib/components/ui/scroll-area/index.js';
	import { Toggle } from '#lib/components/ui/toggle/index.js';
	import { cn } from '#lib/utils.js';
	import { Search01Icon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

	interface Props {
		step: 5 | 6;
		build: CharacterBuildData;
		sheet: ComputedCharacterSheet;
		classRules: ClassRules;
		selectedRace: RaceOption | null;
		filteredSkills: ComputedSkillEntry[];
		skillSearch: string;
		skillOnlyClass: boolean;
		onInspectSkill: (sk: ComputedSkillEntry) => void;
		onToggleTrainedSkill: (skillName: string) => void;
		onToggleFocusedSkill: (skillName: string) => void;
	}

	let {
		step,
		build,
		sheet,
		classRules,
		selectedRace,
		filteredSkills,
		skillSearch = $bindable(''),
		skillOnlyClass = $bindable(true),
		onInspectSkill,
		onToggleTrainedSkill,
		onToggleFocusedSkill
	}: Props = $props();
</script>

{#if step === 5}
	<Card.Root class="rounded-2xl border-border/80">
		<Card.Header>
			<Card.Title class="font-serif text-xl font-bold">
				Step 5: Calculate Character Statistics
			</Card.Title>
			<Card.Description>
				Character statistics include Hit Points, Mana Points, Defences (Reflex, Fortitude, Will),
				Break Threshold, Movement Speed, Initiative Die, and Hero Points. In Last Arc, always round
				down unless otherwise stated!
			</Card.Description>
		</Card.Header>

		<Card.Content class="flex flex-col gap-6">
			<div class="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
				<div class="flex flex-col gap-2 rounded-2xl border border-border bg-card p-4">
					<div class="flex items-center justify-between gap-2">
						<span class="text-xs font-bold text-muted-foreground uppercase">Hit Points (HP)</span>
						<span class="shrink-0 font-mono text-2xl font-bold text-foreground"
							>{sheet.stats.max_hp}</span
						>
					</div>
					<p class="font-mono text-xs text-muted-foreground">
						Lv 1 ({classRules.base_hp} + {formatSignedModifier(sheet.attribute_modifiers.vit)} Vit = {sheet
							.stats.lv1_hp})
						{#if sheet.level > 1}
							+ {sheet.level - 1}×({classRules.hp_per_level} + {formatSignedModifier(
								sheet.attribute_modifiers.vit
							)} Vit)
						{/if}
						{#if sheet.stats.technick_hp_bonus > 0}
							+ {sheet.stats.technick_hp_bonus} (Effects)
						{/if}
					</p>
					<div class="mt-auto border-t border-border/50 pt-2 text-xs text-muted-foreground">
						Second Wind: Heal <strong class="font-mono text-foreground"
							>{sheet.stats.second_wind_heal} HP</strong
						>
						({sheet.stats.second_wind_uses}/day)
					</div>
				</div>

				<div class="flex flex-col gap-2 rounded-2xl border border-border bg-card p-4">
					<div class="flex items-center justify-between gap-2">
						<span class="text-xs font-bold text-muted-foreground uppercase">Mana Points (MP)</span>
						<span class="shrink-0 font-mono text-2xl font-bold text-foreground"
							>{sheet.stats.max_mp}</span
						>
					</div>
					<p class="font-mono text-xs text-muted-foreground">
						Lv 1 ({classRules.base_mp} + {formatSignedModifier(sheet.attribute_modifiers.mnd)} Mnd = {sheet
							.stats.lv1_mp})
						{#if sheet.level > 1}
							+ {sheet.level - 1}×({classRules.mp_per_level} + {formatSignedModifier(
								sheet.attribute_modifiers.mnd
							)} Mnd)
						{/if}
						{#if sheet.stats.technick_mp_bonus > 0}
							+ {sheet.stats.technick_mp_bonus} (Effects)
						{/if}
					</p>
					<div class="mt-auto border-t border-border/50 pt-2 text-xs text-muted-foreground">
						Governs spellcasting &amp; magickal abilities
					</div>
				</div>

				<div class="flex flex-col gap-2 rounded-2xl border border-border bg-card p-4">
					<div class="flex items-center justify-between gap-2">
						<span class="text-xs font-bold text-muted-foreground uppercase">Break Threshold</span>
						<span class="shrink-0 font-mono text-2xl font-bold text-foreground">
							{sheet.stats.break_threshold}
						</span>
					</div>
					<p class="font-mono text-xs text-muted-foreground">
						Fortitude Defence ({sheet.stats.defences.fort})
						{#if sheet.stats.break_threshold !== sheet.stats.defences.fort}
							+ {sheet.stats.break_threshold - sheet.stats.defences.fort} (Effects/Misc)
						{/if}
					</p>
					<div class="mt-auto border-t border-border/50 pt-2 text-xs text-muted-foreground">
						Single-hit damage threshold before moving down the Break Gauge
					</div>
				</div>
			</div>

			<div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
				{#each [{ key: 'ref' as const, label: 'Reflex Defence', attr: 'Agi', attrMod: sheet.stats.defences.breakdown.agi_mod, total: sheet.stats.defences.ref }, { key: 'fort' as const, label: 'Fortitude Defence', attr: 'Vit', attrMod: sheet.stats.defences.breakdown.vit_mod, total: sheet.stats.defences.fort }, { key: 'will' as const, label: 'Will Defence', attr: 'Mnd', attrMod: sheet.stats.defences.breakdown.mnd_mod, total: sheet.stats.defences.will }] as defCard (defCard.key)}
					{@const bd = sheet.stats.defences.breakdown}
					<div class="flex flex-col gap-2 rounded-2xl border border-border bg-muted/25 p-4">
						<div class="flex items-center justify-between gap-2">
							<span class="text-sm font-bold text-foreground">{defCard.label}</span>
							<Badge variant="default" class="shrink-0 font-mono text-base">{defCard.total}</Badge>
						</div>
						<div class="flex flex-col gap-1 font-mono text-xs text-muted-foreground">
							<div class="flex justify-between">
								<span>Base + Level</span>
								<span>10 + {bd.level}</span>
							</div>
							<div class="flex justify-between">
								<span>{defCard.attr} Modifier</span>
								<span>{formatSignedModifier(defCard.attrMod)}</span>
							</div>
							<div class="flex justify-between">
								<span>Class Bonus</span>
								<span>+{bd.class[defCard.key]}</span>
							</div>
							<div class="flex justify-between">
								<span>Racial Bonus</span>
								<span>+{bd.race[defCard.key]}</span>
							</div>
							{#if defCard.key === 'ref' && bd.armour_ref > 0}
								<div class="flex justify-between">
									<span>Armour Bonus</span>
									<span>+{bd.armour_ref}</span>
								</div>
							{/if}
							{#if bd.technick[defCard.key] > 0}
								<div class="flex justify-between">
									<span>Effects</span>
									<span>+{bd.technick[defCard.key]}</span>
								</div>
							{/if}
							{#if bd.misc[defCard.key] !== 0}
								<div class="flex justify-between">
									<span>Misc</span>
									<span>{formatSignedModifier(bd.misc[defCard.key])}</span>
								</div>
							{/if}
						</div>
					</div>
				{/each}
			</div>

			<div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
				<div class="flex items-center justify-between gap-2 rounded-xl border border-border p-3.5">
					<div class="flex min-w-0 flex-col">
						<span class="text-xs font-bold text-muted-foreground uppercase">Movement Speed</span>
						<span class="text-xs text-muted-foreground">
							{sheet.stats.size} Size ({selectedRace?.name ?? 'Race'})
						</span>
					</div>
					<Badge variant="secondary" class="shrink-0 font-mono text-sm">
						{sheet.stats.speed} squares
					</Badge>
				</div>

				<div class="flex items-center justify-between gap-2 rounded-xl border border-border p-3.5">
					<div class="flex min-w-0 flex-col">
						<span class="text-xs font-bold text-muted-foreground uppercase">Initiative Die</span>
						<span class="text-xs text-muted-foreground">Lowest roll acts first</span>
					</div>
					<Badge variant="secondary" class="shrink-0 font-mono text-sm">
						1{sheet.stats.init_die}
					</Badge>
				</div>

				<div class="flex items-center justify-between gap-2 rounded-xl border border-border p-3.5">
					<div class="flex min-w-0 flex-col">
						<span class="text-xs font-bold text-muted-foreground uppercase">Hero Points / Day</span>
						<span class="text-xs text-muted-foreground">1 at Lv 1, +1 at Lv 6, 11, 16</span>
					</div>
					<Badge variant="secondary" class="shrink-0 font-mono text-sm">
						{sheet.stats.hero_points_max}
					</Badge>
				</div>
			</div>

			<div class="flex flex-col gap-3 rounded-2xl border border-border/70 bg-card/50 p-4">
				<span class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
					Optional Misc. Modifiers (Custom Bonuses / Relics)
				</span>
				<Field.FieldGroup class="grid grid-cols-2 gap-3 sm:grid-cols-6">
					<Field.Field>
						<Field.FieldLabel for="misc-hp">Misc HP</Field.FieldLabel>
						<Input
							id="misc-hp"
							type="number"
							class="font-mono"
							bind:value={build.misc_modifiers.hp}
						/>
					</Field.Field>
					<Field.Field>
						<Field.FieldLabel for="misc-mp">Misc MP</Field.FieldLabel>
						<Input
							id="misc-mp"
							type="number"
							class="font-mono"
							bind:value={build.misc_modifiers.mp}
						/>
					</Field.Field>
					<Field.Field>
						<Field.FieldLabel for="misc-ref">Misc Ref</Field.FieldLabel>
						<Input
							id="misc-ref"
							type="number"
							class="font-mono"
							bind:value={build.misc_modifiers.ref}
						/>
					</Field.Field>
					<Field.Field>
						<Field.FieldLabel for="misc-fort">Misc Fort</Field.FieldLabel>
						<Input
							id="misc-fort"
							type="number"
							class="font-mono"
							bind:value={build.misc_modifiers.fort}
						/>
					</Field.Field>
					<Field.Field>
						<Field.FieldLabel for="misc-will">Misc Will</Field.FieldLabel>
						<Input
							id="misc-will"
							type="number"
							class="font-mono"
							bind:value={build.misc_modifiers.will}
						/>
					</Field.Field>
					<Field.Field>
						<Field.FieldLabel for="misc-bt">Misc Break</Field.FieldLabel>
						<Input
							id="misc-bt"
							type="number"
							class="font-mono"
							bind:value={build.misc_modifiers.break_threshold}
						/>
					</Field.Field>
				</Field.FieldGroup>
			</div>
		</Card.Content>
	</Card.Root>
{:else}
	<Card.Root
		class="builder-step-card-fill gap-3 rounded-2xl border-border/80 py-3.5 sm:gap-4 sm:py-5"
	>
		<Card.Header class="shrink-0 pb-0">
			<div class="flex flex-wrap items-center justify-between gap-2">
				<Card.Title class="font-serif text-base font-bold sm:text-lg">
					Step 6: Select Trained Skills
				</Card.Title>
				<div class="flex flex-wrap items-center gap-1.5">
					<Badge
						variant={sheet.skills.slots_remaining === 0
							? 'default'
							: sheet.skills.slots_remaining > 0
								? 'secondary'
								: 'destructive'}
						class="font-mono"
					>
						Trained: {sheet.skills.slots_used} / {sheet.skills.slots_total}
					</Badge>
					{#if sheet.skills.focus_slots_total > 0}
						<Badge variant="outline" class="font-mono">
							Skill Focus (+5): {sheet.skills.focus_slots_used} / {sheet.skills.focus_slots_total}
						</Badge>
					{/if}
				</div>
			</div>
		</Card.Header>

		<Card.Content class="flex min-h-0 flex-1 flex-col gap-2.5 sm:gap-3">
			<div class="flex shrink-0 flex-wrap items-center justify-between gap-2">
				<InputGroup.Root class="min-w-40 flex-1 sm:max-w-md">
					<InputGroup.Addon align="inline-start">
						<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
					</InputGroup.Addon>
					<InputGroup.Input
						type="search"
						placeholder="Search skills by name or attribute..."
						bind:value={skillSearch}
						aria-label="Search skills"
					/>
				</InputGroup.Root>

				<Toggle
					variant="outline"
					size="sm"
					class="shrink-0"
					pressed={skillOnlyClass}
					onPressedChange={(v) => (skillOnlyClass = v)}
				>
					<span class="sm:hidden">{skillOnlyClass ? 'Class Only' : 'All Skills'}</span>
					<span class="hidden sm:inline">
						{skillOnlyClass ? 'Showing Class Skills' : 'Showing All Skills'}
					</span>
				</Toggle>
			</div>

			<ScrollArea.Root type="auto" orientation="vertical" class="builder-step-scroll-pane">
				<div class="grid grid-cols-1 gap-2 p-0.5 sm:grid-cols-2">
					{#each filteredSkills as sk (sk.name)}
						<div
							class={cn(
								'flex flex-col justify-between gap-1.5 rounded-xl border p-2.5 transition-colors',
								sk.trained
									? 'border-primary bg-primary/10'
									: 'border-border bg-card hover:bg-muted/30'
							)}
						>
							<div class="flex items-start justify-between gap-2">
								<div class="flex min-w-0 flex-col gap-0.5">
									<div class="flex flex-wrap items-center gap-1">
										<button
											type="button"
											onclick={() => onInspectSkill(sk)}
											class="text-left text-xs font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
										>
											{sk.name}
										</button>
										<Badge variant="outline" class="h-4 px-1.5 font-mono text-[10px]">
											{sk.attribute}
										</Badge>
										{#if sk.class_skill}
											<Badge variant="secondary" class="h-4 px-1.5 text-[10px]">Class</Badge>
										{/if}
										{#if sk.trained_only}
											<Badge variant="outline" class="h-4 px-1.5 text-[10px]">Trained Only</Badge>
										{/if}
									</div>
									<span class="line-clamp-1 text-[11px] text-muted-foreground">
										{sk.description}
									</span>
								</div>

								<div class="flex shrink-0 items-center gap-1.5">
									<span class="font-mono text-base font-bold text-foreground">
										{formatSignedModifier(sk.modifier)}
									</span>
								</div>
							</div>

							<div class="flex flex-wrap items-center justify-between gap-1.5">
								<span class="font-mono text-[10px] text-muted-foreground">
									1/2 Lv (+{sk.breakdown.half_level}) · Attr ({formatSignedModifier(
										sk.breakdown.attribute_mod
									)})
									{#if sk.trained}
										· +5
									{/if}
									{#if sk.focused}
										· Focus +5
									{/if}
									{#if sk.breakdown.racial_bonus}
										· Race +{sk.breakdown.racial_bonus}
									{/if}
									{#if sk.breakdown.talent_bonus}
										· Talent +{sk.breakdown.talent_bonus}
									{/if}
									{#if sk.breakdown.technick_bonus}
										· Effect +{sk.breakdown.technick_bonus}
									{/if}
								</span>

								<div class="flex items-center gap-1">
									{#if sk.trained && sheet.skills.focus_slots_total > 0}
										<Button
											type="button"
											variant={sk.focused ? 'default' : 'outline'}
											size="xs"
											onclick={() => onToggleFocusedSkill(sk.name)}
										>
											{sk.focused ? 'Focused (+5)' : 'Focus'}
										</Button>
									{/if}
									<Button
										type="button"
										variant={sk.trained ? 'default' : 'outline'}
										size="xs"
										disabled={!sk.class_skill && !sk.trained}
										onclick={() => onToggleTrainedSkill(sk.name)}
									>
										{sk.trained ? 'Trained (+5)' : 'Train'}
									</Button>
								</div>
							</div>
						</div>
					{/each}
				</div>
			</ScrollArea.Root>
		</Card.Content>
	</Card.Root>
{/if}
