<script lang="ts">
	import { BREAK_GAUGE_LABELS } from '#lib/characters/calculator.js';
	import type { ComputedCharacterSheet } from '#lib/characters/types.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Field from '#lib/components/ui/field/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import * as Sheet from '#lib/components/ui/sheet/index.js';
	import { cn } from '#lib/utils.js';

	interface Props {
		sheet: ComputedCharacterSheet;
		canEdit: boolean;
		hpSheetOpen: boolean;
		mpSheetOpen: boolean;
		breakSheetOpen: boolean;
		onAdjustHp: (delta: number) => void;
		onSetExactHp: (value: number) => void;
		onTriggerSecondWind: () => void;
		onResetSecondWind: () => void;
		onAdjustMp: (delta: number) => void;
		onSetExactMp: (value: number) => void;
		onSetBreakGauge: (step: number) => void;
	}

	let {
		sheet,
		canEdit,
		hpSheetOpen = $bindable(false),
		mpSheetOpen = $bindable(false),
		breakSheetOpen = $bindable(false),
		onAdjustHp,
		onSetExactHp,
		onTriggerSecondWind,
		onResetSecondWind,
		onAdjustMp,
		onSetExactMp,
		onSetBreakGauge
	}: Props = $props();

	let customHpAmount = $state<number>(5);
	let customMpAmount = $state<number>(2);
</script>

<!-- HP MANAGEMENT SHEET -->
<Sheet.Root bind:open={hpSheetOpen}>
	<Sheet.Content side="right" class="flex w-full flex-col gap-5 overflow-y-auto p-6 sm:max-w-md">
		<Sheet.Header>
			<Sheet.Title class="font-serif text-xl font-bold">Hit Points &amp; Second Wind</Sheet.Title>
			<Sheet.Description>
				Manage current Hit Points, apply custom damage or healing, and track daily Second Wind
				recovery.
			</Sheet.Description>
		</Sheet.Header>

		<Separator />

		<div class="flex flex-col gap-3 rounded-xl border border-border bg-muted/25 p-4">
			<div class="flex items-center justify-between">
				<span class="text-xs font-bold text-muted-foreground uppercase">Current / Max HP</span>
				<span class="font-mono text-2xl font-bold text-foreground">
					{sheet.play_state.hp_current} / {sheet.stats.max_hp}
				</span>
			</div>
			<div class="h-2.5 w-full overflow-hidden rounded-full bg-muted">
				<div
					class="h-full rounded-full bg-primary transition-all"
					style:width={`${Math.min(100, Math.round((sheet.play_state.hp_current / Math.max(1, sheet.stats.max_hp)) * 100))}%`}
				></div>
			</div>
		</div>

		{#if canEdit}
			<Field.FieldGroup class="flex flex-col gap-4">
				<Field.Field>
					<Field.FieldLabel for="sheet-hp-custom-delta">
						Custom Damage / Healing Amount
					</Field.FieldLabel>
					<div class="flex items-center gap-2">
						<Input
							id="sheet-hp-custom-delta"
							type="number"
							min="1"
							class="w-24 font-mono font-bold"
							bind:value={customHpAmount}
						/>
						<Button
							type="button"
							variant="destructive"
							size="sm"
							onclick={() => onAdjustHp(-Math.max(1, Math.trunc(customHpAmount || 1)))}
						>
							<span>Damage (-{Math.max(1, Math.trunc(customHpAmount || 1))})</span>
						</Button>
						<Button
							type="button"
							variant="default"
							size="sm"
							onclick={() => onAdjustHp(Math.max(1, Math.trunc(customHpAmount || 1)))}
						>
							<span>Heal (+{Math.max(1, Math.trunc(customHpAmount || 1))})</span>
						</Button>
					</div>
				</Field.Field>

				<Field.Field>
					<Field.FieldLabel for="sheet-hp-exact">Set Exact Current HP</Field.FieldLabel>
					<div class="flex items-center gap-2">
						<Input
							id="sheet-hp-exact"
							type="number"
							min="0"
							max={sheet.stats.max_hp}
							value={sheet.play_state.hp_current}
							onchange={(e) =>
								onSetExactHp(Number.parseInt((e.currentTarget as HTMLInputElement).value, 10))}
							class="w-28 font-mono font-bold"
						/>
						<Button
							type="button"
							variant="outline"
							size="sm"
							onclick={() => onSetExactHp(sheet.stats.max_hp)}
						>
							<span>Restore to Full ({sheet.stats.max_hp})</span>
						</Button>
					</div>
				</Field.Field>
			</Field.FieldGroup>

			<Separator />

			<div class="flex flex-col gap-3 rounded-xl border border-border bg-muted/20 p-4">
				<div class="flex items-center justify-between gap-2">
					<div class="flex flex-col">
						<span class="text-xs font-bold uppercase">Second Wind</span>
						<span class="text-xs text-muted-foreground">
							Heals {sheet.stats.second_wind_heal} HP (1/4 Max HP)
						</span>
					</div>
					<Badge variant="secondary" class="font-mono">
						{sheet.stats.second_wind_uses - sheet.play_state.second_wind_used} / {sheet.stats
							.second_wind_uses} left
					</Badge>
				</div>

				<div class="flex flex-wrap items-center justify-between gap-2">
					<Button
						type="button"
						variant="default"
						size="sm"
						disabled={sheet.play_state.second_wind_used >= sheet.stats.second_wind_uses}
						onclick={onTriggerSecondWind}
					>
						<span>Use Second Wind (+{sheet.stats.second_wind_heal} HP)</span>
					</Button>

					{#if sheet.play_state.second_wind_used > 0}
						<Button type="button" variant="ghost" size="xs" onclick={onResetSecondWind}>
							<span>Reset Uses</span>
						</Button>
					{/if}
				</div>
			</div>
		{/if}

		<div class="flex flex-col gap-1.5 rounded-xl border border-border/70 bg-card p-3.5 text-xs">
			<span class="font-bold text-muted-foreground uppercase">HP Calculation Breakdown</span>
			<div class="flex justify-between font-mono">
				<span class="text-muted-foreground">Level 1 Base + Vit</span>
				<span>{sheet.stats.lv1_hp}</span>
			</div>
			{#if sheet.level > 1}
				<div class="flex justify-between font-mono">
					<span class="text-muted-foreground">Levels 2–{sheet.level}</span>
					<span>+{(sheet.level - 1) * sheet.stats.per_level_hp}</span>
				</div>
			{/if}
			{#if sheet.stats.technick_hp_bonus > 0}
				<div class="flex justify-between font-mono">
					<span class="text-muted-foreground">Effects &amp; Equipage</span>
					<span>+{sheet.stats.technick_hp_bonus}</span>
				</div>
			{/if}
		</div>
	</Sheet.Content>
</Sheet.Root>

<!-- MANA MANAGEMENT SHEET -->
<Sheet.Root bind:open={mpSheetOpen}>
	<Sheet.Content side="right" class="flex w-full flex-col gap-5 overflow-y-auto p-6 sm:max-w-md">
		<Sheet.Header>
			<Sheet.Title class="font-serif text-xl font-bold">Mana Points (MP)</Sheet.Title>
			<Sheet.Description>
				Manage current Mana Points for magick spells and channelled abilities.
			</Sheet.Description>
		</Sheet.Header>

		<Separator />

		<div class="flex flex-col gap-3 rounded-xl border border-border bg-muted/25 p-4">
			<div class="flex items-center justify-between">
				<span class="text-xs font-bold text-muted-foreground uppercase">Current / Max MP</span>
				<span class="font-mono text-2xl font-bold text-foreground">
					{sheet.play_state.mp_current} / {sheet.stats.max_mp}
				</span>
			</div>
			<div class="h-2.5 w-full overflow-hidden rounded-full bg-muted">
				<div
					class="h-full rounded-full bg-teal-500 transition-all"
					style:width={`${sheet.stats.max_mp > 0 ? Math.min(100, Math.round((sheet.play_state.mp_current / sheet.stats.max_mp) * 100)) : 0}%`}
				></div>
			</div>
		</div>

		{#if canEdit}
			<Field.FieldGroup class="flex flex-col gap-4">
				<Field.Field>
					<Field.FieldLabel for="sheet-mp-custom-delta">
						Custom Spend / Restore MP Amount
					</Field.FieldLabel>
					<div class="flex items-center gap-2">
						<Input
							id="sheet-mp-custom-delta"
							type="number"
							min="1"
							class="w-24 font-mono font-bold"
							bind:value={customMpAmount}
						/>
						<Button
							type="button"
							variant="outline"
							size="sm"
							onclick={() => onAdjustMp(-Math.max(1, Math.trunc(customMpAmount || 1)))}
						>
							<span>Spend (-{Math.max(1, Math.trunc(customMpAmount || 1))})</span>
						</Button>
						<Button
							type="button"
							variant="default"
							size="sm"
							onclick={() => onAdjustMp(Math.max(1, Math.trunc(customMpAmount || 1)))}
						>
							<span>Restore (+{Math.max(1, Math.trunc(customMpAmount || 1))})</span>
						</Button>
					</div>
				</Field.Field>

				<Field.Field>
					<Field.FieldLabel for="sheet-mp-exact">Set Exact Current MP</Field.FieldLabel>
					<div class="flex items-center gap-2">
						<Input
							id="sheet-mp-exact"
							type="number"
							min="0"
							max={sheet.stats.max_mp}
							value={sheet.play_state.mp_current}
							onchange={(e) =>
								onSetExactMp(Number.parseInt((e.currentTarget as HTMLInputElement).value, 10))}
							class="w-28 font-mono font-bold"
						/>
						<Button
							type="button"
							variant="outline"
							size="sm"
							onclick={() => onSetExactMp(sheet.stats.max_mp)}
						>
							<span>Full MP ({sheet.stats.max_mp})</span>
						</Button>
					</div>
				</Field.Field>
			</Field.FieldGroup>
		{/if}

		<div class="flex flex-col gap-1.5 rounded-xl border border-border/70 bg-card p-3.5 text-xs">
			<span class="font-bold text-muted-foreground uppercase">MP Calculation Breakdown</span>
			<div class="flex justify-between font-mono">
				<span class="text-muted-foreground">Level 1 Base + Mnd</span>
				<span>{sheet.stats.lv1_mp}</span>
			</div>
			{#if sheet.level > 1}
				<div class="flex justify-between font-mono">
					<span class="text-muted-foreground">Levels 2–{sheet.level}</span>
					<span>+{(sheet.level - 1) * sheet.stats.per_level_mp}</span>
				</div>
			{/if}
			{#if sheet.stats.technick_mp_bonus > 0}
				<div class="flex justify-between font-mono">
					<span class="text-muted-foreground">Effects &amp; Equipage</span>
					<span>+{sheet.stats.technick_mp_bonus}</span>
				</div>
			{/if}
		</div>
	</Sheet.Content>
</Sheet.Root>

<!-- BREAK GAUGE SHEET -->
<Sheet.Root bind:open={breakSheetOpen}>
	<Sheet.Content side="right" class="flex w-full flex-col gap-5 overflow-y-auto p-6 sm:max-w-md">
		<Sheet.Header>
			<Sheet.Title class="font-serif text-xl font-bold">Break Gauge Track</Sheet.Title>
			<Sheet.Description>
				When a single attack deals damage equal to or greater than your Break Threshold ({sheet
					.stats.break_threshold}), move 1 step down the Break Gauge.
			</Sheet.Description>
		</Sheet.Header>

		<Separator />

		<div
			class="flex items-center justify-between rounded-xl border border-border bg-muted/25 p-3.5"
		>
			<div class="flex flex-col">
				<span class="text-xs font-bold text-muted-foreground uppercase">Break Threshold</span>
				<span class="text-xs text-muted-foreground">
					Fortitude ({sheet.stats.defences.fort}) + Bonuses
				</span>
			</div>
			<span class="font-mono text-2xl font-bold text-foreground">
				{sheet.stats.break_threshold}
			</span>
		</div>

		<div class="flex flex-col gap-2">
			<span class="text-xs font-bold text-muted-foreground uppercase">
				Select Break Gauge Step
			</span>
			<div class="flex flex-col gap-2">
				{#each [0, -1, -2, -3, -4, -5] as step (step)}
					{@const isCurrentStep = sheet.play_state.break_gauge === step}
					{@const stepInfo = BREAK_GAUGE_LABELS[step]}
					<button
						type="button"
						disabled={!canEdit}
						onclick={() => onSetBreakGauge(step)}
						class={cn(
							'flex flex-col gap-0.5 rounded-xl border p-3 text-left transition-colors',
							isCurrentStep
								? step <= -3
									? 'border-destructive bg-destructive/10'
									: 'border-primary bg-primary/10 ring-1 ring-primary'
								: 'border-border bg-card hover:bg-muted/40'
						)}
					>
						<div class="flex items-center justify-between gap-2">
							<span class="font-mono text-sm font-bold text-foreground">
								{stepInfo?.label ?? `Step ${step}`}
							</span>
							{#if isCurrentStep}
								<Badge variant={step <= -3 ? 'destructive' : 'default'}>Current</Badge>
							{/if}
						</div>
						<span class="text-xs text-muted-foreground">
							{stepInfo?.effect ?? ''}
						</span>
					</button>
				{/each}
			</div>
		</div>
	</Sheet.Content>
</Sheet.Root>
