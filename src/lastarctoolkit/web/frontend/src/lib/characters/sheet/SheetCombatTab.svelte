<script lang="ts">
	import {
		ATTRIBUTES,
		ATTRIBUTE_ABBR,
		ATTRIBUTE_NAMES,
		formatSignedModifier,
		type BreakGaugePenalties
	} from '#lib/characters/calculator.js';
	import type {
		AttributeKey,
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
	import { cn } from '#lib/utils.js';
	import {
		ArrowRight01Icon,
		CheckmarkCircle02Icon,
		CircleIcon,
		Shield01Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

	interface Props {
		sheet: ComputedCharacterSheet;
		canEdit: boolean;
		saving: boolean;
		mobileTab: 'combat' | 'skills';
		maxAttributeScore: number;
		breakPenalties: BreakGaugePenalties;
		toggleableEffects: CharacterEffect[];
		visibleSkills: ComputedSkillEntry[];
		skillsTrainedOnlyFilter: boolean;
		resolveWeaponAttack: (weapon: CharacterEquipmentItem) => WeaponAttackSummary;
		onSelectWeaponSkill: (wpnKey: string, skillName: string) => void;
		onToggleSituationalEffect: (effectId: string) => void;
		onToggleSkillsFilter: (pressed: boolean) => void;
		onTriggerSecondWind: () => void;
		onCycleHeroPoints: () => void;
		onTriggerFullRest: () => void;
		onOpenBreakSheet: () => void;
		onOpenEquipageTab: () => void;
		onOpenSkillsTab: () => void;
		onInspectEquipage: (item: CharacterEquipmentItem) => void;
		onInspectSkill: (skill: ComputedSkillEntry) => void;
	}

	let {
		sheet,
		canEdit,
		saving,
		mobileTab,
		maxAttributeScore,
		breakPenalties,
		toggleableEffects,
		visibleSkills,
		skillsTrainedOnlyFilter,
		resolveWeaponAttack,
		onSelectWeaponSkill,
		onToggleSituationalEffect,
		onToggleSkillsFilter,
		onTriggerSecondWind,
		onCycleHeroPoints,
		onTriggerFullRest,
		onOpenBreakSheet,
		onOpenEquipageTab,
		onOpenSkillsTab,
		onInspectEquipage,
		onInspectSkill
	}: Props = $props();

	let secondWindRemaining = $derived(
		Math.max(0, sheet.stats.second_wind_uses - sheet.play_state.second_wind_used)
	);

	let skillsByAttribute = $derived.by(() => {
		const grouped: Record<AttributeKey, ComputedSkillEntry[]> = {
			str: [],
			vit: [],
			agi: [],
			int: [],
			mnd: [],
			chr: []
		};
		for (const sk of visibleSkills) {
			const attrKey = sk.attribute.trim().toLowerCase() as AttributeKey;
			if (attrKey in grouped) {
				grouped[attrKey].push(sk);
			}
		}
		return grouped;
	});

	let mobileSummaryGroups = $derived.by(() => {
		const trainedByAttr: {
			attrKey: AttributeKey;
			skills: ComputedSkillEntry[];
		}[] = [];

		for (const attrKey of ATTRIBUTES) {
			const trained = sheet.skills.list.filter(
				(sk) => sk.attribute.trim().toLowerCase() === attrKey && sk.trained
			);
			if (trained.length > 0) {
				trainedByAttr.push({ attrKey, skills: trained });
			}
		}

		trainedByAttr.sort(
			(a, b) => sheet.attributes_detail[b.attrKey].final - sheet.attributes_detail[a.attrKey].final
		);

		return trainedByAttr.slice(0, 3);
	});
</script>

<!-- MOBILE QUICK ACTION BAR (Combat tab only, < lg) -->
{#if mobileTab === 'combat'}
	<section aria-label="Quick live-play actions" class="grid grid-cols-3 gap-2 lg:hidden">
		<button
			type="button"
			disabled={!canEdit || saving || secondWindRemaining <= 0}
			onclick={onTriggerSecondWind}
			class={cn(
				'flex min-h-12 min-w-0 flex-col items-center justify-center rounded-xl border px-2 py-1.5 text-center transition-colors',
				canEdit && secondWindRemaining > 0
					? 'border-secondary/60 bg-secondary text-secondary-foreground hover:opacity-90'
					: 'cursor-not-allowed border-border bg-muted/50 text-muted-foreground opacity-60'
			)}
		>
			<span class="max-w-full truncate text-xs font-semibold">Second Wind</span>
			<span class="font-mono text-[11px] tabular-nums opacity-90">
				Heal {sheet.stats.second_wind_heal} ({secondWindRemaining}/{sheet.stats.second_wind_uses})
			</span>
		</button>

		<button
			type="button"
			disabled={!canEdit || saving}
			onclick={onCycleHeroPoints}
			class={cn(
				'flex min-h-12 min-w-0 flex-col items-center justify-center rounded-xl border border-border bg-card px-2 py-1.5 text-center transition-colors',
				canEdit ? 'hover:border-primary/60' : 'cursor-default opacity-80'
			)}
		>
			<span class="max-w-full truncate text-xs font-semibold text-foreground">Hero Pts</span>
			<span class="font-mono text-[11px] font-bold text-primary tabular-nums">
				{sheet.play_state.hero_points_current} / {sheet.stats.hero_points_max}
			</span>
		</button>

		<button
			type="button"
			disabled={!canEdit || saving}
			onclick={onTriggerFullRest}
			class={cn(
				'flex min-h-12 min-w-0 flex-col items-center justify-center rounded-xl border border-border bg-card px-2 py-1.5 text-center transition-colors',
				canEdit ? 'hover:border-primary/60' : 'cursor-not-allowed opacity-60'
			)}
		>
			<span class="max-w-full truncate text-xs font-semibold text-foreground">Full Rest</span>
			<span class="font-mono text-[11px] text-muted-foreground">Reset</span>
		</button>
	</section>
{/if}

<!-- SECTION 1: EQUIPPED WEAPONS, ACTIVE DEFENCE & SITUATIONAL EFFECTS -->
<section
	aria-label="Equipped Weapons and Actions"
	class={cn('flex min-w-0 flex-col gap-3', mobileTab === 'skills' && 'hidden lg:flex')}
>
	<div class="flex flex-wrap items-center justify-between gap-2">
		<h2 class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
			Equipped Weapons &amp; Actions
		</h2>
		<button
			type="button"
			onclick={onOpenBreakSheet}
			class={cn(
				'font-mono text-xs font-semibold tabular-nums transition-colors hover:underline',
				breakPenalties.roll_penalty < 0 ? 'text-destructive' : 'text-secondary dark:text-accent'
			)}
		>
			{#if breakPenalties.roll_penalty < 0}
				Break Penalty Applied: {breakPenalties.roll_penalty}
			{:else}
				Break Thr {sheet.stats.break_threshold} · Step 0
			{/if}
		</button>
	</div>

	{#if sheet.equipment.equipped_weapons.length === 0 && !sheet.equipment.equipped_armour && !sheet.equipment.equipped_shield}
		<Card.Root class="rounded-xl border-border/80 py-8">
			<Empty.Root>
				<Empty.Header>
					<Empty.Title>No weapons or armour equipped</Empty.Title>
					<Empty.Description>
						Equip weapons, armour, or shields from Equipage to see active attack rolls and defences
						here.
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
		<!-- Equipped Weapons Grid (2-col on md+, full-width touch cards on mobile) -->
		{#if sheet.equipment.equipped_weapons.length > 0}
			<div class="grid grid-cols-1 gap-3 md:grid-cols-2">
				{#each sheet.equipment.equipped_weapons as wpn (`wpn-${wpn.category}-${wpn.name}`)}
					{@const wpnKey = `${wpn.category}:${wpn.name}`}
					{@const atk = resolveWeaponAttack(wpn)}
					{@const effectiveAtkMod = atk.attack_mod + breakPenalties.roll_penalty}
					<div
						class="flex min-w-0 flex-col gap-2.5 rounded-xl border border-border/80 bg-card p-3.5 transition-colors hover:border-primary/50"
					>
						<div class="flex items-start justify-between gap-2">
							<button
								type="button"
								onclick={() => onInspectEquipage(wpn)}
								class="min-w-0 flex-1 text-left font-serif text-base leading-snug font-bold break-words text-foreground underline decoration-primary/35 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
							>
								{wpn.name}
							</button>
							<span
								class={cn(
									'shrink-0 rounded-md px-2.5 py-0.5 font-mono text-sm font-bold whitespace-nowrap tabular-nums',
									breakPenalties.roll_penalty < 0
										? 'bg-destructive text-destructive-foreground'
										: 'bg-primary text-primary-foreground'
								)}
								title={breakPenalties.roll_penalty < 0
									? `Base ${formatSignedModifier(atk.attack_mod)} (${breakPenalties.roll_penalty} Break Gauge) via ${atk.skill_name}`
									: `${atk.skill_name} attack modifier`}
							>
								{formatSignedModifier(effectiveAtkMod)} Atk
							</span>
						</div>

						<div
							class="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 font-mono text-xs tabular-nums"
						>
							<span class="min-w-0 font-semibold text-secondary dark:text-accent">
								{wpn.damage ?? '1d6'}{atk.damage_mod !== 0
									? formatSignedModifier(atk.damage_mod)
									: ''}{wpn.damage_type ? ` ${wpn.damage_type}` : ''}
							</span>
							<span class="shrink-0 text-muted-foreground">
								{[
									atk.skill_name,
									atk.finesse_applied ? 'Finesse' : null,
									atk.is_light ? 'Light' : null,
									atk.can_be_thrown ? 'Thrown' : null
								]
									.filter(Boolean)
									.join(' · ')}
							</span>
						</div>

						{#if (atk.applied_weapon_effects?.length ?? 0) > 0 || atk.skill_options.length > 1}
							<div
								class="flex flex-wrap items-center justify-between gap-2 border-t border-border/60 pt-2"
							>
								{#if (atk.applied_weapon_effects?.length ?? 0) > 0}
									<div class="flex flex-wrap items-center gap-1">
										{#each atk.applied_weapon_effects ?? [] as effLabel (effLabel)}
											<Badge
												variant="secondary"
												class="rounded-full px-2 py-0 font-mono text-[10px]"
											>
												{effLabel}
											</Badge>
										{/each}
									</div>
								{/if}

								{#if atk.skill_options.length > 1}
									<div class="flex flex-wrap items-center gap-1">
										{#each atk.skill_options as opt (opt.skill_name)}
											{@const effectiveOptMod = opt.attack_mod + breakPenalties.roll_penalty}
											<button
												type="button"
												onclick={() => onSelectWeaponSkill(wpnKey, opt.skill_name)}
												class={cn(
													'rounded-full border px-2 py-0.5 font-mono text-[10px] font-semibold tabular-nums transition-colors',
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
			</div>
		{/if}

		<!-- Equipped Armour & Shield -->
		{#if sheet.equipment.equipped_armour || sheet.equipment.equipped_shield}
			<div class="grid grid-cols-1 gap-3 md:grid-cols-2">
				{#if sheet.equipment.equipped_armour}
					{@const arm = sheet.equipment.equipped_armour}
					<div
						class="flex min-w-0 flex-col gap-1.5 rounded-xl border border-border/80 bg-card/70 p-3.5"
					>
						<div class="flex items-start justify-between gap-2">
							<button
								type="button"
								onclick={() => onInspectEquipage(arm)}
								class="inline-flex min-w-0 flex-1 items-center gap-1.5 text-left font-serif text-sm font-bold break-words text-foreground underline decoration-primary/35 underline-offset-4 hover:text-primary"
							>
								<HugeiconsIcon
									icon={Shield01Icon}
									strokeWidth={2}
									class="size-4 shrink-0 text-secondary dark:text-accent"
								/>
								<span class="min-w-0 break-words">{arm.name}</span>
							</button>
							<Badge variant="outline" class="shrink-0 rounded-full text-[10px]">Armour</Badge>
						</div>
						<div
							class="flex flex-wrap items-center gap-x-2 gap-y-0.5 font-mono text-xs text-muted-foreground tabular-nums"
						>
							<span class="font-semibold text-secondary dark:text-accent">
								DR {sheet.stats.damage_reduction}
							</span>
							{#if arm.reflex_bonus}
								<span>· +{arm.reflex_bonus} Ref</span>
							{/if}
							<span>· ACP -{sheet.equipment.effective_acp}</span>
						</div>
					</div>
				{/if}

				{#if sheet.equipment.equipped_shield}
					{@const shd = sheet.equipment.equipped_shield}
					<div
						class="flex min-w-0 flex-col gap-1.5 rounded-xl border border-border/80 bg-card/70 p-3.5"
					>
						<div class="flex items-start justify-between gap-2">
							<button
								type="button"
								onclick={() => onInspectEquipage(shd)}
								class="inline-flex min-w-0 flex-1 items-center gap-1.5 text-left font-serif text-sm font-bold break-words text-foreground underline decoration-primary/35 underline-offset-4 hover:text-primary"
							>
								<HugeiconsIcon
									icon={Shield01Icon}
									strokeWidth={2}
									class="size-4 shrink-0 text-secondary dark:text-accent"
								/>
								<span class="min-w-0 break-words">{shd.name}</span>
							</button>
							<Badge variant="outline" class="shrink-0 rounded-full text-[10px]">Shield</Badge>
						</div>
						<div
							class="flex flex-wrap items-center gap-x-2 gap-y-0.5 font-mono text-xs text-muted-foreground tabular-nums"
						>
							<span>{shd.category}</span>
							{#if shd.reflex_bonus}
								<span class="font-semibold text-secondary dark:text-accent">
									· +{shd.reflex_bonus} Ref
								</span>
							{/if}
						</div>
					</div>
				{/if}
			</div>
		{/if}
	{/if}

	<!-- Toggleable Active Talent / Technick / Item Effects -->
	{#if toggleableEffects.length > 0}
		<div class="flex flex-wrap items-center gap-2">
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
						'inline-flex min-h-9 max-w-full items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold transition-colors',
						eff.active
							? 'border-primary bg-primary/15 text-primary'
							: 'border-border bg-card text-muted-foreground hover:border-primary/50 hover:text-foreground',
						!canEdit && 'cursor-default opacity-80'
					)}
				>
					<HugeiconsIcon
						icon={eff.active ? CheckmarkCircle02Icon : CircleIcon}
						strokeWidth={2}
						class="size-3.5 shrink-0"
					/>
					<span class="truncate">{eff.source_name} ({eff.label})</span>
				</button>
			{/each}
		</div>
	{/if}
</section>

<!-- MOBILE COMPACT KEY ATTRIBUTES & TRAINED SKILLS PREVIEW (Combat tab only, < lg) -->
{#if mobileTab === 'combat'}
	<section aria-label="Key Attributes and Trained Skills" class="flex flex-col gap-2.5 lg:hidden">
		<div class="flex items-center justify-between gap-2">
			<h2 class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
				Key Attributes &amp; Trained Skills
			</h2>
			<button
				type="button"
				onclick={onOpenSkillsTab}
				class="inline-flex shrink-0 items-center gap-1 text-xs font-semibold text-secondary hover:underline dark:text-accent"
			>
				<span>All Skills</span>
				<HugeiconsIcon icon={ArrowRight01Icon} strokeWidth={2} class="size-3.5" />
			</button>
		</div>

		<!-- Compact 6-Attribute Strip -->
		<div class="grid grid-cols-3 gap-1.5 sm:grid-cols-6">
			{#each ATTRIBUTES as attrKey (attrKey)}
				{@const d = sheet.attributes_detail[attrKey]}
				{@const isPeak = d.final === maxAttributeScore && d.final > 10}
				<button
					type="button"
					onclick={onOpenSkillsTab}
					class={cn(
						'flex min-w-0 flex-col items-center justify-center rounded-lg border bg-card px-2 py-1.5 text-center transition-colors hover:border-primary/50',
						isPeak ? 'border-secondary dark:border-accent' : 'border-border/80'
					)}
				>
					<span
						class={cn(
							'font-mono text-[10px] font-bold uppercase',
							isPeak ? 'text-secondary dark:text-accent' : 'text-muted-foreground'
						)}
					>
						{ATTRIBUTE_ABBR[attrKey]}
					</span>
					<div class="flex items-baseline gap-1 font-mono tabular-nums">
						<span class="text-sm font-bold text-foreground">{d.final}</span>
						<span class="text-[11px] font-semibold text-muted-foreground">
							{formatSignedModifier(d.modifier)}
						</span>
					</div>
				</button>
			{/each}
		</div>

		<!-- Top Trained Skill Groups -->
		{#if mobileSummaryGroups.length > 0}
			<div class="flex flex-col gap-2">
				{#each mobileSummaryGroups as group (group.attrKey)}
					{@const attr = sheet.attributes_detail[group.attrKey]}
					{@const isPeak = attr.final === maxAttributeScore && attr.final > 10}
					<div class="flex flex-col gap-1.5 rounded-xl border border-border/80 bg-card p-3">
						<div class="flex items-center justify-between gap-2 border-b border-border/70 pb-1.5">
							<span
								class={cn(
									'font-serif text-sm font-bold',
									isPeak ? 'text-secondary dark:text-accent' : 'text-foreground'
								)}
							>
								{ATTRIBUTE_ABBR[group.attrKey]}
								{attr.final}
							</span>
							<span
								class={cn(
									'font-mono text-sm font-bold tabular-nums',
									isPeak ? 'text-secondary dark:text-accent' : 'text-foreground'
								)}
							>
								{formatSignedModifier(attr.modifier)}
							</span>
						</div>

						{#each group.skills as sk (sk.name)}
							{@const effectiveSkillMod = sk.modifier + breakPenalties.roll_penalty}
							<div class="flex items-center justify-between gap-2 text-xs">
								<button
									type="button"
									onclick={() => onInspectSkill(sk)}
									class="min-w-0 truncate text-left font-medium text-foreground hover:text-primary"
								>
									{sk.name}
									<span class="text-muted-foreground">
										({sk.focused ? 'Focus' : 'Trained'})
									</span>
								</button>
								<span
									class={cn(
										'shrink-0 font-mono text-xs font-bold tabular-nums',
										breakPenalties.roll_penalty < 0
											? 'text-destructive'
											: sk.focused
												? 'text-secondary dark:text-accent'
												: 'text-foreground'
									)}
								>
									{formatSignedModifier(effectiveSkillMod)}
								</span>
							</div>
						{/each}
					</div>
				{/each}
			</div>
		{/if}
	</section>
{/if}

<!-- SECTION 2: ATTRIBUTE-GROUPED SKILLS (Always shown on Desktop lg+, shown on Skills tab on Mobile) -->
<section
	aria-label="Attributes and Skills"
	class={cn('flex min-w-0 flex-col gap-3', mobileTab === 'combat' && 'hidden lg:flex')}
>
	<div class="flex flex-wrap items-center justify-between gap-2">
		<div class="flex flex-wrap items-baseline gap-x-2.5 gap-y-1">
			<h2 class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
				Attributes &amp; Skills
			</h2>
			<span class="font-mono text-xs text-muted-foreground tabular-nums">
				Trained {sheet.skills.slots_used}/{sheet.skills.slots_total}
				{#if sheet.equipment.effective_acp > 0}
					· ACP -{sheet.equipment.effective_acp}
				{/if}
				{#if breakPenalties.roll_penalty < 0}
					· <strong class="text-destructive">Break {breakPenalties.roll_penalty}</strong>
				{/if}
			</span>
		</div>

		<label
			class="inline-flex min-h-9 cursor-pointer items-center gap-2 rounded-full border border-border bg-card px-3 py-1 text-xs font-semibold text-foreground transition-colors hover:border-primary/50"
		>
			<input
				type="checkbox"
				checked={skillsTrainedOnlyFilter}
				onchange={(e) => onToggleSkillsFilter((e.currentTarget as HTMLInputElement).checked)}
				class="size-3.5 rounded border-border bg-background text-primary focus:ring-0"
			/>
			<span>Trained Only</span>
		</label>
	</div>

	<div class="grid grid-cols-1 gap-3 md:grid-cols-2">
		{#each ATTRIBUTES as attrKey (attrKey)}
			{@const d = sheet.attributes_detail[attrKey]}
			{@const isPeak = d.final === maxAttributeScore && d.final > 10}
			{@const attrSkills = skillsByAttribute[attrKey]}

			<div
				class={cn(
					'flex min-w-0 flex-col gap-2.5 rounded-xl border bg-card p-3.5',
					isPeak ? 'border-secondary/80 dark:border-accent/70' : 'border-border/80'
				)}
			>
				<!-- Attribute Header -->
				<div class="flex items-baseline justify-between gap-2 border-b border-border/70 pb-2">
					<div class="flex min-w-0 flex-wrap items-baseline gap-x-1.5 gap-y-0.5">
						<span
							class={cn(
								'font-serif text-base font-bold',
								isPeak ? 'text-secondary dark:text-accent' : 'text-foreground'
							)}
						>
							{ATTRIBUTE_ABBR[attrKey]}
							{d.final}
						</span>
						<span class="font-mono text-[11px] text-muted-foreground tabular-nums">
							Cap {d.cap}
						</span>
					</div>

					<span
						class={cn(
							'shrink-0 font-mono text-base font-bold tabular-nums',
							isPeak ? 'text-secondary dark:text-accent' : 'text-foreground'
						)}
					>
						{formatSignedModifier(d.modifier)}
					</span>
				</div>

				<!-- Skills List (or Vitality Derived Summary) -->
				{#if attrKey === 'vit'}
					<div class="flex flex-col gap-1.5 text-xs">
						<p class="text-muted-foreground">
							{ATTRIBUTE_NAMES.vit} governs Hit Points, Fortitude Defence, and Break Threshold.
						</p>
						<div
							class="flex items-center justify-between gap-2 rounded-lg bg-muted/35 px-2.5 py-1.5"
						>
							<span class="text-muted-foreground">Fortitude Defence</span>
							<span class="font-mono font-bold text-foreground tabular-nums">
								{sheet.stats.defences.fort}
							</span>
						</div>
						<div
							class="flex items-center justify-between gap-2 rounded-lg bg-muted/35 px-2.5 py-1.5"
						>
							<span class="text-muted-foreground">Break Threshold</span>
							<span class="font-mono font-bold text-secondary tabular-nums dark:text-accent">
								{sheet.stats.break_threshold}
							</span>
						</div>
					</div>
				{:else if attrSkills.length === 0}
					<p class="py-1 text-xs text-muted-foreground">
						No trained {ATTRIBUTE_NAMES[attrKey]} skills.
					</p>
				{:else}
					<div class="flex flex-col gap-1">
						{#each attrSkills as sk (sk.name)}
							{@const effectiveSkillMod = sk.modifier + breakPenalties.roll_penalty}
							<div
								class={cn(
									'flex items-center justify-between gap-2 rounded-lg px-2 py-1 text-xs transition-colors hover:bg-muted/45',
									sk.trained && 'bg-muted/30'
								)}
								title={breakPenalties.roll_penalty < 0
									? `Base ${formatSignedModifier(sk.modifier)} (${breakPenalties.roll_penalty} Break Gauge)`
									: undefined}
							>
								<div class="flex min-w-0 flex-1 flex-wrap items-center gap-1.5">
									<button
										type="button"
										onclick={() => onInspectSkill(sk)}
										class="min-w-0 text-left font-medium break-words text-foreground underline decoration-primary/30 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
									>
										{sk.name}
									</button>
									{#if sk.focused}
										<Badge variant="secondary" class="h-4 rounded px-1.5 text-[10px] font-semibold">
											Focus
										</Badge>
									{:else if sk.trained}
										<Badge variant="outline" class="h-4 rounded px-1.5 text-[10px] font-semibold">
											Trained
										</Badge>
									{/if}
									{#if !sk.can_use}
										<Badge variant="outline" class="h-4 rounded px-1.5 text-[10px] opacity-70">
											Trained Only
										</Badge>
									{/if}
								</div>

								<span
									class={cn(
										'shrink-0 font-mono text-xs font-bold tabular-nums',
										!sk.can_use
											? 'text-muted-foreground/50'
											: breakPenalties.roll_penalty < 0
												? 'text-destructive'
												: sk.focused
													? 'text-secondary dark:text-accent'
													: sk.trained
														? 'text-foreground'
														: 'text-muted-foreground'
									)}
								>
									{formatSignedModifier(effectiveSkillMod)}
								</span>
							</div>
						{/each}
					</div>
				{/if}
			</div>
		{/each}
	</div>
</section>
