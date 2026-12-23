<script lang="ts">
	import type {
		CharacterFullRecord,
		ClassOption,
		ComputedCharacterSheet,
		RaceOption
	} from '#lib/characters/types.js';
	import type { BreakGaugePenalties } from '#lib/characters/calculator.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import { cn } from '#lib/utils.js';
	import { resolve } from '$app/paths';
	import { RefreshIcon, Settings02Icon, SparklesIcon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

	export type SheetSection = 'combat' | 'equipment' | 'talents_technicks' | 'magick' | 'bio';

	interface Props {
		character: CharacterFullRecord;
		localId?: string | null;
		sheet: ComputedCharacterSheet;
		selectedRace: RaceOption | null;
		selectedClass: ClassOption | null;
		canEdit: boolean;
		saving: boolean;
		breakPenalties: BreakGaugePenalties;
		effectiveSpeed: number;
		effectiveDefences: { ref: number; fort: number; will: number };
		activeSection: SheetSection;
		talentsTechnicksCount: number;
		magickPerformancesCount: number;
		onSelectSection: (section: SheetSection) => void;
		onInspectRace: () => void;
		onInspectClass: (classId?: number | null, className?: string | null) => void;
		onTriggerFullRest: () => void;
		onAdjustHp: (delta: number) => void;
		onAdjustMp: (delta: number) => void;
		onCycleHeroPoints: () => void;
		onOpenHpSheet: () => void;
		onOpenMpSheet: () => void;
		onOpenBreakSheet: () => void;
		onOpenXpSheet: () => void;
	}

	let {
		character,
		localId = null,
		sheet,
		selectedRace,
		selectedClass,
		canEdit,
		saving,
		breakPenalties,
		effectiveSpeed,
		effectiveDefences,
		activeSection,
		talentsTechnicksCount,
		magickPerformancesCount,
		onSelectSection,
		onInspectRace,
		onInspectClass,
		onTriggerFullRest,
		onAdjustHp,
		onAdjustMp,
		onCycleHeroPoints,
		onOpenHpSheet,
		onOpenMpSheet,
		onOpenBreakSheet,
		onOpenXpSheet
	}: Props = $props();

	let builderQueryString = $derived(
		localId
			? character.id && character.id !== localId
				? `id=${encodeURIComponent(character.id)}&local_id=${encodeURIComponent(localId)}`
				: `local_id=${encodeURIComponent(localId)}`
			: `id=${encodeURIComponent(character.id)}`
	);

	let navItems = $derived([
		{ id: 'combat' as const, label: 'Combat, Attributes & Skills' },
		{ id: 'equipment' as const, label: `Equipage (${sheet.equipment.items.length})` },
		{
			id: 'talents_technicks' as const,
			label: `Talents & Technicks (${talentsTechnicksCount})`
		},
		{
			id: 'magick' as const,
			label: `Magick & Performances (${magickPerformancesCount})`
		},
		{ id: 'bio' as const, label: 'Bio & Notes' }
	]);
</script>

<aside aria-label="Character Summary & Navigation" class="flex flex-col gap-3.5">
	<!-- CARD 1: CHARACTER IDENTITY & ACTIONS -->
	<Card.Root class="rounded-2xl border-border/80 p-4">
		<div class="flex flex-col gap-3">
			<div class="flex flex-wrap items-center gap-1.5">
				<Badge variant="default" class="rounded-full px-2.5 py-0.5 text-[11px] font-bold">
					Level {sheet.level}
				</Badge>

				{#if sheet.progression.can_level_up}
					<button
						type="button"
						onclick={onOpenXpSheet}
						class="inline-flex items-center gap-1 rounded-full border border-amber-500/60 bg-amber-500/15 px-2.5 py-0.5 text-[11px] font-bold text-amber-600 transition-colors hover:bg-amber-500/25 dark:text-amber-400"
						title={`Enough XP to reach Level ${sheet.progression.eligible_level}`}
					>
						<HugeiconsIcon icon={SparklesIcon} strokeWidth={2} class="size-3" />
						<span>Level Up!</span>
					</button>
				{/if}

				{#if character.race_name || sheet.race_name}
					{#if selectedRace}
						<button
							type="button"
							onclick={onInspectRace}
							class="inline-flex items-center rounded-full bg-muted px-2.5 py-0.5 text-[11px] font-semibold text-foreground transition-colors hover:bg-muted/80 hover:text-primary"
						>
							{character.race_name ?? sheet.race_name}
						</button>
					{:else}
						<span
							class="inline-flex items-center rounded-full bg-muted px-2.5 py-0.5 text-[11px] font-semibold text-foreground"
						>
							{character.race_name ?? sheet.race_name}
						</span>
					{/if}
				{/if}

				{#if sheet.is_multiclass && sheet.classes.length > 1}
					{#each sheet.classes as clsEntry, idx (`cls-${clsEntry.class_id ?? clsEntry.class_name}-${idx}`)}
						<button
							type="button"
							onclick={() => onInspectClass(clsEntry.class_id, clsEntry.class_name)}
							class="inline-flex items-center gap-1 rounded-full bg-muted px-2.5 py-0.5 text-[11px] font-semibold text-foreground transition-colors hover:bg-muted/80 hover:text-primary"
						>
							<span>{clsEntry.class_name} {clsEntry.level}</span>
						</button>
					{/each}
				{:else if character.class_name || sheet.class_name}
					{#if selectedClass}
						<button
							type="button"
							onclick={() => onInspectClass(selectedClass.id, selectedClass.name)}
							class="inline-flex items-center gap-1 rounded-full bg-muted px-2.5 py-0.5 text-[11px] font-semibold text-foreground transition-colors hover:bg-muted/80 hover:text-primary"
						>
							<span>{character.class_name ?? sheet.class_name}</span>
						</button>
					{:else}
						<span
							class="inline-flex items-center gap-1 rounded-full bg-muted px-2.5 py-0.5 text-[11px] font-semibold text-foreground"
						>
							<span>{character.class_name ?? sheet.class_name}</span>
						</span>
					{/if}
				{/if}

				{#if !canEdit}
					<Badge variant="outline" class="rounded-full text-[10px]">Party View</Badge>
				{/if}
			</div>

			<div class="flex flex-col gap-1">
				<h1 class="font-serif text-3xl font-bold tracking-tight text-foreground">
					{character.name}
				</h1>

				<p class="font-mono text-xs text-muted-foreground">
					{sheet.stats.size} ·
					<span
						class={cn(
							(breakPenalties.half_speed || breakPenalties.is_broken) &&
								'font-bold text-destructive'
						)}
						title={breakPenalties.is_broken
							? `Base ${sheet.stats.speed} sq (Broken: Helpless)`
							: breakPenalties.half_speed
								? `Base ${sheet.stats.speed} sq (Halved by Break Gauge ${breakPenalties.step})`
								: undefined}
					>
						{effectiveSpeed} sq
					</span>
					· Init 1{sheet.stats.init_die}
					{#if sheet.stats.special_senses && sheet.stats.special_senses !== 'None'}
						· {sheet.stats.special_senses}
					{/if}
				</p>

				{#if breakPenalties.is_broken || breakPenalties.single_action_only || breakPenalties.half_speed}
					<div class="flex flex-wrap items-center gap-1 pt-0.5">
						{#if breakPenalties.is_broken}
							<Badge variant="destructive" class="h-4 px-1.5 font-mono text-[10px]">
								Broken · Helpless
							</Badge>
						{:else}
							{#if breakPenalties.half_speed}
								<Badge variant="destructive" class="h-4 px-1.5 font-mono text-[10px]">
									Half Speed
								</Badge>
							{/if}
							{#if breakPenalties.single_action_only}
								<Badge variant="destructive" class="h-4 px-1.5 font-mono text-[10px]">
									Single Action Only
								</Badge>
							{/if}
						{/if}
					</div>
				{/if}

				<div class="text-xs leading-relaxed text-muted-foreground">
					{#if sheet.bio.ethos}
						<span>
							Ethos: <strong class="font-semibold text-foreground">{sheet.bio.ethos}</strong>
						</span>
					{/if}
					{#if sheet.bio.ethos && sheet.bio.languages.length > 0}
						<span> · </span>
					{/if}
					{#if sheet.bio.languages.length > 0}
						<span>
							Languages: <strong class="font-semibold text-foreground"
								>{sheet.bio.languages.join(', ')}</strong
							>
						</span>
					{/if}
					{#each character.campaigns ?? [] as camp (camp.campaign_id)}
						<span> · </span>
						<a
							href={resolve(`/campaigns?id=${encodeURIComponent(camp.campaign_id)}`)}
							class="font-semibold text-primary hover:underline"
						>
							{camp.name ?? 'Campaign'}
						</a>
					{/each}
				</div>
			</div>

			<div class="flex flex-col gap-2 pt-1">
				{#if canEdit && sheet.progression.can_level_up}
					<Button
						variant="default"
						size="sm"
						disabled={saving}
						class={cn(
							'w-full justify-center rounded-xl bg-amber-500 font-semibold text-amber-950 hover:bg-amber-500/90',
							saving && 'pointer-events-none opacity-50'
						)}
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
						class={cn(
							'w-full justify-center rounded-xl font-semibold',
							saving && 'pointer-events-none opacity-50'
						)}
						href={resolve(`/characters/builder?${builderQueryString}`)}
					>
						<HugeiconsIcon icon={Settings02Icon} strokeWidth={2} data-icon="inline-start" />
						<span>Edit in Builder</span>
					</Button>
				{/if}

				<div class={cn('grid gap-2', canEdit ? 'grid-cols-2' : 'grid-cols-1')}>
					<Button
						variant="outline"
						size="sm"
						class="w-full justify-center rounded-xl"
						href={resolve('/characters')}
					>
						<span>All Characters</span>
					</Button>

					{#if canEdit}
						<Button
							variant="secondary"
							size="sm"
							class="w-full justify-center rounded-xl"
							disabled={saving}
							onclick={onTriggerFullRest}
						>
							<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
							<span>Full Rest</span>
						</Button>
					{/if}
				</div>
			</div>
		</div>
	</Card.Root>

	<!-- CARD 2: VITALS (HP & MANA) + DEFENCES, DR, HERO POINTS & BREAK GAUGE -->
	<Card.Root class="rounded-2xl border-border/80 p-4">
		<div class="flex flex-col gap-3.5">
			<!-- Hit Points -->
			<div class="flex flex-col gap-1.5">
				<div class="flex items-center justify-between gap-2">
					<button
						type="button"
						onclick={onOpenHpSheet}
						class="text-left text-[11px] font-bold tracking-wider text-muted-foreground uppercase transition-colors hover:text-primary"
					>
						Hit Points
					</button>

					<div class="flex items-center gap-1.5">
						{#if canEdit}
							<div class="flex items-center gap-0.5">
								{#each [-5, -1, 1, 5] as delta (delta)}
									<button
										type="button"
										onclick={() => onAdjustHp(delta)}
										class="rounded border border-border/60 bg-muted/30 px-1 py-0.5 font-mono text-[10px] font-semibold text-muted-foreground transition-colors hover:border-primary/60 hover:text-foreground"
									>
										{delta > 0 ? `+${delta}` : delta}
									</button>
								{/each}
							</div>
						{/if}
						<button
							type="button"
							onclick={onOpenHpSheet}
							class="font-mono text-xs font-bold text-foreground underline decoration-primary/40 underline-offset-4 hover:text-primary"
							title="Open Hit Points & Second Wind details"
						>
							{sheet.play_state.hp_current} / {sheet.stats.max_hp}
						</button>
					</div>
				</div>

				<button
					type="button"
					onclick={onOpenHpSheet}
					aria-label="Open Hit Points sheet"
					class="h-2 w-full overflow-hidden rounded-full bg-muted text-left"
				>
					<div
						class="h-full rounded-full bg-primary transition-all"
						style:width={`${Math.min(100, Math.round((sheet.play_state.hp_current / Math.max(1, sheet.stats.max_hp)) * 100))}%`}
					></div>
				</button>
			</div>

			<!-- Mana Points -->
			<div class="flex flex-col gap-1.5">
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
							<div class="flex items-center gap-0.5">
								{#each [-5, -1, 1, 5] as delta (delta)}
									<button
										type="button"
										onclick={() => onAdjustMp(delta)}
										class="rounded border border-border/60 bg-muted/30 px-1 py-0.5 font-mono text-[10px] font-semibold text-muted-foreground transition-colors hover:border-primary/60 hover:text-foreground"
									>
										{delta > 0 ? `+${delta}` : delta}
									</button>
								{/each}
							</div>
						{/if}
						<button
							type="button"
							onclick={onOpenMpSheet}
							class="font-mono text-xs font-bold text-foreground underline decoration-primary/40 underline-offset-4 hover:text-primary"
							title="Open Mana Points details"
						>
							{sheet.play_state.mp_current} / {sheet.stats.max_mp}
						</button>
					</div>
				</div>

				<button
					type="button"
					onclick={onOpenMpSheet}
					aria-label="Open Mana Points sheet"
					class="h-2 w-full overflow-hidden rounded-full bg-muted text-left"
				>
					<div
						class="h-full rounded-full bg-teal-500 transition-all"
						style:width={`${sheet.stats.max_mp > 0 ? Math.min(100, Math.round((sheet.play_state.mp_current / sheet.stats.max_mp) * 100)) : 0}%`}
					></div>
				</button>
			</div>

			<!-- Experience Points -->
			<div class="flex flex-col gap-1.5">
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
							'font-mono text-xs font-bold underline decoration-primary/40 underline-offset-4 hover:text-primary',
							sheet.progression.can_level_up
								? 'text-amber-600 dark:text-amber-400'
								: 'text-foreground'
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
					aria-label="Open Experience and Leveling sheet"
					class="h-2 w-full overflow-hidden rounded-full bg-muted text-left"
				>
					<div
						class={cn(
							'h-full rounded-full transition-all',
							sheet.progression.can_level_up ? 'bg-amber-500' : 'bg-amber-500/80'
						)}
						style:width={`${sheet.progression.progress_percent}%`}
					></div>
				</button>

				{#if sheet.progression.can_level_up}
					<button
						type="button"
						onclick={onOpenXpSheet}
						class="flex items-center justify-between rounded-lg border border-amber-500/40 bg-amber-500/10 px-2.5 py-1 text-left text-[11px] font-semibold text-amber-700 transition-colors hover:bg-amber-500/15 dark:text-amber-300"
					>
						<span>Ready for Level {sheet.progression.eligible_level}</span>
						<span class="font-mono text-[10px]">
							+{sheet.progression.levels_available}
							{sheet.progression.levels_available === 1 ? 'lv' : 'lvs'}
						</span>
					</button>
				{/if}
			</div>

			<Separator />

			<!-- Compact Defences, DR, Hero Points & Break Gauge Row -->
			<div class="grid grid-cols-6 gap-1 text-center">
				<div
					class="flex flex-col items-center"
					title={breakPenalties.defence_penalty < 0
						? `Base Reflex ${sheet.stats.defences.ref} (${breakPenalties.defence_penalty} Break Gauge)`
						: `Reflex ${sheet.stats.defences.ref}`}
				>
					<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
						Ref
					</span>
					<span
						class={cn(
							'font-mono text-sm font-bold',
							breakPenalties.defence_penalty < 0 ? 'text-destructive' : 'text-foreground'
						)}
					>
						{effectiveDefences.ref}
					</span>
				</div>

				<div
					class="flex flex-col items-center"
					title={breakPenalties.defence_penalty < 0
						? `Base Fortitude ${sheet.stats.defences.fort} (${breakPenalties.defence_penalty} Break Gauge)`
						: `Fortitude ${sheet.stats.defences.fort}`}
				>
					<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
						Fort
					</span>
					<span
						class={cn(
							'font-mono text-sm font-bold',
							breakPenalties.defence_penalty < 0 ? 'text-destructive' : 'text-foreground'
						)}
					>
						{effectiveDefences.fort}
					</span>
				</div>

				<div
					class="flex flex-col items-center"
					title={breakPenalties.defence_penalty < 0
						? `Base Will ${sheet.stats.defences.will} (${breakPenalties.defence_penalty} Break Gauge)`
						: `Will ${sheet.stats.defences.will}`}
				>
					<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
						Will
					</span>
					<span
						class={cn(
							'font-mono text-sm font-bold',
							breakPenalties.defence_penalty < 0 ? 'text-destructive' : 'text-foreground'
						)}
					>
						{effectiveDefences.will}
					</span>
				</div>

				<div class="flex flex-col items-center">
					<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
						DR
					</span>
					<span class="font-mono text-sm font-bold text-foreground">
						{sheet.stats.damage_reduction}
					</span>
				</div>

				<button
					type="button"
					disabled={!canEdit}
					onclick={onCycleHeroPoints}
					title={canEdit ? 'Click to spend or restore Hero Points' : 'Daily Hero Points'}
					class={cn(
						'flex flex-col items-center rounded-lg transition-colors',
						canEdit ? 'hover:bg-muted/40' : 'cursor-default'
					)}
				>
					<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
						Hero
					</span>
					<span class="font-mono text-sm font-bold text-primary">
						{sheet.play_state.hero_points_current}/{sheet.stats.hero_points_max}
					</span>
				</button>

				<button
					type="button"
					onclick={onOpenBreakSheet}
					title={`Break Threshold ${sheet.stats.break_threshold} — Click to open Break Gauge Track`}
					class="flex flex-col items-center rounded-lg transition-colors hover:bg-muted/40"
				>
					<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
						Break
					</span>
					<span
						class={cn(
							'font-mono text-sm font-bold underline decoration-primary/40 underline-offset-2',
							sheet.play_state.break_gauge <= -3
								? 'text-destructive'
								: sheet.play_state.break_gauge < 0
									? 'text-primary'
									: 'text-foreground'
						)}
					>
						{sheet.play_state.break_gauge}
					</span>
				</button>
			</div>

			{#if breakPenalties.step < 0}
				<button
					type="button"
					onclick={onOpenBreakSheet}
					class="rounded-lg border border-destructive/40 bg-destructive/10 px-2.5 py-1.5 text-left font-mono text-[10px] leading-snug text-destructive transition-colors hover:bg-destructive/15"
				>
					<strong>{breakPenalties.label}:</strong>
					{breakPenalties.effect}
				</button>
			{/if}
		</div>
	</Card.Root>

	<!-- CARD 3: VERTICAL SECTION NAVIGATION -->
	<Card.Root class="rounded-2xl border-border/80 p-2">
		<nav aria-label="Character Sheet Sections" class="flex flex-col gap-1">
			{#each navItems as navItem (navItem.id)}
				{@const isActive = activeSection === navItem.id}
				<button
					type="button"
					aria-current={isActive ? 'page' : undefined}
					onclick={() => onSelectSection(navItem.id)}
					class={cn(
						'flex w-full items-center rounded-xl px-3.5 py-2.5 text-left text-xs font-semibold transition-colors',
						isActive
							? 'border-l-2 border-primary bg-muted/60 font-bold text-foreground'
							: 'text-muted-foreground hover:bg-muted/30 hover:text-foreground'
					)}
				>
					<span>{navItem.label}</span>
				</button>
			{/each}
		</nav>
	</Card.Root>
</aside>
