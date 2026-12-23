<script lang="ts">
	import { ATTRIBUTES, ATTRIBUTE_ABBR, formatSignedModifier } from '#lib/characters/calculator.js';
	import type {
		CharacterBuildData,
		ClassOption,
		ComputedCharacterSheet,
		RaceOption
	} from '#lib/characters/types.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import { cn } from '#lib/utils.js';
	import { ArrowLeft01Icon, ArrowRight01Icon, Tick02Icon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

	interface Props {
		build: CharacterBuildData;
		sheet: ComputedCharacterSheet;
		selectedRace: RaceOption | null;
		selectedClass: ClassOption | null;
		canGoPrevious?: boolean;
		nextStepLabel?: string | null;
		saving?: boolean;
		embedded?: boolean;
		onPrevious?: () => void;
		onNextOrFinish?: () => void;
	}

	let {
		build,
		sheet,
		selectedRace,
		selectedClass,
		canGoPrevious = false,
		nextStepLabel = null,
		saving = false,
		embedded = false,
		onPrevious,
		onNextOrFinish
	}: Props = $props();
</script>

{#snippet summaryBody()}
	<div class="flex flex-col gap-3.5">
		{#if !embedded}
			<div class="flex items-center justify-between gap-2 border-b border-border/60 pb-2.5">
				<div class="flex min-w-0 flex-col">
					<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
						Live Summary
					</span>
					<span class="truncate font-serif text-base font-bold text-foreground">
						{build.name.trim() || 'Unnamed Hero'}
					</span>
				</div>
				<Badge variant="outline" class="shrink-0 font-mono text-[11px]">
					Init 1{sheet.stats.init_die}
				</Badge>
			</div>
			<div class="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
				<Badge variant="default" class="font-mono text-[10px]">Lv {sheet.level}</Badge>
				<span>{selectedRace?.name ?? 'No Race'}</span>
				<span>·</span>
				<span class="truncate">{sheet.class_summary ?? selectedClass?.name ?? 'No Class'}</span>
			</div>
		{/if}

		<!-- Vitals & Defences 3x2 Tiles -->
		<div class="grid grid-cols-3 gap-2 text-center">
			<div class="flex flex-col rounded-xl border border-border/70 bg-muted/30 p-2">
				<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">HP</span>
				<span class="font-mono text-base font-bold text-primary tabular-nums">
					{sheet.stats.max_hp}
				</span>
			</div>
			<div class="flex flex-col rounded-xl border border-border/70 bg-muted/30 p-2">
				<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">MP</span>
				<span class="font-mono text-base font-bold text-teal-600 tabular-nums dark:text-teal-400">
					{sheet.stats.max_mp}
				</span>
			</div>
			<div class="flex flex-col rounded-xl border border-border/70 bg-muted/30 p-2">
				<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
					Break
				</span>
				<span class="font-mono text-base font-bold text-foreground tabular-nums">
					{sheet.stats.break_threshold}
				</span>
			</div>
			<div class="flex flex-col rounded-xl border border-border/70 bg-muted/30 p-2">
				<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
					Ref
				</span>
				<span class="font-mono text-sm font-bold text-foreground tabular-nums">
					{sheet.stats.defences.ref}
				</span>
			</div>
			<div class="flex flex-col rounded-xl border border-border/70 bg-muted/30 p-2">
				<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
					Fort
				</span>
				<span class="font-mono text-sm font-bold text-foreground tabular-nums">
					{sheet.stats.defences.fort}
				</span>
			</div>
			<div class="flex flex-col rounded-xl border border-border/70 bg-muted/30 p-2">
				<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
					Will
				</span>
				<span class="font-mono text-sm font-bold text-foreground tabular-nums">
					{sheet.stats.defences.will}
				</span>
			</div>
		</div>

		<!-- Attributes 3x2 Grid -->
		<div class="grid grid-cols-3 gap-1.5">
			{#each ATTRIBUTES as attrKey (attrKey)}
				{@const d = sheet.attributes_detail[attrKey]}
				<div
					class="flex flex-col items-center rounded-xl border border-border/60 bg-background/70 px-1.5 py-2"
				>
					<span class="font-mono text-[10px] font-bold text-muted-foreground">
						{ATTRIBUTE_ABBR[attrKey]}
					</span>
					<span class="font-mono text-xs font-bold text-foreground tabular-nums">
						{d.final}
						<span class="text-primary">({formatSignedModifier(d.modifier)})</span>
					</span>
				</div>
			{/each}
		</div>

		<Separator />

		<!-- Build Budgets -->
		<div class="flex flex-col gap-1.5 text-xs">
			<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
				Build Budgets
			</span>
			<div class="flex items-center justify-between">
				<span class="text-muted-foreground">Skill Ranks</span>
				<span class="font-mono font-semibold text-foreground tabular-nums">
					{sheet.skills.slots_used} / {sheet.skills.slots_total}
				</span>
			</div>
			<div class="flex items-center justify-between">
				<span class="text-muted-foreground">Character Technicks</span>
				<span class="font-mono font-semibold text-foreground tabular-nums">
					{sheet.technicks.character_selected.length} / {sheet.technicks.character_slots_total}
				</span>
			</div>
			{#if sheet.technicks.class_bonus_slots_total > 0}
				<div class="flex items-center justify-between">
					<span class="text-muted-foreground">Class Bonus Technicks</span>
					<span class="font-mono font-semibold text-foreground tabular-nums">
						{sheet.technicks.class_bonus_selected.length} / {sheet.technicks
							.class_bonus_slots_total}
					</span>
				</div>
			{/if}
			<div class="flex items-center justify-between">
				<span class="text-muted-foreground">Talents</span>
				<span class="font-mono font-semibold text-foreground tabular-nums">
					{sheet.talents.selected.length} / {sheet.talents.slots_total}
				</span>
			</div>
			<div class="flex items-center justify-between">
				<span class="text-muted-foreground">Gold Remaining</span>
				<span class="font-mono font-semibold text-foreground tabular-nums">
					{sheet.equipment.gold_remaining} gp
				</span>
			</div>
			<div class="flex items-center justify-between">
				<span class="text-muted-foreground">Speed / Hero Pts</span>
				<span class="font-mono font-semibold text-foreground tabular-nums">
					{sheet.stats.speed} sq · {sheet.stats.hero_points_max}/day
				</span>
			</div>
		</div>

		<Separator />

		<!-- XP Progress -->
		<div class="flex flex-col gap-1.5 text-xs">
			<div class="flex items-center justify-between gap-2">
				<span class="text-muted-foreground">XP</span>
				<span
					class={cn(
						'font-mono font-semibold tabular-nums',
						sheet.progression.can_level_up
							? 'text-amber-600 dark:text-amber-400'
							: 'text-foreground'
					)}
				>
					{#if sheet.progression.next_level_xp !== null}
						{sheet.progression.xp_current.toLocaleString()} / {sheet.progression.next_level_xp.toLocaleString()}
					{:else}
						{sheet.progression.xp_current.toLocaleString()} · Max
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
	</div>
{/snippet}

{#if embedded}
	{@render summaryBody()}
{:else}
	<aside
		aria-label="Live Character Summary"
		class="hidden lg:flex lg:h-full lg:min-h-0 lg:flex-col"
	>
		<Card.Root
			class="flex max-h-full flex-col gap-0 overflow-hidden rounded-2xl border-border/80 p-4"
		>
			<div class="min-h-0 flex-1 overflow-y-auto overscroll-contain pr-0.5">
				{@render summaryBody()}
			</div>

			{#if onPrevious || onNextOrFinish}
				<div class="mt-3.5 flex shrink-0 flex-col gap-2 border-t border-border/60 pt-3">
					{#if onPrevious}
						<Button
							type="button"
							variant="outline"
							class="h-auto min-h-10 w-full justify-center gap-2 py-2 text-center leading-snug font-semibold whitespace-normal"
							disabled={!canGoPrevious || saving}
							onclick={onPrevious}
						>
							<HugeiconsIcon icon={ArrowLeft01Icon} strokeWidth={2} data-icon="inline-start" />
							<span>Previous Step</span>
						</Button>
					{/if}

					{#if onNextOrFinish}
						<Button
							type="button"
							variant="default"
							class="h-auto min-h-10 w-full justify-center gap-2 py-2 text-center leading-snug font-semibold whitespace-normal"
							disabled={saving}
							onclick={onNextOrFinish}
						>
							{#if saving}
								<Spinner data-icon="inline-start" />
								<span>Saving...</span>
							{:else if nextStepLabel}
								<span>Next: {nextStepLabel}</span>
								<HugeiconsIcon icon={ArrowRight01Icon} strokeWidth={2} data-icon="inline-end" />
							{:else}
								<HugeiconsIcon icon={Tick02Icon} strokeWidth={2} data-icon="inline-start" />
								<span>Finish &amp; Open Sheet</span>
							{/if}
						</Button>
					{/if}
				</div>
			{/if}
		</Card.Root>
	</aside>
{/if}
