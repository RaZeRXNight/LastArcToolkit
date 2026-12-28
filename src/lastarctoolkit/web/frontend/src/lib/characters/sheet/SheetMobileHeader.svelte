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
	import { Separator } from '#lib/components/ui/separator/index.js';
	import * as Sheet from '#lib/components/ui/sheet/index.js';
	import { cn } from '#lib/utils.js';
	import { resolve } from '$app/paths';
	import {
		ArrowLeft01Icon,
		BookOpen01Icon,
		CloudOffIcon,
		Download01Icon,
		HardDriveIcon,
		Moon02Icon,
		MoreVerticalIcon,
		PencilEdit02Icon,
		SparklesIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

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
		sourceScopeLabel: string | null;
		enabledSourceNames: string[];
		breakPenalties: BreakGaugePenalties;
		effectiveSpeed: number;
		effectiveDefences: { ref: number; fort: number; will: number };
		onInspectRace: () => void;
		onInspectClass: (classId?: number | null, className?: string | null) => void;
		onExportJson: () => void;
		onTriggerFullRest: () => void;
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
		sourceScopeLabel,
		enabledSourceNames,
		breakPenalties,
		effectiveSpeed,
		effectiveDefences,
		onInspectRace,
		onInspectClass,
		onExportJson,
		onTriggerFullRest,
		onOpenHpSheet,
		onOpenMpSheet,
		onOpenBreakSheet,
		onOpenXpSheet,
		onOpenEquipageTab
	}: Props = $props();

	let optionsDrawerOpen = $state(false);

	let hpPercent = $derived(
		Math.min(100, Math.round((sheet.play_state.hp_current / Math.max(1, sheet.stats.max_hp)) * 100))
	);
	let mpPercent = $derived(
		sheet.stats.max_mp > 0
			? Math.min(100, Math.round((sheet.play_state.mp_current / sheet.stats.max_mp) * 100))
			: 0
	);

	let compactClassSummary = $derived.by(() => {
		if (sheet.is_multiclass && sheet.classes.length > 1) {
			return sheet.classes.map((c) => `${c.class_name} ${c.level}`).join(' / ');
		}
		return character.class_name ?? sheet.class_name ?? 'Adventurer';
	});
</script>

<!-- Compact Sticky Mobile Header + Pinned Quick-Vitals Strip (< lg) -->
<div
	class="sticky top-(--nav-height) z-20 border-b border-border bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/85 lg:hidden"
>
	<div class="mx-auto flex w-full max-w-7xl flex-col gap-2 px-4 py-2.5 sm:px-6">
		<!-- Row 1: Back, Identity & Options -->
		<div class="flex items-center justify-between gap-2">
			<div class="flex min-w-0 flex-1 items-center gap-2.5">
				<a
					href={resolve('/characters')}
					aria-label="All Characters"
					class="flex size-10 shrink-0 items-center justify-center rounded-full border border-border bg-card text-foreground transition-colors hover:bg-muted"
				>
					<HugeiconsIcon icon={ArrowLeft01Icon} strokeWidth={2} class="size-5" />
				</a>

				<div class="flex min-w-0 flex-1 flex-col">
					<div class="flex min-w-0 items-center gap-1.5">
						<h1 class="truncate font-serif text-lg leading-tight font-bold text-foreground">
							{character.name}
						</h1>
						<span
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
							title={saving ? 'Saving...' : syncLabel}
						></span>
					</div>
					<p class="truncate font-mono text-xs text-muted-foreground tabular-nums">
						Lv {sheet.level} · {compactClassSummary}
					</p>
				</div>
			</div>

			<div class="flex shrink-0 items-center gap-1.5">
				{#if sheet.progression.can_level_up}
					<button
						type="button"
						onclick={onOpenXpSheet}
						aria-label={`Level up ready for Level ${sheet.progression.eligible_level}`}
						class="inline-flex min-h-10 items-center gap-1 rounded-full border border-amber-500/60 bg-amber-500/15 px-2.5 text-xs font-bold text-amber-700 transition-colors hover:bg-amber-500/25 dark:text-amber-300"
					>
						<HugeiconsIcon icon={SparklesIcon} strokeWidth={2} class="size-3.5 shrink-0" />
						<span class="xs:inline hidden">Lv Up</span>
					</button>
				{/if}

				<button
					type="button"
					aria-label="Sheet options and details"
					onclick={() => (optionsDrawerOpen = true)}
					class="flex size-10 shrink-0 items-center justify-center rounded-full border border-border bg-card text-foreground transition-colors hover:bg-muted"
				>
					<HugeiconsIcon icon={MoreVerticalIcon} strokeWidth={2} class="size-5" />
				</button>
			</div>
		</div>

		<!-- Row 2: Pinned Quick-Vitals Strip (HP, MP, Break) -->
		<div class="grid grid-cols-3 gap-1.5">
			<button
				type="button"
				onclick={onOpenHpSheet}
				class="flex min-h-11 min-w-0 flex-col justify-between gap-1 rounded-lg border border-primary/50 bg-card px-2.5 py-1.5 text-left transition-all duration-150 hover:border-primary hover:bg-muted/35 hover:shadow-xs"
			>
				<div class="flex w-full items-center justify-between gap-1">
					<span class="text-[11px] font-bold tracking-wider text-muted-foreground uppercase">
						HP
					</span>
					<span class="truncate font-mono text-xs font-bold text-primary tabular-nums sm:text-sm">
						{sheet.play_state.hp_current}/{sheet.stats.max_hp}
					</span>
				</div>
				<div class="h-1 w-full overflow-hidden rounded-full bg-muted">
					<div
						class="h-full rounded-full bg-primary transition-all"
						style:width={`${hpPercent}%`}
					></div>
				</div>
			</button>

			<button
				type="button"
				onclick={onOpenMpSheet}
				class="flex min-h-11 min-w-0 flex-col justify-between gap-1 rounded-lg border border-border bg-card px-2.5 py-1.5 text-left transition-all duration-150 hover:border-teal-500/60 hover:bg-muted/35 hover:shadow-xs"
			>
				<div class="flex w-full items-center justify-between gap-1">
					<span class="text-[11px] font-bold tracking-wider text-muted-foreground uppercase">
						MP
					</span>
					<span
						class="truncate font-mono text-xs font-bold text-teal-700 tabular-nums sm:text-sm dark:text-teal-400"
					>
						{sheet.play_state.mp_current}/{sheet.stats.max_mp}
					</span>
				</div>
				<div class="h-1 w-full overflow-hidden rounded-full bg-muted">
					<div
						class="h-full rounded-full bg-teal-500 transition-all"
						style:width={`${mpPercent}%`}
					></div>
				</div>
			</button>

			<button
				type="button"
				onclick={onOpenBreakSheet}
				class={cn(
					'flex min-h-11 min-w-0 items-center justify-between gap-1 rounded-lg border px-2.5 py-1.5 text-left transition-all duration-150 hover:shadow-xs',
					sheet.play_state.break_gauge <= -3
						? 'border-destructive bg-destructive/15 text-destructive hover:bg-destructive/20'
						: sheet.play_state.break_gauge < 0
							? 'border-primary bg-primary/15 text-primary hover:bg-primary/20'
							: 'border-border bg-card text-foreground hover:border-primary/50 hover:bg-muted/35'
				)}
			>
				<span class="truncate text-[11px] font-bold tracking-wider uppercase">Break</span>
				<span class="shrink-0 font-mono text-xs font-bold tabular-nums sm:text-sm">
					{sheet.play_state.break_gauge}
				</span>
			</button>
		</div>

		<!-- Row 3: Compact Defences & Initiative Ribbon -->
		<div
			class="flex flex-wrap items-center justify-between gap-x-2 gap-y-1 rounded-lg bg-muted/50 px-2.5 py-1 font-mono text-[11px] text-muted-foreground tabular-nums"
		>
			<span class={cn(breakPenalties.defence_penalty < 0 && 'font-bold text-destructive')}>
				Ref <strong class="text-foreground">{effectiveDefences.ref}</strong>
			</span>
			<span class={cn(breakPenalties.defence_penalty < 0 && 'font-bold text-destructive')}>
				Fort <strong class="text-foreground">{effectiveDefences.fort}</strong>
			</span>
			<span class={cn(breakPenalties.defence_penalty < 0 && 'font-bold text-destructive')}>
				Will <strong class="text-foreground">{effectiveDefences.will}</strong>
			</span>
			<span>
				DR <strong class="text-foreground">{sheet.stats.damage_reduction}</strong>
			</span>
			<span class="font-semibold text-secondary dark:text-accent">
				Init 1{sheet.stats.init_die}
			</span>
		</div>
	</div>
</div>

<!-- Mobile Sheet Options & Summary Drawer -->
<Sheet.Root bind:open={optionsDrawerOpen}>
	<Sheet.Content side="right" class="flex w-full flex-col gap-4 overflow-y-auto p-5 sm:max-w-sm">
		<Sheet.Header>
			<Sheet.Title class="font-serif text-xl font-bold">{character.name}</Sheet.Title>
			<Sheet.Description class="font-mono text-xs tabular-nums">
				Level {sheet.level} · {sheet.stats.size} · Speed {effectiveSpeed} sq · Init 1{sheet.stats
					.init_die}
			</Sheet.Description>
		</Sheet.Header>

		<!-- Storage status -->
		<div
			class={cn(
				'flex items-center gap-2 rounded-xl border px-3 py-2 text-xs font-medium',
				isOffline
					? 'border-amber-500/40 bg-amber-500/10 text-amber-800 dark:text-amber-300'
					: isCloudSynced
						? 'border-teal-500/40 bg-teal-500/10 text-teal-800 dark:text-teal-300'
						: 'border-border bg-muted/40 text-muted-foreground'
			)}
		>
			<HugeiconsIcon
				icon={isOffline ? CloudOffIcon : HardDriveIcon}
				strokeWidth={2}
				class="size-4 shrink-0"
			/>
			<span class="min-w-0 flex-1 break-words">{syncLabel}</span>
		</div>

		{#if sourceScopeLabel}
			<div
				title={enabledSourceNames.length > 0
					? `Enabled sources: ${enabledSourceNames.join(', ')}`
					: 'No source books enabled for this character'}
				class="flex items-start gap-2 rounded-xl border border-border bg-card px-3 py-2 text-xs font-medium text-muted-foreground"
			>
				<HugeiconsIcon
					icon={BookOpen01Icon}
					strokeWidth={2}
					class="mt-0.5 size-4 shrink-0 text-secondary dark:text-accent"
				/>
				<div class="flex min-w-0 flex-1 flex-col gap-0.5">
					<span class="text-foreground">{sourceScopeLabel}</span>
					{#if enabledSourceNames.length > 1}
						<span class="text-[11px] break-words text-muted-foreground">
							{enabledSourceNames.join(', ')}
						</span>
					{/if}
				</div>
			</div>
		{/if}

		<!-- Race / Class / Campaign Badges -->
		<div class="flex flex-wrap items-center gap-1.5">
			{#if character.race_name || sheet.race_name}
				{#if selectedRace}
					<button
						type="button"
						onclick={() => {
							optionsDrawerOpen = false;
							onInspectRace();
						}}
						class="inline-flex items-center rounded-full border border-border bg-muted/50 px-2.5 py-1 text-xs font-semibold text-foreground hover:border-primary/60"
					>
						{character.race_name ?? sheet.race_name}
					</button>
				{:else}
					<Badge variant="secondary">{character.race_name ?? sheet.race_name}</Badge>
				{/if}
			{/if}

			{#if sheet.is_multiclass && sheet.classes.length > 1}
				{#each sheet.classes as clsEntry, idx (`mob-cls-${clsEntry.class_id ?? clsEntry.class_name}-${idx}`)}
					<button
						type="button"
						onclick={() => {
							optionsDrawerOpen = false;
							onInspectClass(clsEntry.class_id, clsEntry.class_name);
						}}
						class={cn(
							'inline-flex items-center rounded-full border px-2.5 py-1 text-xs font-semibold transition-colors',
							clsEntry.is_starting
								? 'border-secondary bg-secondary/10 text-secondary dark:border-accent dark:text-accent'
								: 'border-border bg-muted/50 text-foreground hover:border-primary/60'
						)}
					>
						{clsEntry.class_name}
						{clsEntry.level}
						{clsEntry.is_starting ? ' (Primary)' : ''}
					</button>
				{/each}
			{:else if character.class_name || sheet.class_name}
				<button
					type="button"
					onclick={() => {
						optionsDrawerOpen = false;
						onInspectClass(selectedClass?.id, selectedClass?.name ?? character.class_name);
					}}
					class="inline-flex items-center rounded-full border border-secondary bg-secondary/10 px-2.5 py-1 text-xs font-semibold text-secondary dark:border-accent dark:text-accent"
				>
					{character.class_name ?? sheet.class_name}
				</button>
			{/if}
		</div>

		<!-- Quick Metrics Summary -->
		<div class="grid grid-cols-2 gap-2">
			<button
				type="button"
				onclick={() => {
					optionsDrawerOpen = false;
					onOpenXpSheet();
				}}
				class="flex flex-col gap-0.5 rounded-xl border border-border bg-card p-3 text-left hover:border-primary/60"
			>
				<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
					Experience
				</span>
				<span class="font-mono text-xs font-bold text-foreground tabular-nums">
					{#if sheet.progression.next_level_xp !== null}
						{sheet.progression.xp_current.toLocaleString()} / {sheet.progression.next_level_xp.toLocaleString()}
					{:else}
						{sheet.progression.xp_current.toLocaleString()} XP
					{/if}
				</span>
			</button>

			<button
				type="button"
				onclick={() => {
					optionsDrawerOpen = false;
					onOpenEquipageTab();
				}}
				class="flex flex-col gap-0.5 rounded-xl border border-border bg-card p-3 text-left hover:border-primary/60"
			>
				<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
					Gil &amp; Bulk
				</span>
				<span class="font-mono text-xs font-bold text-foreground tabular-nums">
					{sheet.play_state.gold_current.toLocaleString()} gil · {sheet.equipment.bulk_total}/{sheet
						.equipment.bulk_limit}
				</span>
			</button>
		</div>

		<Separator />

		<!-- Actions -->
		<div class="flex flex-col gap-2">
			{#if canEdit && sheet.progression.can_level_up}
				<Button
					variant="default"
					size="sm"
					disabled={saving}
					class="w-full justify-center bg-amber-500 font-semibold text-amber-950 hover:bg-amber-500/90"
					href={resolve(`/characters/builder?${builderQueryString}&level_up=1`)}
				>
					<HugeiconsIcon icon={SparklesIcon} strokeWidth={2} data-icon="inline-start" />
					<span>Level Up to Lv {sheet.progression.eligible_level}</span>
				</Button>
			{/if}

			{#if canEdit}
				<Button
					variant={sheet.progression.can_level_up ? 'outline' : 'default'}
					size="sm"
					disabled={saving}
					class="w-full justify-center"
					href={resolve(`/characters/builder?${builderQueryString}`)}
				>
					<HugeiconsIcon icon={PencilEdit02Icon} strokeWidth={2} data-icon="inline-start" />
					<span>Edit in Builder</span>
				</Button>

				<Button
					type="button"
					variant="secondary"
					size="sm"
					disabled={saving}
					class="w-full justify-center"
					onclick={() => {
						optionsDrawerOpen = false;
						onTriggerFullRest();
					}}
				>
					<HugeiconsIcon icon={Moon02Icon} strokeWidth={2} data-icon="inline-start" />
					<span>Full Rest</span>
				</Button>
			{/if}

			<Button
				type="button"
				variant="outline"
				size="sm"
				class="w-full justify-center"
				onclick={() => {
					optionsDrawerOpen = false;
					onExportJson();
				}}
			>
				<HugeiconsIcon icon={Download01Icon} strokeWidth={2} data-icon="inline-start" />
				<span>Export JSON</span>
			</Button>

			<Button variant="ghost" size="sm" class="w-full justify-center" href={resolve('/characters')}>
				<HugeiconsIcon icon={ArrowLeft01Icon} strokeWidth={2} data-icon="inline-start" />
				<span>All Characters</span>
			</Button>
		</div>
	</Sheet.Content>
</Sheet.Root>
