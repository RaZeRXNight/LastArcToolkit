<script lang="ts">
	import {
		ATTRIBUTES,
		ATTRIBUTE_ABBR,
		formatSignedModifier,
		type BreakGaugePenalties
	} from '#lib/characters/calculator.js';
	import type {
		CharacterEffect,
		CharacterEquipmentItem,
		ComputedCharacterSheet,
		ComputedSkillEntry,
		WeaponAttackSummary
	} from '#lib/characters/types.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Empty from '#lib/components/ui/empty/index.js';
	import { Toggle } from '#lib/components/ui/toggle/index.js';
	import { cn } from '#lib/utils.js';

	interface Props {
		sheet: ComputedCharacterSheet;
		canEdit: boolean;
		maxAttributeScore: number;
		breakPenalties: BreakGaugePenalties;
		toggleableEffects: CharacterEffect[];
		visibleSkills: ComputedSkillEntry[];
		skillsTrainedOnlyFilter: boolean;
		resolveWeaponAttack: (weapon: CharacterEquipmentItem) => WeaponAttackSummary;
		onSelectWeaponSkill: (wpnKey: string, skillName: string) => void;
		onToggleSituationalEffect: (effectId: string) => void;
		onToggleSkillsFilter: (pressed: boolean) => void;
		onOpenBreakSheet: () => void;
		onOpenEquipageTab: () => void;
		onInspectEquipage: (item: CharacterEquipmentItem) => void;
		onInspectSkill: (skill: ComputedSkillEntry) => void;
	}

	let {
		sheet,
		canEdit,
		maxAttributeScore,
		breakPenalties,
		toggleableEffects,
		visibleSkills,
		skillsTrainedOnlyFilter,
		resolveWeaponAttack,
		onSelectWeaponSkill,
		onToggleSituationalEffect,
		onToggleSkillsFilter,
		onOpenBreakSheet,
		onOpenEquipageTab,
		onInspectEquipage,
		onInspectSkill
	}: Props = $props();
</script>

<!-- SECTION 1: CORE ATTRIBUTES (Compact 3x2 Horizontal Cards) -->
<div class="flex shrink-0 flex-col gap-2">
	<h2 class="font-serif text-lg font-bold text-foreground">Core Attributes</h2>

	<div class="grid grid-cols-2 gap-2.5 sm:grid-cols-3">
		{#each ATTRIBUTES as attrKey (attrKey)}
			{@const d = sheet.attributes_detail[attrKey]}
			{@const isPeak = d.final === maxAttributeScore && d.final > 10}
			<div
				class={cn(
					'flex items-center justify-between rounded-2xl border bg-card/80 px-3.5 py-2.5 transition-colors',
					isPeak ? 'border-accent/70' : 'border-border/80'
				)}
			>
				<div class="flex flex-col">
					<span
						class={cn(
							'font-mono text-xs font-bold uppercase',
							isPeak ? 'text-accent' : 'text-muted-foreground'
						)}
					>
						{ATTRIBUTE_ABBR[attrKey]}
					</span>
					<span class="font-mono text-[10px] text-muted-foreground">
						Cap {d.cap}
					</span>
				</div>

				<div class="flex items-center gap-1.5">
					<span class="font-mono text-xl font-bold text-foreground">
						{d.final}
					</span>
					<Badge
						variant={d.modifier >= 0 ? 'default' : 'secondary'}
						class="rounded-full px-2 py-0.5 font-mono text-[11px] font-bold"
					>
						{formatSignedModifier(d.modifier)}
					</Badge>
				</div>
			</div>
		{/each}
	</div>
</div>

<!-- SECTION 2: PRIMARY ATTACK & EQUIPPED DEFENCE (Fixed height & scrollable) -->
<div class="flex shrink-0 flex-col gap-2">
	<div class="flex flex-wrap items-center justify-between gap-2">
		<h2 class="font-serif text-lg font-bold text-foreground">
			Primary Attack &amp; Equipped Defence
		</h2>
		<button
			type="button"
			onclick={onOpenBreakSheet}
			class="font-mono text-xs text-muted-foreground hover:text-primary"
		>
			Break Threshold: <strong class="text-foreground">{sheet.stats.break_threshold}</strong>
			· Break Step:
			<strong
				class={cn(
					breakPenalties.step <= -3
						? 'text-destructive'
						: breakPenalties.step < 0
							? 'text-primary'
							: 'text-foreground'
				)}
			>
				{breakPenalties.step === 0
					? '0 (OK)'
					: `${breakPenalties.step} (${breakPenalties.roll_penalty} rolls/def)`}
			</strong>
		</button>
	</div>

	{#if toggleableEffects.length > 0}
		<div
			class="flex flex-wrap items-center gap-1.5 rounded-xl border border-border/70 bg-muted/20 px-3 py-2"
		>
			<span class="text-[10px] font-bold tracking-wider text-muted-foreground uppercase">
				Situational Effects:
			</span>
			{#each toggleableEffects as eff (eff.id)}
				<button
					type="button"
					disabled={!canEdit}
					aria-pressed={eff.active}
					onclick={() => onToggleSituationalEffect(eff.id)}
					title={canEdit
						? `${eff.source_name}: click to ${eff.active ? 'deactivate' : 'activate'}`
						: `${eff.source_name} (${eff.active ? 'Active' : 'Inactive'})`}
					class={cn(
						'inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 font-mono text-[10px] font-semibold transition-colors',
						eff.active
							? 'border-primary bg-primary text-primary-foreground'
							: 'border-border bg-background text-muted-foreground hover:border-primary/60 hover:text-foreground',
						!canEdit && 'cursor-default opacity-80'
					)}
				>
					<span>{eff.source_name}: {eff.label}</span>
				</button>
			{/each}
		</div>
	{/if}

	<div class="flex h-52 flex-col gap-2.5 overflow-y-auto pr-1">
		{#if sheet.equipment.equipped_weapons.length === 0 && !sheet.equipment.equipped_armour && !sheet.equipment.equipped_shield}
			<Card.Root class="flex h-full items-center justify-center rounded-2xl p-4">
				<Empty.Root>
					<Empty.Header>
						<Empty.Title>No weapons or armour equipped</Empty.Title>
						<Empty.Description>
							Equip weapons, armour, or shields from Equipage to view active attack rolls and
							defences here.
						</Empty.Description>
					</Empty.Header>
					<Empty.Content>
						<Button variant="outline" size="sm" onclick={onOpenEquipageTab}>
							Open Equipage ({sheet.equipment.items.length})
						</Button>
					</Empty.Content>
				</Empty.Root>
			</Card.Root>
		{:else}
			<!-- Equipped Weapons -->
			{#each sheet.equipment.equipped_weapons as wpn (`wpn-${wpn.category}-${wpn.name}`)}
				{@const wpnKey = `${wpn.category}:${wpn.name}`}
				{@const atk = resolveWeaponAttack(wpn)}
				{@const effectiveAtkMod = atk.attack_mod + breakPenalties.roll_penalty}
				<div
					class="flex shrink-0 flex-col gap-2 rounded-2xl border border-primary/50 bg-card/80 p-4"
				>
					<div class="flex flex-wrap items-center justify-between gap-2">
						<button
							type="button"
							onclick={() => onInspectEquipage(wpn)}
							class="text-left font-serif text-lg font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
						>
							{wpn.name}
						</button>
						<Badge
							variant={breakPenalties.roll_penalty < 0 ? 'destructive' : 'default'}
							class="rounded-full px-3 py-0.5 font-mono text-xs font-bold"
							title={breakPenalties.roll_penalty < 0
								? `Base ${formatSignedModifier(atk.attack_mod)} (${breakPenalties.roll_penalty} Break Gauge)`
								: undefined}
						>
							{atk.skill_name}
							{formatSignedModifier(effectiveAtkMod)}
						</Badge>
					</div>

					<div class="font-mono text-xs text-muted-foreground">
						<span>
							Damage: <strong class="text-foreground"
								>{wpn.damage ?? '1d6'}{atk.damage_mod !== 0
									? ` ${formatSignedModifier(atk.damage_mod)}`
									: ''}</strong
							>
						</span>
						{#if wpn.damage_type}
							<span> · {wpn.damage_type}</span>
						{/if}
					</div>

					{#if atk.is_light || atk.can_be_thrown || atk.finesse_applied || (atk.applied_weapon_effects?.length ?? 0) > 0 || atk.skill_options.length > 1}
						<div class="flex flex-wrap items-center justify-between gap-2 pt-0.5">
							<div class="flex flex-wrap items-center gap-1.5">
								{#if atk.is_light}
									<Badge variant="secondary" class="rounded-md px-2 py-0.5 font-mono text-[10px]">
										Light · 1/10 Bulk
									</Badge>
								{/if}
								{#if atk.can_be_thrown}
									<Badge variant="outline" class="rounded-md px-2 py-0.5 text-[10px]">Thrown</Badge>
								{/if}
								{#if atk.finesse_applied}
									<Badge variant="default" class="rounded-md px-2 py-0.5 text-[10px]">
										Weapon Finesse
									</Badge>
								{/if}
								{#each atk.applied_weapon_effects ?? [] as effLabel (effLabel)}
									<Badge variant="default" class="rounded-md px-2 py-0.5 font-mono text-[10px]">
										{effLabel}
									</Badge>
								{/each}
							</div>

							{#if atk.skill_options.length > 1}
								<div class="flex items-center gap-1">
									{#each atk.skill_options as opt (opt.skill_name)}
										{@const effectiveOptMod = opt.attack_mod + breakPenalties.roll_penalty}
										<button
											type="button"
											onclick={() => onSelectWeaponSkill(wpnKey, opt.skill_name)}
											class={cn(
												'rounded-md border px-2 py-0.5 font-mono text-[10px] font-semibold transition-colors',
												atk.skill_name === opt.skill_name
													? breakPenalties.roll_penalty < 0
														? 'border-destructive bg-destructive text-destructive-foreground'
														: 'border-primary bg-primary text-primary-foreground'
													: 'border-border bg-background text-muted-foreground hover:text-foreground'
											)}
										>
											{opt.skill_name}
											{formatSignedModifier(effectiveOptMod)}
										</button>
									{/each}
								</div>
							{/if}
						</div>
					{/if}
				</div>
			{/each}

			<!-- Equipped Armour -->
			{#if sheet.equipment.equipped_armour}
				{@const arm = sheet.equipment.equipped_armour}
				<div
					class="flex shrink-0 flex-col gap-1.5 rounded-2xl border border-border/80 bg-card/80 p-4"
				>
					<div class="flex flex-wrap items-center justify-between gap-2">
						<button
							type="button"
							onclick={() => onInspectEquipage(arm)}
							class="text-left font-serif text-lg font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
						>
							{arm.name}
						</button>
						<Badge variant="default" class="rounded-full px-2.5 py-0.5 text-[11px] font-bold">
							Equipped
						</Badge>
					</div>

					{#if arm.description}
						<p class="line-clamp-2 text-xs leading-snug text-muted-foreground">
							{arm.description}
						</p>
					{/if}

					<div class="font-mono text-xs text-accent">
						<span>{arm.category}</span>
						<span> · DR {sheet.stats.damage_reduction}</span>
						{#if arm.reflex_bonus}
							<span> · +{arm.reflex_bonus} Reflex</span>
						{/if}
						<span> · Break Threshold {sheet.stats.break_threshold}</span>
					</div>
				</div>
			{/if}

			<!-- Equipped Shield -->
			{#if sheet.equipment.equipped_shield}
				{@const shd = sheet.equipment.equipped_shield}
				<div
					class="flex shrink-0 flex-col gap-1.5 rounded-2xl border border-border/80 bg-card/80 p-4"
				>
					<div class="flex flex-wrap items-center justify-between gap-2">
						<button
							type="button"
							onclick={() => onInspectEquipage(shd)}
							class="text-left font-serif text-lg font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
						>
							{shd.name}
						</button>
						<Badge variant="default" class="rounded-full px-2.5 py-0.5 text-[11px] font-bold">
							Equipped
						</Badge>
					</div>

					{#if shd.description}
						<p class="line-clamp-2 text-xs leading-snug text-muted-foreground">
							{shd.description}
						</p>
					{/if}

					<div class="font-mono text-xs text-accent">
						<span>{shd.category}</span>
						{#if shd.reflex_bonus}
							<span> · +{shd.reflex_bonus} Reflex</span>
						{/if}
					</div>
				</div>
			{/if}
		{/if}
	</div>
</div>

<!-- SECTION 3: SKILLS & PROFICIENCIES (Fills remaining height & scrolls) -->
<Card.Root class="flex min-h-48 flex-1 flex-col overflow-hidden rounded-2xl border-border/80 py-3">
	<Card.Header class="shrink-0 px-4 py-0 pb-2">
		<div class="flex flex-wrap items-center justify-between gap-2">
			<div class="flex flex-wrap items-baseline gap-2">
				<Card.Title class="font-serif text-lg font-bold">Skills &amp; Proficiencies</Card.Title>
				<span class="text-xs text-muted-foreground">
					Trained: {sheet.skills.slots_used}/{sheet.skills.slots_total}
					{#if sheet.equipment.effective_acp > 0}
						· ACP -{sheet.equipment.effective_acp}
					{/if}
					{#if breakPenalties.roll_penalty < 0}
						· <strong class="font-mono text-destructive">Break {breakPenalties.roll_penalty}</strong
						>
					{/if}
				</span>
			</div>
			<Toggle
				variant="outline"
				size="sm"
				pressed={skillsTrainedOnlyFilter}
				onPressedChange={onToggleSkillsFilter}
			>
				<span class="text-xs">
					{skillsTrainedOnlyFilter ? 'Trained Only' : 'All (27)'}
				</span>
			</Toggle>
		</div>
	</Card.Header>

	<Card.Content class="min-h-0 flex-1 overflow-hidden px-4 py-0">
		<div
			class="grid h-full max-h-96 grid-cols-1 gap-1.5 overflow-y-auto pr-1 sm:grid-cols-2 lg:max-h-none"
		>
			{#each visibleSkills as sk (sk.name)}
				{@const effectiveSkillMod = sk.modifier + breakPenalties.roll_penalty}
				<div
					class={cn(
						'flex items-center justify-between gap-2 rounded-xl border px-3 py-1.5 text-xs',
						sk.trained
							? 'border-primary/50 bg-primary/10 font-medium'
							: 'border-border/60 bg-background/50'
					)}
					title={breakPenalties.roll_penalty < 0
						? `Base ${formatSignedModifier(sk.modifier)} (${breakPenalties.roll_penalty} Break Gauge)`
						: undefined}
				>
					<div class="flex min-w-0 flex-wrap items-center gap-1.5">
						<button
							type="button"
							onclick={() => onInspectSkill(sk)}
							class="text-left font-bold text-foreground underline decoration-primary/40 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
						>
							{sk.name}
						</button>
						<span class="font-mono text-[10px] text-muted-foreground">
							({sk.attribute})
						</span>
						{#if sk.trained}
							<Badge variant="default" class="h-4 px-1.5 text-[9px]">Trained</Badge>
						{/if}
						{#if sk.focused}
							<Badge variant="secondary" class="h-4 px-1.5 text-[9px]">Focus +5</Badge>
						{/if}
						{#if !sk.can_use}
							<Badge variant="outline" class="h-4 px-1.5 text-[9px]">Trained Only</Badge>
						{/if}
					</div>

					<span
						class={cn(
							'font-mono text-sm font-bold',
							!sk.can_use
								? 'text-muted-foreground/50'
								: breakPenalties.roll_penalty < 0
									? 'text-destructive'
									: 'text-foreground'
						)}
					>
						{formatSignedModifier(effectiveSkillMod)}
					</span>
				</div>
			{/each}
		</div>
	</Card.Content>
</Card.Root>
