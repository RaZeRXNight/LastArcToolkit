<script module lang="ts">
	export interface BuilderStepDef {
		step: number;
		id: string;
		short: string;
		label: string;
		title: string;
	}

	export const BUILDER_STEPS: readonly BuilderStepDef[] = [
		{
			step: 1,
			id: 'generate',
			short: '1. Generate',
			label: 'Generate',
			title: 'Generate Attributes'
		},
		{ step: 2, id: 'race', short: '2. Race', label: 'Race', title: 'Select Your Race' },
		{
			step: 3,
			id: 'class',
			short: '3. Class',
			label: 'Class',
			title: 'Choose Your Class & Multiclassing'
		},
		{ step: 4, id: 'assign', short: '4. Assign', label: 'Assign', title: 'Assign Attributes' },
		{
			step: 5,
			id: 'stats',
			short: '5. Statistics',
			label: 'Statistics',
			title: 'Calculate Statistics'
		},
		{ step: 6, id: 'skills', short: '6. Skills', label: 'Skills', title: 'Select Skills' },
		{
			step: 7,
			id: 'technicks',
			short: '7. Technicks',
			label: 'Technicks',
			title: 'Select Technicks'
		},
		{ step: 8, id: 'talents', short: '8. Talents', label: 'Talents', title: 'Select a Talent' },
		{
			step: 9,
			id: 'equipment',
			short: '9. Equipment',
			label: 'Equipment',
			title: 'Starting Equipment'
		},
		{ step: 10, id: 'finish', short: '10. Finish', label: 'Finish', title: 'Finishing Touches' }
	];

	export interface StepBadgeMeta {
		text: string;
		tone: 'muted' | 'primary' | 'accent' | 'warning';
		done: boolean;
	}
</script>

<script lang="ts">
	import type {
		CharacterBuildData,
		ClassOption,
		ComputedCharacterSheet,
		RaceOption
	} from '#lib/characters/types.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import { cn } from '#lib/utils.js';
	import {
		ArrowLeft01Icon,
		ArrowRight01Icon,
		CheckmarkCircle02Icon,
		Tick02Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

	interface Props {
		currentStep: number;
		build: CharacterBuildData;
		sheet: ComputedCharacterSheet;
		selectedRace: RaceOption | null;
		selectedClass: ClassOption | null;
		onSelectStep: (step: number) => void;
		embedded?: boolean;
		canGoPrevious?: boolean;
		nextStepLabel?: string | null;
		saving?: boolean;
		onPrevious?: () => void;
		onNextOrFinish?: () => void;
	}

	let {
		currentStep,
		build,
		sheet,
		selectedRace,
		selectedClass,
		onSelectStep,
		embedded = false,
		canGoPrevious = false,
		nextStepLabel = null,
		saving = false,
		onPrevious,
		onNextOrFinish
	}: Props = $props();

	let stepMeta = $derived.by<Record<number, StepBadgeMeta>>(() => {
		const methodShort =
			build.attribute_method === 'standard_array'
				? 'Array'
				: build.attribute_method === 'point_buy'
					? `${sheet.attribute_generation.point_buy.remaining}pt`
					: build.attribute_method === 'rolling'
						? 'Rolled'
						: 'Manual';

		const skillsRemaining = sheet.skills.slots_remaining;
		const techRemaining =
			Math.max(
				0,
				sheet.technicks.character_slots_total - sheet.technicks.character_selected.length
			) +
			Math.max(
				0,
				sheet.technicks.class_bonus_slots_total - sheet.technicks.class_bonus_selected.length
			);
		const talentsRemaining = Math.max(0, sheet.talents.slots_total - sheet.talents.selected.length);
		const milestonesLeft = Math.max(
			0,
			sheet.attribute_generation.level_increases_allowed -
				sheet.attribute_generation.level_increases_used
		);

		return {
			1: { text: methodShort, tone: 'muted', done: true },
			2: {
				text: selectedRace?.name ?? 'Pick',
				tone: selectedRace ? 'muted' : 'warning',
				done: Boolean(selectedRace)
			},
			3: {
				text: selectedClass ? `Lv ${sheet.level}` : 'Pick',
				tone: selectedClass ? 'primary' : 'warning',
				done: Boolean(selectedClass)
			},
			4: {
				text: milestonesLeft > 0 ? `+${milestonesLeft} lv` : 'Done',
				tone: milestonesLeft > 0 ? 'accent' : 'muted',
				done: milestonesLeft === 0
			},
			5: { text: 'Auto', tone: 'muted', done: true },
			6: {
				text:
					skillsRemaining > 0
						? `${skillsRemaining} left`
						: skillsRemaining < 0
							? `Over ${Math.abs(skillsRemaining)}`
							: 'Done',
				tone: skillsRemaining > 0 ? 'accent' : skillsRemaining < 0 ? 'warning' : 'muted',
				done: skillsRemaining === 0
			},
			7: {
				text: techRemaining > 0 ? `${techRemaining} pick` : 'Done',
				tone: techRemaining > 0 ? 'accent' : 'muted',
				done: techRemaining === 0
			},
			8: {
				text: talentsRemaining > 0 ? `${talentsRemaining} pick` : 'Done',
				tone: talentsRemaining > 0 ? 'accent' : 'muted',
				done: talentsRemaining === 0
			},
			9: {
				text: `${sheet.equipment.gold_remaining} gp`,
				tone: sheet.equipment.gold_remaining < 0 ? 'warning' : 'muted',
				done: sheet.equipment.items.length > 0
			},
			10: {
				text: build.name.trim() ? 'Ready' : 'Name',
				tone: build.name.trim() ? 'muted' : 'accent',
				done: Boolean(build.name.trim())
			}
		};
	});
</script>

{#snippet stepList()}
	<nav aria-label="Character Builder Steps" class="flex flex-col gap-1">
		{#each BUILDER_STEPS as s (s.step)}
			{@const isActive = currentStep === s.step}
			{@const meta = stepMeta[s.step]}
			<button
				type="button"
				aria-current={isActive ? 'step' : undefined}
				onclick={() => onSelectStep(s.step)}
				class={cn(
					'flex min-h-10 w-full items-center justify-between gap-2 rounded-xl border px-3 py-2 text-left text-xs transition-colors',
					isActive
						? 'border-primary/70 bg-muted/70 font-bold text-foreground shadow-2xs'
						: 'border-transparent text-muted-foreground hover:bg-muted/40 hover:text-foreground'
				)}
			>
				<span class="flex min-w-0 items-center gap-2">
					{#if isActive}
						<span
							aria-hidden="true"
							class="flex size-4 shrink-0 items-center justify-center rounded-full border border-primary bg-primary/15"
						>
							<span class="size-1.5 rounded-full bg-primary"></span>
						</span>
					{:else if meta.done}
						<HugeiconsIcon
							icon={CheckmarkCircle02Icon}
							strokeWidth={2}
							class="size-4 shrink-0 text-primary/75"
						/>
					{:else}
						<span
							aria-hidden="true"
							class="flex size-4 shrink-0 items-center justify-center rounded-full border border-border font-mono text-[9px] text-muted-foreground"
						>
							{s.step}
						</span>
					{/if}
					<span class="truncate">{s.short}</span>
				</span>

				<span
					class={cn(
						'max-w-20 shrink-0 truncate rounded-full px-1.5 py-0.5 font-mono text-[10px]',
						meta.tone === 'warning'
							? 'bg-destructive/15 font-semibold text-destructive'
							: meta.tone === 'accent'
								? 'bg-amber-500/15 font-semibold text-amber-700 dark:text-amber-300'
								: meta.tone === 'primary'
									? 'bg-primary/15 font-semibold text-primary'
									: 'text-muted-foreground'
					)}
				>
					{meta.text}
				</span>
			</button>
		{/each}
	</nav>
{/snippet}

{#if embedded}
	{@render stepList()}
{:else}
	<aside aria-label="Creation Steps Navigation" class="builder-step-rail-aside">
		<Card.Root
			class="flex max-h-full flex-col gap-0 overflow-hidden rounded-2xl border-border/80 p-3"
		>
			<div
				class="mb-2 shrink-0 px-2 text-[10px] font-bold tracking-wider text-muted-foreground uppercase"
			>
				Creation Steps
			</div>
			<div class="scroll-pane pr-0.5">
				{@render stepList()}
			</div>

			{#if onPrevious || onNextOrFinish}
				<div class="builder-tablet-step-nav">
					{#if onPrevious}
						<Button
							type="button"
							variant="outline"
							size="sm"
							class="h-auto min-h-9 w-full justify-center gap-1.5 py-1.5 text-center text-xs leading-snug font-semibold whitespace-normal"
							disabled={!canGoPrevious || saving}
							onclick={onPrevious}
						>
							<HugeiconsIcon icon={ArrowLeft01Icon} strokeWidth={2} data-icon="inline-start" />
							<span>Previous</span>
						</Button>
					{/if}

					{#if onNextOrFinish}
						<Button
							type="button"
							variant="default"
							size="sm"
							class="h-auto min-h-9 w-full justify-center gap-1.5 py-1.5 text-center text-xs leading-snug font-semibold whitespace-normal"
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
								<span>Finish &amp; Open</span>
							{/if}
						</Button>
					{/if}
				</div>
			{/if}
		</Card.Root>
	</aside>
{/if}
