<script lang="ts">
	import type { BreakGaugePenalties } from '#lib/characters/calculator.js';
	import type {
		CharacterFullRecord,
		ClassOption,
		ComputedCharacterSheet,
		RaceOption
	} from '#lib/characters/types.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as ScrollArea from '#lib/components/ui/scroll-area/index.js';
	import { cn } from '#lib/utils.js';
	import { resolve } from '$app/paths';
	import {
		FavouriteIcon,
		Moon02Icon,
		PencilEdit02Icon,
		Settings02Icon,
		SparklesIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

	export type SheetSection =
		| 'combat'
		| 'actions'
		| 'skills'
		| 'equipment'
		| 'talents_technicks'
		| 'magick'
		| 'aeons'
		| 'bio';

	interface Props {
		character: CharacterFullRecord;
		sheet: ComputedCharacterSheet;
		selectedRace: RaceOption | null;
		selectedClass: ClassOption | null;
		builderQueryString: string;
		canEdit: boolean;
		saving: boolean;
		syncLabel: string;
		isOffline: boolean;
		isCloudSynced: boolean;
		breakPenalties: BreakGaugePenalties;
		effectiveSpeed: number;
		effectiveDefences: { ref: number; fort: number; will: number };
		onInspectRace: () => void;
		onInspectClass: (classId?: number | null, className?: string | null) => void;
		onTriggerFullRest: () => void;
		onOpenSettings: () => void;
		onAdjustHp: (delta: number) => void;
		onTriggerSecondWind: () => void;
		onAdjustMp: (delta: number) => void;
		onCycleHeroPoints: () => void;
		onSetBreakGauge: (step: number) => void;
		onOpenHpSheet: () => void;
		onOpenMpSheet: () => void;
		onOpenBreakSheet: () => void;
		onOpenXpSheet: () => void;
		onOpenEquipageTab: () => void;
	}

	let {
		character,
		sheet,
		selectedRace,
		selectedClass,
		builderQueryString,
		canEdit,
		saving,
		syncLabel,
		isOffline,
		isCloudSynced,
		breakPenalties,
		effectiveSpeed,
		effectiveDefences,
		onInspectRace,
		onInspectClass,
		onTriggerFullRest,
		onOpenSettings,
		onAdjustHp,
		onTriggerSecondWind,
		onAdjustMp,
		onCycleHeroPoints,
		onSetBreakGauge,
		onOpenHpSheet,
		onOpenMpSheet,
		onOpenBreakSheet,
		onOpenXpSheet,
		onOpenEquipageTab
	}: Props = $props();

	let hpPercent = $derived(
		Math.min(100, Math.round((sheet.play_state.hp_current / Math.max(1, sheet.stats.max_hp)) * 100))
	);
	let mpPercent = $derived(
		sheet.stats.max_mp > 0
			? Math.min(100, Math.round((sheet.play_state.mp_current / sheet.stats.max_mp) * 100))
			: 0
	);
	let secondWindRemaining = $derived(
		Math.max(0, sheet.stats.second_wind_uses - sheet.play_state.second_wind_used)
	);
	let primaryClassName = $derived.by(() => {
		const starting = sheet.classes.find((c) => c.is_starting);
		return starting?.class_name ?? character.class_name ?? sheet.class_name ?? null;
	});
	let heroPointSlots = $derived(
		Array.from({ length: Math.min(6, Math.max(0, sheet.stats.hero_points_max)) }, (_, i) => i)
	);
</script>

<!-- Desktop 4-Col Ledger (viewport-fitted with internal scroll when needed) -->
<aside aria-label="Character Ledger & Vitals" class="sheet-sidebar">
	<ScrollArea.Root orientation="vertical" class="min-h-0 flex-1 overflow-hidden pe-2">
		<div class="flex min-w-0 flex-col gap-3.5 pb-1">
			<!-- CARD 1: IDENTITY CARD -->
			<Card.Root class="rounded-xl border-border/80 p-4">
				<div class="flex flex-col gap-3">
					<div class="flex items-start justify-between gap-2">
						<div class="min-w-0 flex-1">
							<h1 class="font-serif text-2xl leading-tight font-bold break-words text-foreground">
								{character.name}
							</h1>
							<p class="mt-0.5 text-xs leading-relaxed text-muted-foreground">
								{#if character.race_name || sheet.race_name}
									{#if selectedRace}
										<button
											type="button"
											onclick={onInspectRace}
											class="font-semibold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary"
										>
											{character.race_name ?? sheet.race_name}
										</button>
									{:else}
										<span class="font-semibold text-foreground">
											{character.race_name ?? sheet.race_name}
										</span>
									{/if}
								{/if}
								{#if (character.race_name || sheet.race_name) && sheet.bio.ethos}
									<span> · </span>
								{/if}
								{#if sheet.bio.ethos}
									<span>Ethos: {sheet.bio.ethos}</span>
								{/if}
							</p>
						</div>

						<div class="flex shrink-0 flex-col items-end gap-1">
							<Badge
								variant="default"
								class="rounded-full px-2.5 py-0.5 font-mono text-xs font-bold tabular-nums"
							>
								Lv {sheet.level}
							</Badge>
							{#if sheet.progression.can_level_up}
								<button
									type="button"
									onclick={onOpenXpSheet}
									class="level-up-pill text-[10px]"
									title={`Enough XP to reach Level ${sheet.progression.eligible_level}`}
								>
									<HugeiconsIcon icon={SparklesIcon} strokeWidth={2} class="size-3 shrink-0" />
									<span>Level Up!</span>
								</button>
							{/if}
						</div>
					</div>

					<!-- Class & Campaign Chips -->
					<div class="flex flex-wrap items-center gap-1.5">
						{#if sheet.is_multiclass && sheet.classes.length > 1}
							{#each sheet.classes as clsEntry, idx (`cls-${clsEntry.class_id ?? clsEntry.class_name}-${idx}`)}
								<button
									type="button"
									onclick={() => onInspectClass(clsEntry.class_id, clsEntry.class_name)}
									class={cn(
										'inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold transition-colors',
										clsEntry.is_starting
											? 'border-secondary bg-secondary/10 text-secondary hover:bg-secondary/20 dark:border-accent dark:text-accent'
											: 'border-border bg-muted/50 text-muted-foreground hover:border-primary/50 hover:text-foreground'
									)}
								>
									{clsEntry.class_name}
									{clsEntry.level}{clsEntry.is_starting ? ' (Primary)' : ''}
								</button>
							{/each}
						{:else if character.class_name || sheet.class_name}
							{#if selectedClass}
								<button
									type="button"
									onclick={() => onInspectClass(selectedClass.id, selectedClass.name)}
									class="inline-flex items-center rounded-full border border-secondary bg-secondary/10 px-2.5 py-0.5 text-[11px] font-semibold text-secondary transition-colors hover:bg-secondary/20 dark:border-accent dark:text-accent"
								>
									{character.class_name ?? sheet.class_name}
								</button>
							{:else}
								<span
									class="inline-flex items-center rounded-full border border-secondary bg-secondary/10 px-2.5 py-0.5 text-[11px] font-semibold text-secondary dark:border-accent dark:text-accent"
								>
									{character.class_name ?? sheet.class_name}
								</span>
							{/if}
						{/if}

						{#each character.campaigns ?? [] as camp (camp.campaign_id)}
							<a
								href={resolve(`/campaigns?id=${encodeURIComponent(camp.campaign_id)}`)}
								class="inline-flex items-center rounded-full border border-primary/40 bg-primary/10 px-2.5 py-0.5 text-[11px] font-semibold text-primary hover:bg-primary/20"
							>
								{camp.name ?? 'Campaign'}
							</a>
						{/each}
					</div>

					<!-- Character Actions (below classes) -->
					<div class="flex flex-col gap-2">
						{#if canEdit && sheet.progression.can_level_up}
							<Button
								variant="default"
								size="sm"
								disabled={saving}
								class={cn(
									'w-full justify-center bg-amber-500 font-semibold text-amber-950 hover:bg-amber-500/90',
									saving && 'pointer-events-none opacity-50'
								)}
								href={resolve(`/characters/builder?${builderQueryString}&level_up=1`)}
							>
								<HugeiconsIcon icon={SparklesIcon} strokeWidth={2} data-icon="inline-start" />
								<span>Level Up (Lv {sheet.progression.eligible_level})</span>
							</Button>
						{/if}

						{#if canEdit}
							<div class="grid grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)] gap-1.5">
								<Button
									variant={sheet.progression.can_level_up ? 'outline' : 'default'}
									size="sm"
									disabled={saving}
									class={cn(
										'w-full justify-center px-2.5 text-xs',
										saving && 'pointer-events-none opacity-50'
									)}
									href={resolve(`/characters/builder?${builderQueryString}`)}
								>
									<HugeiconsIcon icon={PencilEdit02Icon} strokeWidth={2} data-icon="inline-start" />
									<span class="truncate">Edit in Builder</span>
								</Button>

								<Button
									type="button"
									variant="secondary"
									size="sm"
									disabled={saving}
									class="w-full justify-center px-2.5 text-xs"
									onclick={onTriggerFullRest}
								>
									<HugeiconsIcon icon={Moon02Icon} strokeWidth={2} data-icon="inline-start" />
									<span class="truncate">Full Rest</span>
								</Button>
							</div>
						{:else}
							<Badge variant="outline" class="w-fit rounded-full text-[11px]">
								Party View (Read-Only)
							</Badge>
						{/if}

						<Button
							type="button"
							variant="outline"
							size="sm"
							class="w-full justify-between px-3 text-xs"
							onclick={onOpenSettings}
							title={saving ? 'Saving changes...' : syncLabel}
						>
							<span class="inline-flex min-w-0 items-center gap-1.5">
								<HugeiconsIcon icon={Settings02Icon} strokeWidth={2} class="size-3.5 shrink-0" />
								<span class="truncate">Character Settings</span>
							</span>
							<span
								aria-hidden="true"
								class={cn(
									'size-2 shrink-0 rounded-full',
									saving
										? 'animate-pulse bg-amber-500'
										: isOffline
											? 'bg-amber-500'
											: isCloudSynced
												? 'bg-teal-500'
												: 'bg-muted-foreground/60'
								)}
							></span>
						</Button>
					</div>

					{#if breakPenalties.is_broken || breakPenalties.single_action_only || breakPenalties.half_speed}
						<div class="flex flex-wrap items-center gap-1">
							{#if breakPenalties.is_broken}
								<Badge variant="destructive" class="h-5 px-2 font-mono text-[10px]">
									Broken · Helpless
								</Badge>
							{:else}
								{#if breakPenalties.half_speed}
									<Badge variant="destructive" class="h-5 px-2 font-mono text-[10px]"
										>Half Speed</Badge
									>
								{/if}
								{#if breakPenalties.single_action_only}
									<Badge variant="destructive" class="h-5 px-2 font-mono text-[10px]">
										Single Action Only
									</Badge>
								{/if}
							{/if}
						</div>
					{/if}

					<!-- Speed & Initiative Footer -->
					<div
						class="flex flex-wrap items-center justify-between gap-2 border-t border-border/70 pt-2.5 font-mono text-xs tabular-nums"
					>
						<span
							class={cn(
								'text-muted-foreground',
								(breakPenalties.half_speed || breakPenalties.is_broken) &&
									'font-bold text-destructive'
							)}
							title={breakPenalties.is_broken
								? `Base ${sheet.stats.speed} sq (Broken: Helpless)`
								: breakPenalties.half_speed
									? `Base ${sheet.stats.speed} sq (Halved by Break Gauge ${breakPenalties.step})`
									: undefined}
						>
							Speed: <strong class="text-foreground">{effectiveSpeed} sq</strong>
							{#if sheet.stats.size}
								· {sheet.stats.size}
							{/if}
						</span>

						<span class="font-semibold text-secondary dark:text-accent">
							Init 1{sheet.stats.init_die}{sheet.is_multiclass && primaryClassName
								? ` (${primaryClassName})`
								: ''}
						</span>
					</div>

					{#if sheet.stats.special_senses && sheet.stats.special_senses !== 'None'}
						<p class="text-[11px] text-muted-foreground">
							Senses: <strong class="font-medium text-foreground"
								>{sheet.stats.special_senses}</strong
							>
						</p>
					{/if}
				</div>
			</Card.Root>

			<!-- CARD 2: VITALS (HP, MP, XP) -->
			<Card.Root class="rounded-xl border-border/80 p-4">
				<div class="flex flex-col gap-3.5">
					<!-- Hit Points -->
					<div class="flex flex-col gap-2">
						<div class="flex items-baseline justify-between gap-2">
							<button
								type="button"
								onclick={onOpenHpSheet}
								class="text-left text-[11px] font-bold tracking-wider text-muted-foreground uppercase transition-colors hover:text-primary"
							>
								Hit Points
							</button>
							<button
								type="button"
								onclick={onOpenHpSheet}
								class="font-mono text-xl leading-none font-bold text-primary tabular-nums underline decoration-primary/35 underline-offset-4 transition-colors hover:decoration-primary"
								title="Open Hit Points & Second Wind details"
							>
								{sheet.play_state.hp_current} / {sheet.stats.max_hp}
							</button>
						</div>

						<button
							type="button"
							onclick={onOpenHpSheet}
							aria-label="Manage Hit Points"
							class="h-2 w-full overflow-hidden rounded-full bg-muted text-left"
						>
							<div
								class="h-full rounded-full bg-primary transition-all"
								style:width={`${hpPercent}%`}
							></div>
						</button>

						{#if canEdit}
							<div class="flex flex-wrap items-center justify-between gap-2 pt-0.5">
								<div class="flex items-center gap-1">
									{#each [-5, -1, 1, 5] as delta (delta)}
										<button
											type="button"
											onclick={() => onAdjustHp(delta)}
											class={cn(
												'rounded-full border border-border bg-muted/40 px-2 py-0.5 font-mono text-xs font-semibold tabular-nums transition-colors',
												delta < 0
													? 'text-foreground hover:border-primary hover:text-primary'
													: 'text-foreground hover:border-teal-500 hover:text-teal-700 dark:hover:text-teal-400'
											)}
										>
											{delta > 0 ? `+${delta}` : delta}
										</button>
									{/each}
								</div>

								<button
									type="button"
									disabled={secondWindRemaining <= 0}
									onclick={onTriggerSecondWind}
									title={secondWindRemaining > 0
										? `Heal ${sheet.stats.second_wind_heal} HP (${secondWindRemaining}/${sheet.stats.second_wind_uses} uses left)`
										: 'No Second Wind uses remaining today'}
									class={cn(
										'inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-semibold tabular-nums transition-colors',
										secondWindRemaining > 0
											? 'bg-secondary text-secondary-foreground hover:opacity-90'
											: 'cursor-not-allowed bg-muted text-muted-foreground opacity-60'
									)}
								>
									<HugeiconsIcon icon={FavouriteIcon} strokeWidth={2} class="size-3.5 shrink-0" />
									<span>
										Second Wind · +{sheet.stats.second_wind_heal} ({secondWindRemaining}/{sheet
											.stats.second_wind_uses})
									</span>
								</button>
							</div>
						{/if}
					</div>

					<!-- Mana Points -->
					<div class="flex flex-col gap-1.5 border-t border-border/70 pt-3">
						<div class="flex items-center justify-between gap-2">
							<button
								type="button"
								onclick={onOpenMpSheet}
								class="text-left text-[11px] font-bold tracking-wider text-muted-foreground uppercase transition-colors hover:text-primary"
							>
								Mana Points
							</button>

							<div class="flex items-center gap-1.5">
								{#if canEdit}
									<button
										type="button"
										aria-label="Decrease Mana Points by 1"
										onclick={() => onAdjustMp(-1)}
										class="flex size-6 items-center justify-center rounded-full border border-border bg-muted/40 font-mono text-[11px] font-semibold text-foreground transition-colors hover:border-primary"
									>
										-1
									</button>
								{/if}
								<button
									type="button"
									onclick={onOpenMpSheet}
									class="font-mono text-sm font-bold text-teal-700 tabular-nums underline decoration-teal-500/40 underline-offset-4 hover:decoration-teal-500 dark:text-teal-400"
									title="Open Mana Points details"
								>
									{sheet.play_state.mp_current} / {sheet.stats.max_mp}
								</button>
								{#if canEdit}
									<button
										type="button"
										aria-label="Increase Mana Points by 1"
										onclick={() => onAdjustMp(1)}
										class="flex size-6 items-center justify-center rounded-full border border-border bg-muted/40 font-mono text-[11px] font-semibold text-foreground transition-colors hover:border-teal-500"
									>
										+1
									</button>
								{/if}
							</div>
						</div>

						<button
							type="button"
							onclick={onOpenMpSheet}
							aria-label="Manage Mana Points"
							class="h-1.5 w-full overflow-hidden rounded-full bg-muted text-left"
						>
							<div
								class="h-full rounded-full bg-teal-500 transition-all"
								style:width={`${mpPercent}%`}
							></div>
						</button>
					</div>

					<!-- Experience -->
					<div class="flex flex-col gap-1.5 border-t border-border/70 pt-3">
						<div class="flex items-center justify-between gap-2">
							<button
								type="button"
								onclick={onOpenXpSheet}
								class="text-left text-[11px] font-bold tracking-wider text-muted-foreground uppercase transition-colors hover:text-primary"
							>
								Experience
							</button>
							<button
								type="button"
								onclick={onOpenXpSheet}
								class={cn(
									'font-mono text-xs font-bold tabular-nums underline decoration-primary/35 underline-offset-4 hover:text-primary',
									sheet.progression.can_level_up
										? 'text-amber-600 dark:text-amber-400'
										: 'text-secondary dark:text-accent'
								)}
								title="Open Experience & Leveling tracker"
							>
								{#if sheet.progression.next_level_xp !== null}
									{sheet.progression.xp_current.toLocaleString()} / {sheet.progression.next_level_xp.toLocaleString()}
									XP
								{:else}
									{sheet.progression.xp_current.toLocaleString()} XP · Max
								{/if}
							</button>
						</div>

						<button
							type="button"
							onclick={onOpenXpSheet}
							aria-label="Manage Experience"
							class="h-1.5 w-full overflow-hidden rounded-full bg-muted text-left"
						>
							<div
								class={cn(
									'h-full rounded-full transition-all',
									sheet.progression.can_level_up ? 'bg-amber-500' : 'bg-secondary dark:bg-accent'
								)}
								style:width={`${sheet.progression.progress_percent}%`}
							></div>
						</button>
					</div>
				</div>
			</Card.Root>

			<!-- CARD 3: COMBAT METRICS GRID -->
			<Card.Root class="rounded-xl border-border/80 p-4">
				<div class="grid grid-cols-4 gap-2 text-center">
					<div
						class="flex flex-col items-center justify-center rounded-lg border border-border/70 bg-muted/30 p-2"
						title={breakPenalties.defence_penalty < 0
							? `Base Reflex ${sheet.stats.defences.ref} (${breakPenalties.defence_penalty} Break Gauge)`
							: `Reflex ${sheet.stats.defences.ref}`}
					>
						<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
							Ref
						</span>
						<span
							class={cn(
								'font-mono text-base font-bold tabular-nums',
								breakPenalties.defence_penalty < 0 ? 'text-destructive' : 'text-foreground'
							)}
						>
							{effectiveDefences.ref}
						</span>
					</div>

					<div
						class="flex flex-col items-center justify-center rounded-lg border border-border/70 bg-muted/30 p-2"
						title={breakPenalties.defence_penalty < 0
							? `Base Fortitude ${sheet.stats.defences.fort} (${breakPenalties.defence_penalty} Break Gauge)`
							: `Fortitude ${sheet.stats.defences.fort}`}
					>
						<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
							Fort
						</span>
						<span
							class={cn(
								'font-mono text-base font-bold tabular-nums',
								breakPenalties.defence_penalty < 0 ? 'text-destructive' : 'text-foreground'
							)}
						>
							{effectiveDefences.fort}
						</span>
					</div>

					<div
						class="flex flex-col items-center justify-center rounded-lg border border-border/70 bg-muted/30 p-2"
						title={breakPenalties.defence_penalty < 0
							? `Base Will ${sheet.stats.defences.will} (${breakPenalties.defence_penalty} Break Gauge)`
							: `Will ${sheet.stats.defences.will}`}
					>
						<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
							Will
						</span>
						<span
							class={cn(
								'font-mono text-base font-bold tabular-nums',
								breakPenalties.defence_penalty < 0 ? 'text-destructive' : 'text-foreground'
							)}
						>
							{effectiveDefences.will}
						</span>
					</div>

					<div
						class="flex flex-col items-center justify-center rounded-lg border border-border/70 bg-muted/30 p-2"
					>
						<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase"
							>DR</span
						>
						<span class="font-mono text-base font-bold text-foreground tabular-nums">
							{sheet.stats.damage_reduction}
						</span>
					</div>

					<button
						type="button"
						disabled={!canEdit}
						onclick={onCycleHeroPoints}
						title={canEdit ? 'Click to spend or restore Hero Points' : 'Daily Hero Points'}
						class={cn(
							'col-span-2 flex items-center justify-between gap-1.5 rounded-lg border border-border/70 bg-muted/30 px-2.5 py-2 text-left transition-colors',
							canEdit ? 'hover:border-primary/60' : 'cursor-default'
						)}
					>
						<span class="text-[11px] font-semibold text-muted-foreground">Hero Pts</span>
						<span
							class="inline-flex shrink-0 items-center gap-1 font-mono text-xs font-bold tabular-nums"
						>
							{#each heroPointSlots as slot (slot)}
								<span
									class={cn(
										'size-2 rounded-full',
										slot < sheet.play_state.hero_points_current
											? 'bg-primary'
											: 'bg-muted-foreground/30'
									)}
								></span>
							{/each}
							<span class="text-foreground">
								{sheet.play_state.hero_points_current}/{sheet.stats.hero_points_max}
							</span>
						</span>
					</button>

					<button
						type="button"
						onclick={onOpenBreakSheet}
						title="Open Break Gauge details"
						class="col-span-2 flex items-center justify-between gap-1.5 rounded-lg border border-border/70 bg-muted/30 px-2.5 py-2 text-left transition-colors hover:border-primary/60"
					>
						<span class="text-[11px] font-semibold text-muted-foreground">Break Thr</span>
						<span
							class="shrink-0 font-mono text-sm font-bold text-secondary tabular-nums dark:text-accent"
						>
							{sheet.stats.break_threshold}
						</span>
					</button>

					<button
						type="button"
						onclick={onOpenEquipageTab}
						class="col-span-2 flex items-center justify-between gap-1.5 rounded-lg border border-border/70 bg-muted/30 px-2.5 py-2 text-left transition-colors hover:border-primary/60"
					>
						<span class="text-[11px] font-semibold text-muted-foreground">Gil</span>
						<span
							class="truncate font-mono text-xs font-bold text-secondary tabular-nums dark:text-accent"
						>
							{sheet.play_state.gold_current.toLocaleString()} gil
						</span>
					</button>

					<button
						type="button"
						onclick={onOpenEquipageTab}
						class="col-span-2 flex items-center justify-between gap-1.5 rounded-lg border border-border/70 bg-muted/30 px-2.5 py-2 text-left transition-colors hover:border-primary/60"
					>
						<span class="text-[11px] font-semibold text-muted-foreground">Bulk</span>
						<span class="truncate font-mono text-xs font-bold text-foreground tabular-nums">
							{sheet.equipment.bulk_total}/{sheet.equipment.bulk_limit} · ACP {sheet.equipment
								.effective_acp}
						</span>
					</button>
				</div>
			</Card.Root>

			<!-- CARD 4: INLINE 6-STEP BREAK GAUGE -->
			<Card.Root class="rounded-xl border-border/80 p-4">
				<div class="flex flex-col gap-2.5">
					<div class="flex items-center justify-between gap-2">
						<button
							type="button"
							onclick={onOpenBreakSheet}
							class="text-left text-[11px] font-bold tracking-wider text-muted-foreground uppercase transition-colors hover:text-primary"
						>
							Break Gauge
						</button>
						<button
							type="button"
							onclick={onOpenBreakSheet}
							class={cn(
								'font-mono text-xs font-bold tabular-nums hover:underline',
								sheet.play_state.break_gauge <= -3
									? 'text-destructive'
									: sheet.play_state.break_gauge < 0
										? 'text-primary'
										: 'text-muted-foreground'
							)}
						>
							Active: {sheet.play_state.break_gauge}
						</button>
					</div>

					<div class="grid grid-cols-6 gap-1">
						{#each [0, -1, -2, -3, -4, -5] as step (step)}
							{@const isActive = sheet.play_state.break_gauge === step}
							<button
								type="button"
								aria-pressed={isActive}
								onclick={() => (canEdit ? onSetBreakGauge(step) : onOpenBreakSheet())}
								class={cn(
									'rounded-md border py-1.5 font-mono text-xs font-bold tabular-nums transition-colors',
									isActive
										? step <= -3
											? 'border-destructive bg-destructive text-destructive-foreground'
											: 'border-primary bg-primary text-primary-foreground'
										: 'border-border/80 bg-muted/35 text-foreground hover:border-primary/60 hover:bg-muted/60'
								)}
							>
								{step}
							</button>
						{/each}
					</div>

					<p class="text-xs leading-snug text-muted-foreground">
						{breakPenalties.effect}
					</p>
				</div>
			</Card.Root>
		</div>
	</ScrollArea.Root>
</aside>
