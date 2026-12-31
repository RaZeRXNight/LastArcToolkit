<script lang="ts">
	import {
		ACCESSORY_SLOT_COUNT,
		ATTRIBUTES,
		ATTRIBUTE_ABBR,
		ATTRIBUTE_NAMES,
		formatSignedModifier,
		getWeaponHandsRequired,
		type BreakGaugePenalties
	} from '#lib/characters/calculator.js';
	import type { ExtraActionsAttributeFilter } from '#lib/characters/extraActions.js';
	import type { UnifiedSheetFeature } from '#lib/characters/features.js';
	import type {
		AttributeKey,
		CharacterEffect,
		CharacterEquipmentItem,
		CharacterFeatureUseState,
		ComputedCharacterSheet,
		ComputedSkillEntry,
		DualWieldSummary,
		ShieldBlockSummary,
		WeaponAttackSummary
	} from '#lib/characters/types.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as ScrollArea from '#lib/components/ui/scroll-area/index.js';
	import type { EquipageTabFilter } from '#lib/shared/equipageFilters.js';
	import WeaponRangeDisplay from '#lib/shared/WeaponRangeDisplay.svelte';
	import { resolveEquipageWeaponRange } from '#lib/shared/weaponRanges.js';
	import { cn } from '#lib/utils.js';
	import {
		ArrowRight01Icon,
		Backpack01Icon,
		BookOpen01Icon,
		CheckmarkCircle02Icon,
		CircleIcon,
		Compass01Icon,
		Diamond01Icon,
		HandFistIcon,
		MinusSignIcon,
		PinIcon,
		Shield01Icon,
		ShoppingBag01Icon,
		SparklesIcon,
		Sword01Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';

	interface Props {
		sheet: ComputedCharacterSheet;
		canEdit: boolean;
		saving: boolean;
		mobileTab: 'combat' | 'skills';
		maxAttributeScore: number;
		breakPenalties: BreakGaugePenalties;
		dualWieldSummary: DualWieldSummary;
		canDualWield: boolean;
		dualWieldActive: boolean;
		effectsBySource: Record<string, CharacterEffect[]>;
		toggleableEffects: CharacterEffect[];
		pinnedFeatures?: UnifiedSheetFeature[];
		visibleSkills: ComputedSkillEntry[];
		skillsTrainedOnlyFilter: boolean;
		resolveWeaponAttack: (weapon: CharacterEquipmentItem) => WeaponAttackSummary;
		resolveShieldBlock: (shield: CharacterEquipmentItem) => ShieldBlockSummary;
		shieldBlocksThisTurn: number;
		onToggleDualWield: () => void;
		onSelectWeaponSkill: (wpnKey: string, skillName: string) => void;
		onSelectShieldSkill: (shdKey: string, skillName: string) => void;
		onUseShieldBlock: () => void;
		onResetShieldBlocks: () => void;
		onToggleSituationalEffect: (effectId: string) => void;
		onSetFeatureUse?: (featureId: string, next: CharacterFeatureUseState | null) => void;
		onTogglePinFeature?: (featureId: string) => void;
		onSpendFeatureMp?: (label: string, mpCost: number) => void;
		onToggleSkillsFilter: (pressed: boolean) => void;
		onTriggerSecondWind: () => void;
		onCycleHeroPoints: () => void;
		onTriggerFullRest: () => void;
		onOpenBreakSheet: () => void;
		onOpenEquipageTab: (filter?: EquipageTabFilter) => void;
		onOpenSkillsTab: () => void;
		onOpenExtraActions: (attribute?: ExtraActionsAttributeFilter) => void;
		onInspectEquipage: (item: CharacterEquipmentItem) => void;
		onInspectSkill: (skill: ComputedSkillEntry) => void;
		onUnequipItem: (item: CharacterEquipmentItem) => void;
		onDeductItem: (item: CharacterEquipmentItem) => void;
	}

	let {
		sheet,
		canEdit,
		saving,
		mobileTab,
		maxAttributeScore,
		breakPenalties,
		dualWieldSummary,
		canDualWield,
		dualWieldActive,
		effectsBySource,
		toggleableEffects,
		pinnedFeatures = [],
		visibleSkills,
		skillsTrainedOnlyFilter,
		resolveWeaponAttack,
		resolveShieldBlock,
		shieldBlocksThisTurn,
		onToggleDualWield,
		onSelectWeaponSkill,
		onSelectShieldSkill,
		onUseShieldBlock,
		onResetShieldBlocks,
		onToggleSituationalEffect,
		onSetFeatureUse,
		onTogglePinFeature,
		onSpendFeatureMp,
		onToggleSkillsFilter,
		onTriggerSecondWind,
		onCycleHeroPoints,
		onTriggerFullRest,
		onOpenBreakSheet,
		onOpenEquipageTab,
		onOpenSkillsTab,
		onOpenExtraActions,
		onInspectEquipage,
		onInspectSkill,
		onUnequipItem,
		onDeductItem
	}: Props = $props();

	let secondWindRemaining = $derived(
		Math.max(0, sheet.stats.second_wind_uses - sheet.play_state.second_wind_used)
	);

	let unarmedSkillEntry = $derived(
		sheet.skills.list.find((sk) => sk.name.toLowerCase() === 'unarmed') ?? null
	);

	let rangedSkillMod = $derived(
		sheet.skills.list.find((sk) => sk.name.toLowerCase() === 'ranged')?.modifier ?? null
	);

	let shieldHandLabel = $derived(
		sheet.equipment.equipped_weapons.length === 0 ? 'Primary Hand' : 'Off-Hand'
	);

	let emptyHandSlots = $derived.by(() => {
		const free = Math.max(0, Math.min(2, sheet.equipment.free_hands));
		if (free === 0) return [] as { id: string; label: string }[];
		if (free === 1) return [{ id: 'off-hand', label: 'Off-Hand · Empty' }];
		return [
			{ id: 'primary-hand', label: 'Primary Hand · Empty' },
			{ id: 'off-hand', label: 'Off-Hand · Empty' }
		];
	});

	let accessorySlots = $derived.by(() => {
		const equipped = sheet.equipment.equipped_accessories;
		const total = Math.max(ACCESSORY_SLOT_COUNT, equipped.length);
		return Array.from({ length: total }, (_, idx) => ({
			index: idx,
			label: idx < ACCESSORY_SLOT_COUNT ? `Accessory ${idx + 1}` : `Accessory ${idx + 1} (Extra)`,
			item: equipped[idx] ?? null
		}));
	});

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

	let dualWieldTooltip = $derived.by(() => {
		const penaltyDesc =
			dualWieldSummary.penalty < 0
				? `${dualWieldSummary.penalty} Atk penalty${dualWieldSummary.technick_label ? ` (${dualWieldSummary.technick_label})` : ' (base)'}`
				: `No Atk penalty (${dualWieldSummary.technick_label ?? 'Dual Wield III'})`;
		if (!canDualWield) {
			return `Equip 1-handed melee weapons in both hands to dual wield · Current: ${penaltyDesc}`;
		}
		return dualWieldActive
			? `Dual Wielding active on both melee hands: ${penaltyDesc}. Click to disable.`
			: `Enable Dual Wielding on both melee hands: ${penaltyDesc}.`;
	});

	function getWeaponHandLabel(index: number, hands: 1 | 2, weapon: CharacterEquipmentItem): string {
		if (hands === 2) return 'Two-Handed';
		if (
			dualWieldActive &&
			sheet.equipment.equipped_weapons.length === 1 &&
			!sheet.equipment.equipped_shield &&
			(weapon.quantity ?? 1) >= 2
		) {
			return 'Both Hands (Dual)';
		}
		return index === 0 ? 'Primary Hand' : 'Off-Hand';
	}

	function formatWeaponAtkTooltip(atk: WeaponAttackSummary): string {
		const dwPenalty = atk.dual_wield_penalty ?? 0;
		const baseWithoutDw = atk.attack_mod - dwPenalty;
		const modifiers: string[] = [];
		if (atk.dual_wield_applied) {
			if (dwPenalty < 0) {
				modifiers.push(`${dwPenalty} ${atk.dual_wield_technick ?? 'Dual Wield'}`);
			} else {
				modifiers.push(`${atk.dual_wield_technick ?? 'Dual Wield III'}: no penalty`);
			}
		}
		if (breakPenalties.roll_penalty < 0) {
			modifiers.push(`${breakPenalties.roll_penalty} Break Gauge`);
		}
		if (modifiers.length === 0) {
			return `${atk.skill_name} attack modifier`;
		}
		return `Base ${formatSignedModifier(baseWithoutDw)} (${modifiers.join(', ')}) via ${atk.skill_name}`;
	}

	function getItemEffects(item: CharacterEquipmentItem): CharacterEffect[] {
		return effectsBySource[`equipage:${item.name.toLowerCase()}`] ?? [];
	}

	function formatBrawlerLabel(tier: number): string | null {
		if (tier === 1) return 'Brawler I';
		if (tier === 2) return 'Brawler II';
		if (tier >= 3) return 'Brawler III';
		return null;
	}
</script>

{#snippet itemEffectPills(item: CharacterEquipmentItem)}
	{@const itemEffects = getItemEffects(item)}
	{#if itemEffects.length > 0}
		<div class="flex flex-wrap items-center gap-1 pt-0.5">
			{#each itemEffects as eff (eff.id)}
				{#if eff.toggleable && canEdit}
					<button
						type="button"
						onclick={() => onToggleSituationalEffect(eff.id)}
						title={`Click to ${eff.active ? 'deactivate' : 'activate'} situational effect`}
						class={cn(
							'inline-flex h-5 max-w-full items-center rounded-full border px-2 font-mono text-[10px] font-semibold transition-colors',
							eff.active
								? 'border-primary bg-primary text-primary-foreground'
								: 'border-border bg-background text-muted-foreground hover:border-primary/60 hover:text-foreground'
						)}
					>
						<span class="truncate">{eff.active ? eff.label : `Toggle: ${eff.label}`}</span>
					</button>
				{:else}
					<Badge
						variant={eff.active ? 'secondary' : 'outline'}
						class="h-5 max-w-full rounded-full px-2 font-mono text-[10px]"
						title={eff.condition ?? 'Applied while equipped'}
					>
						<span class="truncate">{eff.label}</span>
					</Badge>
				{/if}
			{/each}
		</div>
	{/if}
{/snippet}

{#snippet equippedItemControls(item: CharacterEquipmentItem, isOtherEquipped = false)}
	{#if canEdit}
		<div class="flex shrink-0 items-center gap-1.5">
			{#if isOtherEquipped}
				<Button
					type="button"
					variant="outline"
					size="xs"
					disabled={saving}
					onclick={() => onDeductItem(item)}
					title={item.quantity > 1
						? `Use 1 × ${item.name} (${item.quantity - 1} left)`
						: `Use last ${item.name} (removes from Equipage)`}
					aria-label={`Use ${item.name}`}
					class="h-6 px-2 text-[11px] font-semibold"
				>
					Use
				</Button>
			{:else if item.quantity > 1}
				<Button
					type="button"
					variant="outline"
					size="xs"
					disabled={saving}
					onclick={() => onDeductItem(item)}
					title={`Deduct 1 × ${item.name} (${item.quantity - 1} left)`}
					aria-label={`Deduct 1 ${item.name}`}
					class="h-6 px-1.5 font-mono text-[10px]"
				>
					<HugeiconsIcon icon={MinusSignIcon} strokeWidth={2.2} data-icon="inline-start" />
					<span>1</span>
				</Button>
			{/if}
			<Button
				type="button"
				variant="secondary"
				size="xs"
				disabled={saving}
				onclick={() => onUnequipItem(item)}
				title={`Unequip ${item.name}`}
				aria-label={`Unequip ${item.name}`}
				class="h-6 px-2 text-[11px] font-semibold"
			>
				Unequip
			</Button>
		</div>
	{/if}
{/snippet}

<!-- MOBILE QUICK ACTION BAR (Combat tab only, < lg) -->
{#if mobileTab === 'combat'}
	<section aria-label="Quick live-play actions" class="grid grid-cols-3 gap-2 lg:hidden">
		<button
			type="button"
			disabled={!canEdit || saving || secondWindRemaining <= 0}
			onclick={onTriggerSecondWind}
			class={cn(
				'flex min-h-12 min-w-0 flex-col items-center justify-center rounded-xl border px-2 py-1.5 text-center transition-all duration-150',
				canEdit && secondWindRemaining > 0
					? 'border-secondary/60 bg-secondary text-secondary-foreground hover:opacity-90 hover:shadow-xs'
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
				'flex min-h-12 min-w-0 flex-col items-center justify-center rounded-xl border border-border bg-card px-2 py-1.5 text-center transition-all duration-150',
				canEdit
					? 'hover:border-primary/60 hover:bg-muted/35 hover:shadow-xs'
					: 'cursor-default opacity-80'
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
				'flex min-h-12 min-w-0 flex-col items-center justify-center rounded-xl border border-border bg-card px-2 py-1.5 text-center transition-all duration-150',
				canEdit
					? 'hover:border-primary/60 hover:bg-muted/35 hover:shadow-xs'
					: 'cursor-not-allowed opacity-60'
			)}
		>
			<span class="max-w-full truncate text-xs font-semibold text-foreground">Full Rest</span>
			<span class="font-mono text-[11px] text-muted-foreground">Reset</span>
		</button>
	</section>
{/if}

<!-- SECTION 1: EQUIPPED WEAPONS, HAND SLOTS, GEAR SLOTS & OTHER EQUIPMENT LIST -->
<section
	aria-label="Equipped Weapons and Actions"
	class={cn(
		'flex min-h-0 min-w-0 flex-col overflow-hidden rounded-xl border border-border/80 bg-card/40 lg:flex-[1_1_46%]',
		mobileTab === 'skills' && 'hidden lg:flex'
	)}
>
	<div
		class="flex shrink-0 flex-wrap items-center justify-between gap-2 border-b border-border/70 bg-card/90 px-3.5 py-2"
	>
		<div class="flex flex-wrap items-center gap-2">
			<h2 class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
				Equipped Weapons &amp; Actions
			</h2>
			<Button
				type="button"
				variant="ghost"
				size="xs"
				onclick={() => onOpenEquipageTab('all')}
				class="h-6 px-2 text-[11px] text-muted-foreground hover:text-foreground"
			>
				<HugeiconsIcon icon={ShoppingBag01Icon} strokeWidth={2} data-icon="inline-start" />
				<span>Equipage ({sheet.equipment.items.length})</span>
			</Button>
		</div>

		<div class="flex flex-wrap items-center gap-2">
			<button
				type="button"
				role="switch"
				aria-checked={dualWieldActive}
				disabled={!canDualWield}
				onclick={onToggleDualWield}
				title={dualWieldTooltip}
				class={cn(
					'inline-flex h-6 items-center gap-1.5 rounded-full border px-2.5 font-mono text-[11px] font-semibold tabular-nums transition-colors',
					!canDualWield
						? 'cursor-not-allowed border-border/70 bg-muted/40 text-muted-foreground opacity-60'
						: dualWieldActive
							? dualWieldSummary.penalty < 0
								? 'border-destructive bg-destructive/15 text-destructive hover:bg-destructive/20'
								: 'border-primary bg-primary text-primary-foreground hover:opacity-90'
							: 'border-border bg-background text-muted-foreground hover:border-primary/60 hover:text-foreground'
				)}
			>
				<HugeiconsIcon icon={Sword01Icon} strokeWidth={2} class="size-3.5 shrink-0" />
				<span>
					Dual Wield
					{#if canDualWield}
						({dualWieldSummary.penalty})
					{/if}
				</span>
			</button>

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
	</div>

	<ScrollArea.Root orientation="vertical" class="min-h-0 flex-1 overflow-hidden">
		<div class="flex min-w-0 flex-col gap-2.5 p-3">
			<!-- Hand Slots: Weapons, Shield (in Primary or Off-Hand), and Default Unarmed Strike -->
			<div class="grid grid-cols-1 gap-2.5 md:grid-cols-2">
				{#each sheet.equipment.equipped_weapons as wpn, idx (`wpn-${wpn.category}-${wpn.name}`)}
					{@const wpnKey = `${wpn.category}:${wpn.name}`}
					{@const atk = resolveWeaponAttack(wpn)}
					{@const hands = getWeaponHandsRequired(wpn, sheet.stats.size, sheet.attributes.str)}
					{@const handLabel = getWeaponHandLabel(idx, hands, wpn)}
					{@const effectiveAtkMod = atk.attack_mod + breakPenalties.roll_penalty}
					{@const hasAtkPenalty =
						breakPenalties.roll_penalty < 0 || (atk.dual_wield_penalty ?? 0) < 0}
					{@const weaponRange = resolveEquipageWeaponRange(
						{
							name: wpn.name,
							category: wpn.category,
							size: wpn.size,
							description: wpn.description,
							can_be_thrown: atk.can_be_thrown
						},
						{ wielderSize: sheet.stats.size }
					)}
					{@const rangeBaseAtk =
						weaponRange?.isThrown && rangedSkillMod != null
							? rangedSkillMod + breakPenalties.roll_penalty
							: effectiveAtkMod}
					<div
						class="flex min-w-0 flex-col gap-2 rounded-xl border border-border/80 bg-card p-3 transition-colors hover:border-primary/50"
					>
						<div class="flex items-start justify-between gap-2">
							<div class="flex min-w-0 flex-1 flex-wrap items-center gap-1.5">
								<button
									type="button"
									onclick={() => onInspectEquipage(wpn)}
									class="min-w-0 text-left font-serif text-base leading-snug font-bold break-words text-foreground underline decoration-primary/35 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
								>
									{wpn.name}{wpn.quantity > 1 ? ` ×${wpn.quantity}` : ''}
								</button>
								<Badge variant="outline" class="shrink-0 rounded-full text-[10px]">
									{handLabel}
								</Badge>
							</div>
							<span
								class={cn(
									'shrink-0 rounded-md px-2.5 py-0.5 font-mono text-sm font-bold whitespace-nowrap tabular-nums',
									hasAtkPenalty
										? 'bg-destructive text-destructive-foreground'
										: 'bg-primary text-primary-foreground'
								)}
								title={formatWeaponAtkTooltip(atk)}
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
							<span class="min-w-0 break-words text-muted-foreground">
								{[
									atk.skill_name,
									hands === 2 ? '2H' : '1H',
									atk.can_use_one_handed_with_str ? 'STR 15+' : null,
									atk.finesse_applied ? 'Finesse' : null,
									atk.is_light ? 'Light' : null,
									atk.can_be_thrown ? 'Thrown' : null,
									atk.dual_wield_applied
										? atk.dual_wield_technick
											? `${atk.dual_wield_technick} (${atk.dual_wield_penalty ?? 0})`
											: `Dual Wield (${atk.dual_wield_penalty ?? 0})`
										: null
								]
									.filter(Boolean)
									.join(' · ')}
							</span>
						</div>

						{#if weaponRange}
							<WeaponRangeDisplay
								profile={weaponRange}
								variant="compact"
								baseAttackMod={rangeBaseAtk}
							/>
						{/if}

						{#if (atk.applied_weapon_effects?.length ?? 0) > 0 || atk.skill_options.length > 1 || canEdit}
							<div
								class="flex flex-wrap items-center justify-between gap-2 border-t border-border/60 pt-2"
							>
								<div class="flex flex-wrap items-center gap-1">
									{#each atk.applied_weapon_effects ?? [] as effLabel (effLabel)}
										<Badge variant="secondary" class="rounded-full px-2 py-0 font-mono text-[10px]">
											{effLabel}
										</Badge>
									{/each}

									{#if atk.skill_options.length > 1}
										{#each atk.skill_options as opt (opt.skill_name)}
											{@const effectiveOptMod = opt.attack_mod + breakPenalties.roll_penalty}
											<button
												type="button"
												onclick={() => onSelectWeaponSkill(wpnKey, opt.skill_name)}
												class={cn(
													'rounded-full border px-2 py-0.5 font-mono text-[10px] font-semibold tabular-nums transition-colors',
													atk.skill_name === opt.skill_name
														? hasAtkPenalty
															? 'border-destructive bg-destructive text-destructive-foreground'
															: 'border-primary bg-primary text-primary-foreground'
														: 'border-border bg-background text-muted-foreground hover:text-foreground'
												)}
											>
												{opt.skill_name}
												{formatSignedModifier(effectiveOptMod)}
											</button>
										{/each}
									{/if}
								</div>

								{@render equippedItemControls(wpn)}
							</div>
						{/if}
					</div>
				{/each}

				{#if sheet.equipment.equipped_shield}
					{@const shd = sheet.equipment.equipped_shield}
					{@const shdKey = `${shd.category}:${shd.name}`}
					{@const shdBlock = resolveShieldBlock(shd)}
					{@const effectiveShdHandLabel =
						shdBlock.hands_required === 2 ? 'Two-Handed' : shieldHandLabel}
					{@const priorBlockPenalty = shieldBlocksThisTurn * shdBlock.cumulative_block_penalty}
					{@const nextBlockMod =
						shdBlock.block_mod + breakPenalties.roll_penalty + priorBlockPenalty}
					{@const hasBlockPenalty =
						breakPenalties.roll_penalty < 0 || !shdBlock.proficient || shieldBlocksThisTurn > 0}
					<div
						class="flex min-w-0 flex-col gap-2 rounded-xl border border-border/80 bg-card p-3 transition-colors hover:border-primary/50"
					>
						<div class="flex items-start justify-between gap-2">
							<div class="flex min-w-0 flex-1 flex-wrap items-center gap-1.5">
								<button
									type="button"
									onclick={() => onInspectEquipage(shd)}
									class="inline-flex min-w-0 items-center gap-1.5 text-left font-serif text-base leading-snug font-bold break-words text-foreground underline decoration-primary/35 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
								>
									<HugeiconsIcon
										icon={Shield01Icon}
										strokeWidth={2}
										class="size-4 shrink-0 text-secondary dark:text-accent"
									/>
									<span class="min-w-0 break-words">{shd.name}</span>
								</button>
								<Badge variant="outline" class="shrink-0 rounded-full text-[10px]">
									{effectiveShdHandLabel}
								</Badge>
							</div>
							<span
								class={cn(
									'shrink-0 rounded-md px-2.5 py-0.5 font-mono text-sm font-bold whitespace-nowrap tabular-nums',
									hasBlockPenalty
										? 'bg-destructive text-destructive-foreground'
										: 'bg-secondary text-secondary-foreground'
								)}
								title={`Reaction Block via ${shdBlock.skill_name} (Base ${formatSignedModifier(shdBlock.block_mod)}${shdBlock.shield_attack_bonus ? `, includes ${formatSignedModifier(shdBlock.shield_attack_bonus)} shield` : ''}${!shdBlock.proficient ? ', includes -5 non-proficient' : ''}${breakPenalties.roll_penalty < 0 ? `, ${breakPenalties.roll_penalty} Break Gauge` : ''}${priorBlockPenalty < 0 ? `, ${priorBlockPenalty} from ${shieldBlocksThisTurn} prior block${shieldBlocksThisTurn === 1 ? '' : 's'}` : ''})`}
							>
								{formatSignedModifier(nextBlockMod)} Block
							</span>
						</div>

						<div
							class="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 font-mono text-xs tabular-nums"
						>
							<span class="min-w-0 font-semibold text-secondary dark:text-accent">
								{[
									shdBlock.size_label,
									shdBlock.bulk_label,
									shdBlock.shield_attack_bonus !== 0
										? `${formatSignedModifier(shdBlock.shield_attack_bonus)} Shield`
										: null
								]
									.filter(Boolean)
									.join(' · ')}
							</span>
							<span class="min-w-0 break-words text-muted-foreground">
								{[
									shdBlock.skill_name,
									shdBlock.hands_required === 2 ? '2H' : '1H',
									shdBlock.can_use_one_handed_with_str ? 'STR 15+' : null
								]
									.filter(Boolean)
									.join(' · ')}
							</span>
						</div>

						<!-- Active Block Reaction Tracker (vs Ref Defence) -->
						<div
							class="flex flex-wrap items-center justify-between gap-1.5 rounded-lg border border-border/70 bg-muted/30 px-2 py-1.5 text-[11px]"
						>
							<div class="flex flex-wrap items-center gap-1 font-mono text-[10px] tabular-nums">
								<span
									class="font-sans text-[11px] font-semibold text-muted-foreground"
									title="Reaction: Opposed roll vs attacks, abilities, spells, or area effects targeting Ref Defence"
								>
									Reaction vs Ref:
								</span>
								{#each shdBlock.consecutive_block_mods as stepMod, stepIdx (stepIdx)}
									{@const adjustedStep = stepMod + breakPenalties.roll_penalty}
									{@const isNextStep = shieldBlocksThisTurn === stepIdx}
									<span
										class={cn(
											'inline-flex items-center gap-0.5 rounded border px-1.5 py-0.5 leading-none',
											isNextStep
												? 'border-primary/60 bg-primary/15 font-bold text-foreground'
												: 'border-border/70 bg-background/70 text-muted-foreground'
										)}
									>
										<span>{stepIdx === 0 ? '1st' : stepIdx === 1 ? '2nd' : '3rd'}</span>
										<strong>{formatSignedModifier(adjustedStep)}</strong>
									</span>
								{/each}
								{#if !shdBlock.proficient}
									<Badge
										variant="outline"
										title="Not proficient with shields: -5 to shield skill checks and -10 cumulative penalty per prior block"
										class="h-4 border-amber-500/50 bg-amber-500/10 px-1.5 text-[10px] text-amber-800 dark:text-amber-300"
									>
										Not Proficient (-5 · -10/blk)
									</Badge>
								{/if}
							</div>

							<div class="flex shrink-0 items-center gap-1">
								<Button
									type="button"
									variant="outline"
									size="xs"
									onclick={onUseShieldBlock}
									title={`Record a Block reaction (${shdBlock.cumulative_block_penalty} cumulative penalty to subsequent blocks until your next turn)`}
									class="h-5 px-1.5 font-mono text-[10px]"
								>
									+ Block{shieldBlocksThisTurn > 0 ? ` (${shieldBlocksThisTurn})` : ''}
								</Button>
								{#if shieldBlocksThisTurn > 0}
									<Button
										type="button"
										variant="ghost"
										size="xs"
										onclick={onResetShieldBlocks}
										title="Reset block count at the start of your next turn"
										class="h-5 px-1.5 text-[10px] text-muted-foreground hover:text-foreground"
									>
										Reset
									</Button>
								{/if}
							</div>
						</div>

						{@render itemEffectPills(shd)}

						{#if (shdBlock.applied_shield_effects?.length ?? 0) > 0 || shdBlock.skill_options.length > 1 || canEdit}
							<div
								class="flex flex-wrap items-center justify-between gap-2 border-t border-border/60 pt-2"
							>
								<div class="flex flex-wrap items-center gap-1">
									{#each shdBlock.applied_shield_effects ?? [] as effLabel (effLabel)}
										<Badge variant="secondary" class="rounded-full px-2 py-0 font-mono text-[10px]">
											{effLabel}
										</Badge>
									{/each}

									{#if shdBlock.skill_options.length > 1}
										{#each shdBlock.skill_options as opt (opt.skill_name)}
											{@const effectiveOptMod =
												opt.block_mod + breakPenalties.roll_penalty + priorBlockPenalty}
											<button
												type="button"
												onclick={() => onSelectShieldSkill(shdKey, opt.skill_name)}
												class={cn(
													'rounded-full border px-2 py-0.5 font-mono text-[10px] font-semibold tabular-nums transition-colors',
													shdBlock.skill_name === opt.skill_name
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
									{/if}
								</div>

								{@render equippedItemControls(shd)}
							</div>
						{/if}
					</div>
				{/if}

				{#each emptyHandSlots as emptyHand (emptyHand.id)}
					{@const unarmed = sheet.equipment.unarmed_strike}
					{@const effectiveUnarmedAtk = unarmed.attack_mod + breakPenalties.roll_penalty}
					{@const brawlerLabel = formatBrawlerLabel(unarmed.brawler_tier)}
					<div
						class="flex min-w-0 flex-col gap-2 rounded-xl border border-dashed border-border bg-card/85 p-3 transition-colors hover:border-primary/50"
					>
						<div class="flex items-start justify-between gap-2">
							<div class="flex min-w-0 flex-1 flex-wrap items-center gap-1.5">
								{#if unarmedSkillEntry}
									<button
										type="button"
										onclick={() => onInspectSkill(unarmedSkillEntry)}
										class="inline-flex min-w-0 items-center gap-1.5 text-left font-serif text-base leading-snug font-bold break-words text-foreground underline decoration-primary/35 underline-offset-4 transition-colors hover:text-primary hover:decoration-primary"
									>
										<HugeiconsIcon
											icon={HandFistIcon}
											strokeWidth={2}
											class="size-4 shrink-0 text-secondary dark:text-accent"
										/>
										<span>Unarmed Strike</span>
									</button>
								{:else}
									<span
										class="inline-flex min-w-0 items-center gap-1.5 font-serif text-base leading-snug font-bold text-foreground"
									>
										<HugeiconsIcon
											icon={HandFistIcon}
											strokeWidth={2}
											class="size-4 shrink-0 text-secondary dark:text-accent"
										/>
										<span>Unarmed Strike</span>
									</span>
								{/if}
								<Badge variant="outline" class="shrink-0 rounded-full text-[10px]">
									{emptyHand.label}
								</Badge>
							</div>

							<span
								class={cn(
									'shrink-0 rounded-md px-2.5 py-0.5 font-mono text-sm font-bold whitespace-nowrap tabular-nums',
									breakPenalties.roll_penalty < 0
										? 'bg-destructive text-destructive-foreground'
										: 'bg-primary text-primary-foreground'
								)}
								title={breakPenalties.roll_penalty < 0
									? `Base ${formatSignedModifier(unarmed.attack_mod)} (${breakPenalties.roll_penalty} Break Gauge) via Unarmed`
									: 'Unarmed attack modifier'}
							>
								{formatSignedModifier(effectiveUnarmedAtk)} Atk
							</span>
						</div>

						<div
							class="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 font-mono text-xs tabular-nums"
						>
							<span class="min-w-0 font-semibold text-secondary dark:text-accent">
								{unarmed.damage_die}{unarmed.damage_mod !== 0
									? formatSignedModifier(unarmed.damage_mod)
									: ''}{unarmed.damage_type ? ` ${unarmed.damage_type}` : ''}
							</span>
							<span class="min-w-0 break-words text-muted-foreground">
								{[
									unarmed.skill_name,
									brawlerLabel,
									unarmed.uses_agi ? 'Agile' : null,
									unarmed.provokes_counterattack ? 'Provokes' : 'Counterattacks OK'
								]
									.filter(Boolean)
									.join(' · ')}
							</span>
						</div>

						{#if unarmed.applied_effects.length > 0}
							<div class="flex flex-wrap items-center gap-1 border-t border-border/60 pt-2">
								{#each unarmed.applied_effects as effLabel (effLabel)}
									<Badge variant="secondary" class="rounded-full px-2 py-0 font-mono text-[10px]">
										{effLabel}
									</Badge>
								{/each}
							</div>
						{/if}
					</div>
				{/each}
			</div>

			<!-- Equipment Slots: Armour & Tomes -->
			<div class="grid grid-cols-1 gap-2 sm:grid-cols-2">
				{#if sheet.equipment.equipped_armour}
					{@const arm = sheet.equipment.equipped_armour}
					<div
						class="flex min-w-0 flex-col gap-1.5 rounded-xl border border-border/80 bg-card/75 p-2.5"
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
							class="flex flex-wrap items-center justify-between gap-2 font-mono text-xs text-muted-foreground tabular-nums"
						>
							<div class="flex flex-wrap items-center gap-x-2 gap-y-0.5">
								<span class="font-semibold text-secondary dark:text-accent">
									DR {sheet.stats.damage_reduction}
								</span>
								{#if arm.reflex_bonus}
									<span>· +{arm.reflex_bonus} Ref</span>
								{/if}
								<span>· ACP -{sheet.equipment.effective_acp}</span>
							</div>
							{@render equippedItemControls(arm)}
						</div>
						{@render itemEffectPills(arm)}
					</div>
				{:else}
					<button
						type="button"
						onclick={() => onOpenEquipageTab('armour')}
						title="Browse armour in Equipage tab"
						class="flex min-w-0 items-center justify-between gap-2 rounded-xl border border-dashed border-border/70 bg-muted/20 px-3 py-2 text-left transition-colors hover:border-primary/40 hover:bg-muted/35"
					>
						<span
							class="inline-flex min-w-0 items-center gap-1.5 text-xs font-semibold text-muted-foreground"
						>
							<HugeiconsIcon
								icon={Shield01Icon}
								strokeWidth={2}
								class="size-3.5 shrink-0 opacity-70"
							/>
							<span class="truncate">Armour</span>
						</span>
						<span class="shrink-0 font-mono text-[11px] text-muted-foreground/80">Unarmoured</span>
					</button>
				{/if}

				{#if sheet.equipment.equipped_tomes.length > 0}
					{#each sheet.equipment.equipped_tomes as tome (`tome-${tome.category}-${tome.name}`)}
						<div
							class="flex min-w-0 flex-col gap-1.5 rounded-xl border border-border/80 bg-card/75 p-2.5"
						>
							<div class="flex items-start justify-between gap-2">
								<button
									type="button"
									onclick={() => onInspectEquipage(tome)}
									class="inline-flex min-w-0 flex-1 items-center gap-1.5 text-left font-serif text-sm font-bold break-words text-foreground underline decoration-primary/35 underline-offset-4 hover:text-primary"
								>
									<HugeiconsIcon
										icon={BookOpen01Icon}
										strokeWidth={2}
										class="size-4 shrink-0 text-secondary dark:text-accent"
									/>
									<span class="min-w-0 break-words">
										{tome.name}{tome.quantity > 1 ? ` ×${tome.quantity}` : ''}
									</span>
								</button>
								<div class="flex shrink-0 flex-wrap items-center justify-end gap-1">
									{#if tome.fields_of_study}
										<Badge variant="secondary" class="rounded-full text-[10px]">
											{tome.fields_of_study}
										</Badge>
									{/if}
									<Badge variant="outline" class="rounded-full text-[10px]">Tome</Badge>
								</div>
							</div>
							{@render itemEffectPills(tome)}
							{#if tome.effect || tome.description}
								<p class="line-clamp-2 text-xs leading-snug break-words text-muted-foreground">
									{tome.effect || tome.description}
								</p>
							{/if}
							{#if canEdit}
								<div class="flex justify-end pt-0.5">
									{@render equippedItemControls(tome)}
								</div>
							{/if}
						</div>
					{/each}
				{:else}
					<button
						type="button"
						onclick={() => onOpenEquipageTab('tome')}
						title="Browse tomes in Equipage tab"
						class="flex min-w-0 items-center justify-between gap-2 rounded-xl border border-dashed border-border/70 bg-muted/20 px-3 py-2 text-left transition-colors hover:border-primary/40 hover:bg-muted/35"
					>
						<span
							class="inline-flex min-w-0 items-center gap-1.5 text-xs font-semibold text-muted-foreground"
						>
							<HugeiconsIcon
								icon={BookOpen01Icon}
								strokeWidth={2}
								class="size-3.5 shrink-0 opacity-70"
							/>
							<span class="truncate">Tome</span>
						</span>
						<span class="shrink-0 font-mono text-[11px] text-muted-foreground/80">Empty</span>
					</button>
				{/if}
			</div>

			<!-- Equipment Slots: 2 Accessories -->
			<div class="grid grid-cols-1 gap-2 sm:grid-cols-2">
				{#each accessorySlots as slotEntry (slotEntry.index)}
					{#if slotEntry.item}
						{@const acc = slotEntry.item}
						<div
							class="flex min-w-0 flex-col gap-1.5 rounded-xl border border-border/80 bg-card/75 p-2.5"
						>
							<div class="flex items-start justify-between gap-2">
								<button
									type="button"
									onclick={() => onInspectEquipage(acc)}
									class="inline-flex min-w-0 flex-1 items-center gap-1.5 text-left font-serif text-sm font-bold break-words text-foreground underline decoration-primary/35 underline-offset-4 hover:text-primary"
								>
									<HugeiconsIcon
										icon={Diamond01Icon}
										strokeWidth={2}
										class="size-4 shrink-0 text-secondary dark:text-accent"
									/>
									<span class="min-w-0 break-words">
										{acc.name}{acc.quantity > 1 ? ` ×${acc.quantity}` : ''}
									</span>
								</button>
								<Badge variant="outline" class="shrink-0 rounded-full text-[10px]">
									{acc.slot ? acc.slot : slotEntry.label}
								</Badge>
							</div>
							{@render itemEffectPills(acc)}
							{#if acc.effect || acc.description}
								<p class="line-clamp-2 text-xs leading-snug break-words text-muted-foreground">
									{acc.effect || acc.description}
								</p>
							{/if}
							{#if canEdit}
								<div class="flex justify-end pt-0.5">
									{@render equippedItemControls(acc)}
								</div>
							{/if}
						</div>
					{:else}
						<button
							type="button"
							onclick={() => onOpenEquipageTab('accessory')}
							title="Browse accessories in Equipage tab"
							class="flex min-w-0 items-center justify-between gap-2 rounded-xl border border-dashed border-border/70 bg-muted/20 px-3 py-2 text-left transition-colors hover:border-primary/40 hover:bg-muted/35"
						>
							<span
								class="inline-flex min-w-0 items-center gap-1.5 text-xs font-semibold text-muted-foreground"
							>
								<HugeiconsIcon
									icon={Diamond01Icon}
									strokeWidth={2}
									class="size-3.5 shrink-0 opacity-70"
								/>
								<span class="truncate">{slotEntry.label}</span>
							</span>
							<span class="shrink-0 font-mono text-[11px] text-muted-foreground/80">Empty</span>
						</button>
					{/if}
				{/each}
			</div>

			<!-- Other Equipped Equipment: Dedicated Vertical List Below Equipped Weapons & Actions -->
			<div class="flex min-w-0 flex-col gap-1.5 border-t border-border/70 pt-2.5">
				<div class="flex items-center justify-between gap-2">
					<span
						class="inline-flex items-center gap-1.5 text-[11px] font-bold tracking-wider text-muted-foreground uppercase"
					>
						<HugeiconsIcon icon={Backpack01Icon} strokeWidth={2} class="size-3.5 shrink-0" />
						<span>Other Equipped ({sheet.equipment.equipped_other.length})</span>
					</span>
				</div>

				{#if sheet.equipment.equipped_other.length === 0}
					<p class="text-xs text-muted-foreground">
						No other items equipped (masks, instruments, prosthetics, or gear).
					</p>
				{:else}
					<ul class="divide-y divide-border/60 rounded-lg border border-border/70 bg-card/70">
						{#each sheet.equipment.equipped_other as item, idx (`other-${item.category}-${item.name}-${idx}`)}
							<li class="flex flex-col gap-1 px-3 py-2">
								<div class="flex flex-wrap items-center justify-between gap-2">
									<div class="flex min-w-0 flex-1 flex-wrap items-center gap-1.5">
										<button
											type="button"
											onclick={() => onInspectEquipage(item)}
											class="min-w-0 text-left text-xs font-bold break-words text-foreground underline decoration-primary/35 underline-offset-4 hover:text-primary"
										>
											{item.name}{item.quantity > 1 ? ` ×${item.quantity}` : ''}
										</button>
										<Badge variant="outline" class="shrink-0 rounded-full text-[10px]">
											{item.slot ? item.slot : item.category}
										</Badge>
									</div>
									{@render equippedItemControls(item, true)}
								</div>
								{@render itemEffectPills(item)}
								{#if item.effect || item.description}
									<p
										class="line-clamp-1 text-[11px] leading-snug break-words text-muted-foreground"
									>
										{item.effect || item.description}
									</p>
								{/if}
							</li>
						{/each}
					</ul>
				{/if}
			</div>

			<!-- Pinned Combat Features (Class Features, Talents, Technicks) -->
			{#if pinnedFeatures.length > 0}
				<div class="flex flex-col gap-2 border-t border-border/70 pt-2.5">
					<span
						class="inline-flex items-center gap-1.5 text-[11px] font-bold tracking-wider text-muted-foreground uppercase"
					>
						<HugeiconsIcon icon={PinIcon} strokeWidth={2} class="size-3.5 shrink-0" />
						<span>Pinned Abilities ({pinnedFeatures.length})</span>
					</span>
					<div class="grid grid-cols-1 gap-2 sm:grid-cols-2">
						{#each pinnedFeatures as feat (feat.id)}
							{@const savedUse = sheet.play_state.feature_uses?.[feat.id]}
							{@const usage =
								savedUse ??
								(feat.detectedUses
									? { used: 0, max: feat.detectedUses.max, reset: feat.detectedUses.reset }
									: null)}
							<div
								class="flex min-w-0 flex-col justify-between gap-1.5 rounded-xl border border-border/80 bg-card/75 p-2.5"
							>
								<div class="flex flex-col gap-1">
									<div class="flex items-start justify-between gap-1.5">
										<div class="min-w-0 flex-1">
											<span class="text-xs font-bold break-words text-foreground">
												{feat.name}
											</span>
											<span class="ms-1 text-[10px] text-muted-foreground">
												· {feat.subtitle}
											</span>
										</div>
										{#if canEdit && onTogglePinFeature}
											<button
												type="button"
												onclick={() => onTogglePinFeature(feat.id)}
												class="shrink-0 text-[10px] text-muted-foreground hover:text-destructive"
												title="Unpin from Combat tab"
											>
												Unpin
											</button>
										{/if}
									</div>
									{#if feat.description}
										<p class="line-clamp-2 text-[11px] leading-snug text-muted-foreground">
											{feat.description}
										</p>
									{/if}
								</div>

								{#if usage || (feat.mpCost != null && canEdit && onSpendFeatureMp)}
									<div class="flex flex-wrap items-center justify-between gap-1.5 pt-0.5">
										{#if usage}
											<div class="inline-flex items-center gap-1">
												{#each Array.from({ length: usage.max }, (_, idx) => idx) as pipIdx (pipIdx)}
													{@const isSpent = pipIdx < usage.used}
													<button
														type="button"
														disabled={!canEdit || !onSetFeatureUse}
														onclick={() => {
															if (!onSetFeatureUse) return;
															const nextUsed = pipIdx < usage.used ? pipIdx : pipIdx + 1;
															onSetFeatureUse(feat.id, {
																...usage,
																used: Math.min(usage.max, Math.max(0, nextUsed))
															});
														}}
														aria-label={`${feat.name} use ${pipIdx + 1}`}
														class={cn(
															'size-3.5 rounded-full border transition-colors',
															isSpent
																? 'border-muted-foreground/40 bg-muted-foreground/25'
																: 'border-primary bg-primary'
														)}
													></button>
												{/each}
												<span class="ms-0.5 font-mono text-[10px] text-muted-foreground">
													{usage.max - usage.used}/{usage.max} ({usage.reset})
												</span>
											</div>
										{/if}
										{#if feat.mpCost != null && canEdit && onSpendFeatureMp}
											<Button
												type="button"
												variant="outline"
												size="xs"
												disabled={sheet.play_state.mp_current < feat.mpCost}
												onclick={() => onSpendFeatureMp(feat.name, feat.mpCost!)}
												class="h-5 px-1.5 font-mono text-[10px] text-teal-700 dark:text-teal-400"
											>
												<HugeiconsIcon icon={SparklesIcon} strokeWidth={2} class="size-2.5" />
												<span>-{feat.mpCost} MP</span>
											</Button>
										{/if}
									</div>
								{/if}
							</div>
						{/each}
					</div>
				</div>
			{/if}

			<!-- Toggleable Active Talent / Technick / Item Effects -->
			{#if toggleableEffects.length > 0}
				<div class="flex flex-wrap items-center gap-2 border-t border-border/70 pt-2.5">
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
								'inline-flex min-h-8 max-w-full items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold transition-colors',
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
		</div>
	</ScrollArea.Root>
</section>

<!-- MOBILE COMPACT KEY ATTRIBUTES & TRAINED SKILLS PREVIEW (Combat tab only, < lg) -->
{#if mobileTab === 'combat'}
	<section aria-label="Key Attributes and Trained Skills" class="flex flex-col gap-2.5 lg:hidden">
		<div class="flex flex-wrap items-center justify-between gap-2">
			<h2 class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
				Key Attributes &amp; Trained Skills
			</h2>
			<div class="flex shrink-0 items-center gap-2">
				<Button
					type="button"
					variant="outline"
					size="xs"
					onclick={() => onOpenExtraActions('all')}
					class="h-7 px-2.5 text-[11px] font-semibold"
				>
					<HugeiconsIcon icon={Compass01Icon} strokeWidth={2} data-icon="inline-start" />
					<span>Extra Actions</span>
				</Button>
				<button
					type="button"
					onclick={onOpenSkillsTab}
					class="group/allskills inline-flex shrink-0 items-center gap-1 rounded-md px-1.5 py-1 text-xs font-semibold text-secondary transition-all duration-150 hover:bg-muted/50 hover:underline dark:text-accent"
				>
					<span>All Skills</span>
					<HugeiconsIcon
						icon={ArrowRight01Icon}
						strokeWidth={2}
						class="size-3.5 transition-opacity duration-150"
					/>
				</button>
			</div>
		</div>

		<!-- Compact 6-Attribute Strip (click attribute to jump to Extra Actions filtered by attribute) -->
		<div class="grid grid-cols-3 gap-1.5 sm:grid-cols-6">
			{#each ATTRIBUTES as attrKey (attrKey)}
				{@const d = sheet.attributes_detail[attrKey]}
				{@const isPeak = d.final === maxAttributeScore && d.final > 10}
				<button
					type="button"
					onclick={() => onOpenExtraActions(attrKey)}
					title={`View ${ATTRIBUTE_NAMES[attrKey]} actions in Extra Actions`}
					class={cn(
						'flex min-w-0 flex-col items-center justify-center rounded-lg border bg-card px-2 py-1.5 text-center transition-all duration-150 hover:border-primary/60 hover:bg-muted/35 hover:shadow-xs',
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
							<button
								type="button"
								onclick={() => onOpenExtraActions(group.attrKey)}
								title={`View ${ATTRIBUTE_NAMES[group.attrKey]} actions in Extra Actions`}
								class={cn(
									'group/attr inline-flex min-w-0 items-center gap-1 text-left font-serif text-sm font-bold underline decoration-primary/30 underline-offset-4 transition-all duration-200 ease-[cubic-bezier(0.34,1.56,0.64,1)] hover:text-primary hover:decoration-primary motion-safe:hover:-translate-y-0.5',
									isPeak ? 'text-secondary dark:text-accent' : 'text-foreground'
								)}
							>
								<span>
									{ATTRIBUTE_ABBR[group.attrKey]}
									{attr.final}
								</span>
								<HugeiconsIcon
									icon={ArrowRight01Icon}
									strokeWidth={2}
									class="size-3.5 shrink-0 opacity-60 transition-opacity duration-150 group-hover/attr:opacity-100"
								/>
							</button>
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
							<div
								class="flex items-center justify-between gap-2 rounded-lg px-2 py-1 text-xs transition-colors duration-150 hover:bg-muted/50 active:bg-muted/70"
							>
								<button
									type="button"
									onclick={() => onInspectSkill(sk)}
									class="min-w-0 flex-1 truncate text-left font-medium text-foreground underline decoration-primary/30 underline-offset-4 transition-all duration-200 ease-[cubic-bezier(0.34,1.56,0.64,1)] hover:text-primary hover:decoration-primary motion-safe:hover:-translate-y-0.5"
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

<!-- SECTION 2: ATTRIBUTE-GROUPED SKILLS (Viewport-fitted scrollable panel, fits in view without scrolling page) -->
<section
	aria-label="Attributes and Skills"
	class={cn('sheet-combat-skills-panel', mobileTab === 'combat' && 'hidden lg:flex')}
>
	<div
		class="flex shrink-0 flex-wrap items-center justify-between gap-2 border-b border-border/70 bg-card/90 px-3.5 py-2"
	>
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

		<div class="flex flex-wrap items-center gap-2">
			<Button
				type="button"
				variant="outline"
				size="xs"
				onclick={() => onOpenExtraActions('all')}
				class="h-7 px-2.5 text-xs font-semibold"
			>
				<HugeiconsIcon icon={Compass01Icon} strokeWidth={2} data-icon="inline-start" />
				<span>Extra Actions</span>
			</Button>

			<label
				class="inline-flex min-h-8 cursor-pointer items-center gap-2 rounded-full border border-border bg-background/70 px-3 py-1 text-xs font-semibold text-foreground transition-colors hover:border-primary/50"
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
	</div>

	<ScrollArea.Root orientation="vertical" class="min-h-0 flex-1 overflow-hidden">
		<div class="grid grid-cols-1 gap-3 p-3 md:grid-cols-2">
			{#each ATTRIBUTES as attrKey (attrKey)}
				{@const d = sheet.attributes_detail[attrKey]}
				{@const isPeak = d.final === maxAttributeScore && d.final > 10}
				{@const attrSkills = skillsByAttribute[attrKey]}

				<div
					class={cn(
						'flex min-w-0 flex-col gap-2.5 rounded-xl border bg-card p-3',
						isPeak ? 'border-secondary/80 dark:border-accent/70' : 'border-border/80'
					)}
				>
					<!-- Attribute Header (click attribute name to open Extra Actions filtered to this attribute) -->
					<div class="flex items-baseline justify-between gap-2 border-b border-border/70 pb-1.5">
						<div class="flex min-w-0 flex-wrap items-baseline gap-x-1.5 gap-y-0.5">
							<button
								type="button"
								onclick={() => onOpenExtraActions(attrKey)}
								title={`Open ${ATTRIBUTE_NAMES[attrKey]} actions in Extra Actions`}
								class={cn(
									'group/attr inline-flex items-center gap-1 text-left font-serif text-base font-bold underline decoration-primary/30 underline-offset-4 transition-all duration-200 ease-[cubic-bezier(0.34,1.56,0.64,1)] hover:text-primary hover:decoration-primary motion-safe:hover:-translate-y-0.5',
									isPeak ? 'text-secondary dark:text-accent' : 'text-foreground'
								)}
							>
								<span>
									{ATTRIBUTE_ABBR[attrKey]}
									{d.final}
								</span>
								<HugeiconsIcon
									icon={ArrowRight01Icon}
									strokeWidth={2}
									class="size-3.5 shrink-0 opacity-60 transition-opacity duration-150 group-hover/attr:opacity-100"
								/>
							</button>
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
											class="min-w-0 text-left font-medium break-words text-foreground underline decoration-primary/30 underline-offset-4 transition-all duration-200 ease-[cubic-bezier(0.34,1.56,0.64,1)] hover:text-primary hover:decoration-primary motion-safe:hover:-translate-y-0.5"
										>
											{sk.name}
										</button>
										{#if sk.focused}
											<Badge
												variant="secondary"
												class="h-4 rounded px-1.5 text-[10px] font-semibold"
											>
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
	</ScrollArea.Root>
</section>
