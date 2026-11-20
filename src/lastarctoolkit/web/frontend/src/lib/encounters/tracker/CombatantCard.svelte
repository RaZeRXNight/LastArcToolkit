<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import * as Select from '#lib/components/ui/select/index.js';
	import { cn } from '#lib/utils.js';
	import { resolve } from '$app/paths';
	import {
		Cancel01Icon,
		Delete02Icon,
		EyeIcon,
		Shield01Icon,
		SkullIcon,
		UserIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { COMMON_CONDITIONS } from '#lib/constants.js';
	import { type BuilderMonsterEntry, type CombatantInstance } from '../types.js';

	interface Props {
		combatant: CombatantInstance;
		isCurrentTurn: boolean;
		refMonster?: BuilderMonsterEntry;
		onUpdateCombatant: (
			instanceId: string,
			updater: (c: CombatantInstance) => CombatantInstance
		) => void;
		onRemoveCombatant: (instanceId: string) => void;
		onSortByInitiative: () => void;
	}

	let {
		combatant,
		isCurrentTurn,
		refMonster,
		onUpdateCombatant,
		onRemoveCombatant,
		onSortByInitiative
	}: Props = $props();

	let monsterStatblockHref = $derived(
		refMonster
			? resolve(`/compendium?type=monsters&item=${encodeURIComponent(refMonster.name)}`)
			: combatant.type === 'monster'
				? resolve(
						`/compendium?type=monsters&item=${encodeURIComponent(combatant.name.replace(/\s+#\d+$/, ''))}`
					)
				: null
	);

	let customHpDelta = $state('');
	let customMpDelta = $state('');

	let hpPct = $derived(
		combatant.hp_max > 0
			? Math.max(0, Math.min(100, Math.round((combatant.hp_current / combatant.hp_max) * 100)))
			: 0
	);

	let mpPct = $derived(
		combatant.mp_max > 0
			? Math.max(0, Math.min(100, Math.round((combatant.mp_current / combatant.mp_max) * 100)))
			: 0
	);

	function applyCustomHp(sign: 1 | -1) {
		const val = Number.parseInt(customHpDelta, 10);
		if (!Number.isFinite(val) || val <= 0) return;
		onUpdateCombatant(combatant.instance_id, (c) => {
			const nextHp = Math.max(0, Math.min(c.hp_max, c.hp_current + sign * val));
			return {
				...c,
				hp_current: nextHp,
				is_defeated: nextHp <= 0
			};
		});
		customHpDelta = '';
	}

	function applyCustomMp(sign: 1 | -1) {
		const val = Number.parseInt(customMpDelta, 10);
		if (!Number.isFinite(val) || val <= 0) return;
		onUpdateCombatant(combatant.instance_id, (c) => ({
			...c,
			mp_current: Math.max(0, Math.min(c.mp_max, c.mp_current + sign * val))
		}));
		customMpDelta = '';
	}
</script>

<Card.Root
	class={cn(
		'py-3.5 transition-all',
		isCurrentTurn && 'ring-2 ring-primary',
		combatant.is_defeated && 'opacity-60'
	)}
>
	<Card.Content class="flex flex-col gap-3 px-4 py-0">
		<!-- Top Row: Initiative, Name, Badges, Defences, Actions -->
		<div class="flex flex-wrap items-center justify-between gap-3">
			<div class="flex flex-wrap items-center gap-2.5">
				<div class="flex items-center gap-1">
					<Input
						type="number"
						class="h-8 w-14 px-1.5 text-center font-mono text-sm font-bold"
						value={String(combatant.initiative)}
						aria-label={`${combatant.name} initiative`}
						onchange={(e) => {
							const v = Number.parseInt(e.currentTarget.value, 10);
							if (Number.isFinite(v)) {
								onUpdateCombatant(combatant.instance_id, (c) => ({
									...c,
									initiative: v
								}));
								onSortByInitiative();
							}
						}}
					/>
				</div>

				<div class="flex flex-col gap-0.5">
					<div class="flex flex-wrap items-center gap-1.5">
						{#if isCurrentTurn}
							<Badge variant="default" class="text-[10px] uppercase">Active Turn</Badge>
						{/if}
						<Badge
							variant={combatant.type === 'character' ? 'secondary' : 'outline'}
							class="gap-1 text-[10px] capitalize"
						>
							<HugeiconsIcon
								icon={combatant.type === 'character' ? UserIcon : SkullIcon}
								strokeWidth={2}
							/>
							<span>{combatant.type}</span>
						</Badge>
						<span
							class={cn(
								'text-base font-bold',
								combatant.is_defeated && 'text-muted-foreground line-through'
							)}
						>
							{combatant.name}
						</span>
						{#if combatant.init_die}
							<Badge variant="outline" class="font-mono text-[10px]">
								Init {combatant.init_die}
							</Badge>
						{/if}
						{#if combatant.cr}
							<Badge variant="outline" class="font-mono text-[10px]">
								CR {combatant.cr}
							</Badge>
						{/if}
						{#if combatant.level}
							<Badge variant="outline" class="font-mono text-[10px]">
								Lv {combatant.level}
							</Badge>
						{/if}
						{#if combatant.is_defeated}
							<Badge variant="destructive" class="text-[10px] uppercase">Defeated</Badge>
						{/if}
					</div>

					{#if combatant.defences}
						<div class="flex flex-wrap items-center gap-2 font-mono text-xs text-muted-foreground">
							<HugeiconsIcon icon={Shield01Icon} strokeWidth={2} class="size-3.5" />
							<span>Ref {combatant.defences.ref ?? '—'}</span>
							<span>•</span>
							<span>Fort {combatant.defences.fort ?? '—'}</span>
							<span>•</span>
							<span>Will {combatant.defences.will ?? '—'}</span>
							{#if combatant.defences.dr}
								<span>•</span>
								<span>DR {combatant.defences.dr}</span>
							{/if}
						</div>
					{/if}
				</div>
			</div>

			<div class="flex items-center gap-1.5">
				{#if monsterStatblockHref}
					<Button variant="outline" size="xs" href={monsterStatblockHref}>
						<HugeiconsIcon icon={EyeIcon} strokeWidth={2} data-icon="inline-start" />
						<span>Statblock</span>
					</Button>
				{/if}

				<Button
					variant={combatant.is_defeated ? 'secondary' : 'outline'}
					size="xs"
					onclick={() =>
						onUpdateCombatant(combatant.instance_id, (c) => ({
							...c,
							is_defeated: !c.is_defeated
						}))}
				>
					<span>{combatant.is_defeated ? 'Revive' : 'Defeat'}</span>
				</Button>

				<Button
					variant="ghost"
					size="icon-xs"
					onclick={() => onRemoveCombatant(combatant.instance_id)}
					aria-label={`Remove ${combatant.name}`}
				>
					<HugeiconsIcon icon={Delete02Icon} strokeWidth={2} />
				</Button>
			</div>
		</div>

		<!-- Middle Row: Live HP & MP Trackers -->
		<div class="grid grid-cols-1 gap-3 md:grid-cols-2">
			<!-- Hit Points (HP) Control -->
			<div class="flex flex-col gap-1.5 rounded-lg border border-border bg-muted/25 p-2.5">
				<div class="flex items-center justify-between text-xs">
					<span class="font-semibold tracking-wider text-muted-foreground uppercase">
						Hit Points (HP)
					</span>
					<span class="font-mono text-sm font-bold">
						{combatant.hp_current} / {combatant.hp_max}
					</span>
				</div>
				<div class="h-2 w-full overflow-hidden rounded-full bg-muted">
					<div
						class={cn(
							'h-full transition-all duration-150',
							hpPct <= 25 ? 'bg-destructive' : 'bg-primary'
						)}
						style:width={`${hpPct}%`}
					></div>
				</div>
				<div class="flex flex-wrap items-center justify-between gap-1 pt-0.5">
					<div class="flex items-center gap-1">
						{#each [-5, -1, 1, 5] as step (step)}
							<Button
								variant="outline"
								size="xs"
								class="h-6 px-2 font-mono text-xs"
								onclick={() =>
									onUpdateCombatant(combatant.instance_id, (c) => {
										const nextHp = Math.max(0, Math.min(c.hp_max, c.hp_current + step));
										return {
											...c,
											hp_current: nextHp,
											is_defeated: nextHp <= 0
										};
									})}
							>
								{step > 0 ? `+${step}` : step}
							</Button>
						{/each}
					</div>
					<div class="flex items-center gap-1">
						<Input
							type="number"
							min="1"
							placeholder="Amt"
							class="h-6 w-14 px-1.5 text-center font-mono text-xs"
							aria-label="Custom HP amount"
							bind:value={customHpDelta}
						/>
						<Button
							variant="destructive"
							size="xs"
							class="h-6 px-2 text-xs"
							onclick={() => applyCustomHp(-1)}
						>
							Dmg
						</Button>
						<Button
							variant="secondary"
							size="xs"
							class="h-6 px-2 text-xs"
							onclick={() => applyCustomHp(1)}
						>
							Heal
						</Button>
					</div>
				</div>
			</div>

			<!-- Magic Points (MP) Control -->
			<div class="flex flex-col gap-1.5 rounded-lg border border-border bg-muted/25 p-2.5">
				<div class="flex items-center justify-between text-xs">
					<span class="font-semibold tracking-wider text-muted-foreground uppercase">
						Magic Points (MP)
					</span>
					<span class="font-mono text-sm font-bold">
						{combatant.mp_current} / {combatant.mp_max}
					</span>
				</div>
				<div class="h-2 w-full overflow-hidden rounded-full bg-muted">
					<div
						class="h-full bg-secondary transition-all duration-150"
						style:width={`${mpPct}%`}
					></div>
				</div>
				<div class="flex flex-wrap items-center justify-between gap-1 pt-0.5">
					<div class="flex items-center gap-1">
						{#each [-5, -1, 1, 5] as step (step)}
							<Button
								variant="outline"
								size="xs"
								class="h-6 px-2 font-mono text-xs"
								onclick={() =>
									onUpdateCombatant(combatant.instance_id, (c) => ({
										...c,
										mp_current: Math.max(0, Math.min(c.mp_max, c.mp_current + step))
									}))}
							>
								{step > 0 ? `+${step}` : step}
							</Button>
						{/each}
					</div>
					<div class="flex items-center gap-1">
						<Input
							type="number"
							min="1"
							placeholder="MP"
							class="h-6 w-14 px-1.5 text-center font-mono text-xs"
							aria-label="Custom MP amount"
							bind:value={customMpDelta}
						/>
						<Button
							variant="outline"
							size="xs"
							class="h-6 px-2 text-xs"
							onclick={() => applyCustomMp(-1)}
						>
							Spend
						</Button>
						<Button
							variant="secondary"
							size="xs"
							class="h-6 px-2 text-xs"
							onclick={() => applyCustomMp(1)}
						>
							Restore
						</Button>
					</div>
				</div>
			</div>
		</div>

		<!-- Bottom Row: Status Conditions & Tactical Notes -->
		<div class="flex flex-wrap items-center justify-between gap-2 pt-0.5">
			<div class="flex flex-wrap items-center gap-1.5">
				<Select.Root
					type="single"
					value=""
					onValueChange={(cond) => {
						if (!cond) return;
						onUpdateCombatant(combatant.instance_id, (c) => {
							if (c.conditions.includes(cond)) return c;
							return { ...c, conditions: [...c.conditions, cond] };
						});
					}}
				>
					<Select.Trigger size="sm" class="h-7 text-xs" aria-label="Add status condition">
						<span>+ Condition</span>
					</Select.Trigger>
					<Select.Content class="max-h-60">
						<Select.Group>
							{#each COMMON_CONDITIONS as cond (cond)}
								<Select.Item value={cond} label={cond}>{cond}</Select.Item>
							{/each}
						</Select.Group>
					</Select.Content>
				</Select.Root>

				{#each combatant.conditions as cond (cond)}
					<Badge variant="secondary" class="gap-1 text-xs">
						<span>{cond}</span>
						<button
							type="button"
							onclick={() =>
								onUpdateCombatant(combatant.instance_id, (c) => ({
									...c,
									conditions: c.conditions.filter((item) => item !== cond)
								}))}
							aria-label={`Remove ${cond}`}
							class="ms-0.5 hover:text-foreground"
						>
							<HugeiconsIcon icon={Cancel01Icon} strokeWidth={2} class="size-3" />
						</button>
					</Badge>
				{/each}
			</div>

			<div class="w-full sm:w-64">
				<Input
					type="text"
					placeholder="Combat notes (concentrating, cover...)"
					class="h-7 text-xs"
					value={combatant.notes}
					aria-label={`Combat notes for ${combatant.name}`}
					oninput={(e) => {
						const val = e.currentTarget.value;
						onUpdateCombatant(combatant.instance_id, (c) => ({
							...c,
							notes: val
						}));
					}}
				/>
			</div>
		</div>
	</Card.Content>
</Card.Root>
