<script lang="ts">
	import { ATTRIBUTES, ATTRIBUTE_ABBR, formatSignedModifier } from '#lib/characters/calculator.js';
	import type {
		CharacterBuildData,
		ClassOption,
		ComputedCharacterSheet,
		RaceOption
	} from '#lib/characters/types.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import { cn } from '#lib/utils.js';

	interface Props {
		build: CharacterBuildData;
		sheet: ComputedCharacterSheet;
		selectedRace: RaceOption | null;
		selectedClass: ClassOption | null;
	}

	let { build, sheet, selectedRace, selectedClass }: Props = $props();
</script>

<aside
	aria-label="Live Character Summary"
	class="sticky top-[calc(var(--nav-height)+1rem)] flex flex-col gap-4"
>
	<Card.Root class="border border-border/80">
		<Card.Header class="border-b border-border/60 pb-3">
			<div class="flex items-center justify-between gap-2">
				<Card.Title class="font-serif text-base font-bold">
					{build.name.trim() || 'Unnamed Hero'}
				</Card.Title>
				<Badge variant="default" class="font-mono">Lv {sheet.level}</Badge>
			</div>
			<Card.Description class="flex flex-wrap items-center gap-1.5 text-xs">
				<span>{selectedRace?.name ?? 'No Race'}</span>
				<span>·</span>
				<span>{sheet.class_summary ?? selectedClass?.name ?? 'No Class'}</span>
				<span>·</span>
				<span class="font-mono">Init 1{sheet.stats.init_die}</span>
			</Card.Description>
		</Card.Header>

		<Card.Content class="flex flex-col gap-3 pt-3">
			<!-- Vitals & Defences Grid -->
			<div class="grid grid-cols-3 gap-2 rounded-xl bg-muted/40 p-2.5 text-center">
				<div class="flex flex-col">
					<span class="text-[10px] font-semibold text-muted-foreground uppercase">HP</span>
					<span class="font-mono text-base font-bold text-foreground">
						{sheet.stats.max_hp}
					</span>
				</div>
				<div class="flex flex-col">
					<span class="text-[10px] font-semibold text-muted-foreground uppercase">MP</span>
					<span class="font-mono text-base font-bold text-foreground">
						{sheet.stats.max_mp}
					</span>
				</div>
				<div class="flex flex-col">
					<span class="text-[10px] font-semibold text-muted-foreground uppercase">Break</span>
					<span class="font-mono text-base font-bold text-foreground">
						{sheet.stats.break_threshold}
					</span>
				</div>
				<div class="flex flex-col">
					<span class="text-[10px] font-semibold text-muted-foreground uppercase">Reflex</span>
					<span class="font-mono text-sm font-bold text-foreground">
						{sheet.stats.defences.ref}
					</span>
				</div>
				<div class="flex flex-col">
					<span class="text-[10px] font-semibold text-muted-foreground uppercase">Fortitude</span>
					<span class="font-mono text-sm font-bold text-foreground">
						{sheet.stats.defences.fort}
					</span>
				</div>
				<div class="flex flex-col">
					<span class="text-[10px] font-semibold text-muted-foreground uppercase">Will</span>
					<span class="font-mono text-sm font-bold text-foreground">
						{sheet.stats.defences.will}
					</span>
				</div>
			</div>

			<!-- Attributes 3x2 Grid -->
			<div class="grid grid-cols-3 gap-1.5">
				{#each ATTRIBUTES as attrKey (attrKey)}
					{@const d = sheet.attributes_detail[attrKey]}
					<div
						class="flex flex-col items-center rounded-lg border border-border/60 bg-background/60 p-1.5"
					>
						<span class="font-mono text-[10px] font-bold text-muted-foreground">
							{ATTRIBUTE_ABBR[attrKey]}
						</span>
						<span class="font-mono text-xs font-bold text-foreground">
							{d.final}
							<span class="text-primary">({formatSignedModifier(d.modifier)})</span>
						</span>
					</div>
				{/each}
			</div>

			<Separator />

			<!-- Budgets Checklist -->
			<div class="flex flex-col gap-1.5 text-xs">
				<div class="flex items-center justify-between">
					<span class="text-muted-foreground">Trained Skills</span>
					<span class="font-mono font-semibold text-foreground">
						{sheet.skills.slots_used} / {sheet.skills.slots_total}
					</span>
				</div>
				<div class="flex items-center justify-between">
					<span class="text-muted-foreground">Character Technicks</span>
					<span class="font-mono font-semibold text-foreground">
						{sheet.technicks.character_selected.length} / {sheet.technicks.character_slots_total}
					</span>
				</div>
				{#if sheet.technicks.class_bonus_slots_total > 0}
					<div class="flex items-center justify-between">
						<span class="text-muted-foreground">Class Bonus Technicks</span>
						<span class="font-mono font-semibold text-foreground">
							{sheet.technicks.class_bonus_selected.length} / {sheet.technicks
								.class_bonus_slots_total}
						</span>
					</div>
				{/if}
				<div class="flex items-center justify-between">
					<span class="text-muted-foreground">Class Talents</span>
					<span class="font-mono font-semibold text-foreground">
						{sheet.talents.selected.length} / {sheet.talents.slots_total}
					</span>
				</div>
				<div class="flex items-center justify-between">
					<span class="text-muted-foreground">Gold Remaining</span>
					<span class="font-mono font-semibold text-foreground">
						{sheet.equipment.gold_remaining} gp
					</span>
				</div>
				<div class="flex items-center justify-between">
					<span class="text-muted-foreground">Speed / Hero Points</span>
					<span class="font-mono font-semibold text-foreground">
						{sheet.stats.speed} sq · {sheet.stats.hero_points_max} HP/day
					</span>
				</div>
			</div>

			<Separator />

			<!-- Experience Progress -->
			<div class="flex flex-col gap-1.5 text-xs">
				<div class="flex items-center justify-between gap-2">
					<span class="text-muted-foreground">Experience</span>
					<span
						class={cn(
							'font-mono font-semibold',
							sheet.progression.can_level_up
								? 'text-amber-600 dark:text-amber-400'
								: 'text-foreground'
						)}
					>
						{#if sheet.progression.next_level_xp !== null}
							{sheet.progression.xp_current.toLocaleString()} / {sheet.progression.next_level_xp.toLocaleString()}
							XP
						{:else}
							{sheet.progression.xp_current.toLocaleString()} XP · Max
						{/if}
					</span>
				</div>
				<div class="h-1.5 w-full overflow-hidden rounded-full bg-muted">
					<div
						class={cn(
							'h-full rounded-full transition-all',
							sheet.progression.can_level_up ? 'bg-amber-500' : 'bg-amber-500/80'
						)}
						style:width={`${sheet.progression.progress_percent}%`}
					></div>
				</div>
				{#if sheet.progression.can_level_up}
					<div
						class="rounded-lg border border-amber-500/40 bg-amber-500/10 px-2 py-1 text-[11px] font-semibold text-amber-700 dark:text-amber-300"
					>
						Level Up ready → Lv {sheet.progression.eligible_level}
					</div>
				{/if}
			</div>
		</Card.Content>
	</Card.Root>
</aside>
