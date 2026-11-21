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
		MinusSignIcon,
		PlusSignIcon,
		Shield01Icon,
		SkullIcon,
		UserIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { COMMON_CONDITIONS } from '#lib/constants.js';
	import { resolveStatInput } from '../calculator.js';
	import { type BuilderMonsterEntry, type CombatantInstance } from '../types.js';

	interface Props {
		combatant: CombatantInstance;
		isCurrentTurn: boolean;
		isSelected?: boolean;
		refMonster?: BuilderMonsterEntry;
		onSelect?: () => void;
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
		isSelected = false,
		refMonster,
		onSelect,
		onUpdateCombatant,
		onRemoveCombatant,
		onSortByInitiative
	}: Props = $props();

	let monsterStatblockHref = $derived(
		refMonster
			? resolve(
					`/compendium?type=monsters&query=${encodeURIComponent(refMonster.name)}&item=${encodeURIComponent(refMonster.name)}`
				)
			: combatant.type === 'monster'
				? resolve(
						`/compendium?type=monsters&query=${encodeURIComponent(combatant.name.replace(/\s+#\d+$/, ''))}&item=${encodeURIComponent(combatant.name.replace(/\s+#\d+$/, ''))}`
					)
				: null
	);

	let editingHp = $state<string | null>(null);
	let editingMp = $state<string | null>(null);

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

	function commitHpInput() {
		if (editingHp === null) return;
		const raw = editingHp;
		editingHp = null;
		onUpdateCombatant(combatant.instance_id, (c) => {
			const nextHp = resolveStatInput(c.hp_current, c.hp_max, raw);
			return {
				...c,
				hp_current: nextHp,
				is_defeated: nextHp <= 0
			};
		});
	}

	function commitMpInput() {
		if (editingMp === null) return;
		const raw = editingMp;
		editingMp = null;
		onUpdateCombatant(combatant.instance_id, (c) => ({
			...c,
			mp_current: resolveStatInput(c.mp_current, c.mp_max, raw)
		}));
	}

	function stepHp(sign: 1 | -1) {
		const raw = editingHp?.trim() ?? '';
		editingHp = null;
		onUpdateCombatant(combatant.instance_id, (c) => {
			let nextHp: number;
			if (raw && raw !== String(c.hp_current)) {
				if (/^\d+$/.test(raw)) {
					const delta = Number.parseInt(raw, 10);
					nextHp = Math.max(0, Math.min(c.hp_max, c.hp_current + sign * delta));
				} else {
					nextHp = resolveStatInput(c.hp_current, c.hp_max, raw);
				}
			} else {
				nextHp = Math.max(0, Math.min(c.hp_max, c.hp_current + sign));
			}
			return {
				...c,
				hp_current: nextHp,
				is_defeated: nextHp <= 0
			};
		});
	}

	function stepMp(sign: 1 | -1) {
		const raw = editingMp?.trim() ?? '';
		editingMp = null;
		onUpdateCombatant(combatant.instance_id, (c) => {
			let nextMp: number;
			if (raw && raw !== String(c.mp_current)) {
				if (/^\d+$/.test(raw)) {
					const delta = Number.parseInt(raw, 10);
					nextMp = Math.max(0, Math.min(c.mp_max, c.mp_current + sign * delta));
				} else {
					nextMp = resolveStatInput(c.mp_current, c.mp_max, raw);
				}
			} else {
				nextMp = Math.max(0, Math.min(c.mp_max, c.mp_current + sign));
			}
			return {
				...c,
				mp_current: nextMp
			};
		});
	}
</script>

<Card.Root
	class={cn(
		'py-2.5 transition-all',
		isCurrentTurn && 'ring-2 ring-primary',
		isSelected && !isCurrentTurn && 'border-primary/60 bg-primary/5',
		combatant.is_defeated && 'opacity-60'
	)}
>
	<Card.Content class="flex flex-col gap-2 px-3 py-0">
		<!-- Top Row: Initiative, Name, Badges, Defences, Actions -->
		<div class="flex flex-wrap items-center justify-between gap-2">
			<div class="flex min-w-0 flex-1 flex-wrap items-center gap-2">
				<Input
					type="number"
					class="h-7 w-12 shrink-0 px-1 text-center font-mono text-xs font-bold"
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

				<div class="flex min-w-0 flex-1 flex-col gap-0.5">
					<div class="flex flex-wrap items-center gap-1">
						{#if isCurrentTurn}
							<Badge variant="default" class="px-1.5 py-0 text-[10px] uppercase">Active</Badge>
						{/if}
						<Badge
							variant={combatant.type === 'character' ? 'secondary' : 'outline'}
							class="gap-1 px-1.5 py-0 text-[10px] capitalize"
						>
							<HugeiconsIcon
								icon={combatant.type === 'character' ? UserIcon : SkullIcon}
								strokeWidth={2}
							/>
							<span>{combatant.type}</span>
						</Badge>
						{#if combatant.type === 'monster' && onSelect}
							<button
								type="button"
								onclick={onSelect}
								class={cn(
									'truncate text-left text-sm font-bold hover:text-primary hover:underline',
									combatant.is_defeated && 'text-muted-foreground line-through'
								)}
							>
								{combatant.name}
							</button>
						{:else}
							<span
								class={cn(
									'truncate text-sm font-bold',
									combatant.is_defeated && 'text-muted-foreground line-through'
								)}
							>
								{combatant.name}
							</span>
						{/if}
						{#if combatant.init_die}
							<Badge variant="outline" class="px-1.5 py-0 font-mono text-[10px]">
								{combatant.init_die}
							</Badge>
						{/if}
						{#if combatant.cr}
							<Badge variant="outline" class="px-1.5 py-0 font-mono text-[10px]">
								CR {combatant.cr}
							</Badge>
						{/if}
						{#if combatant.level}
							<Badge variant="outline" class="px-1.5 py-0 font-mono text-[10px]">
								Lv {combatant.level}
							</Badge>
						{/if}
						{#if combatant.is_defeated}
							<Badge variant="destructive" class="px-1.5 py-0 text-[10px] uppercase">
								Defeated
							</Badge>
						{/if}
					</div>

					{#if combatant.defences}
						<div
							class="flex flex-wrap items-center gap-1.5 font-mono text-[11px] text-muted-foreground"
						>
							<HugeiconsIcon icon={Shield01Icon} strokeWidth={2} class="size-3" />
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

			<div class="flex shrink-0 items-center gap-1">
				{#if combatant.type === 'monster' && onSelect}
					<Button
						variant={isSelected ? 'default' : 'outline'}
						size="xs"
						onclick={onSelect}
						aria-label={`Inspect ${combatant.name} statblock`}
					>
						<HugeiconsIcon icon={EyeIcon} strokeWidth={2} data-icon="inline-start" />
						<span>Sheet</span>
					</Button>
				{:else if monsterStatblockHref}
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

		<!-- Middle Column: Stacked Compact HP & MP Controls -->
		<div class="flex flex-col gap-1.5">
			<!-- Hit Points (HP) Control -->
			<div
				class="flex items-center gap-2 rounded-md border border-border bg-muted/25 px-2.5 py-1.5"
			>
				<span
					class="w-6 shrink-0 text-[11px] font-bold tracking-wider text-muted-foreground uppercase"
				>
					HP
				</span>
				<div class="h-2 min-w-10 flex-1 overflow-hidden rounded-full bg-muted">
					<div
						class={cn(
							'h-full transition-all duration-150',
							hpPct <= 25 ? 'bg-destructive' : 'bg-primary'
						)}
						style:width={`${hpPct}%`}
					></div>
				</div>
				<div class="flex shrink-0 items-center gap-1">
					<Button
						variant="outline"
						size="icon-xs"
						class="size-6"
						onmousedown={(e) => e.preventDefault()}
						onclick={() => stepHp(-1)}
						aria-label={`Decrease ${combatant.name} HP`}
					>
						<HugeiconsIcon icon={MinusSignIcon} strokeWidth={2} />
					</Button>
					<Input
						type="text"
						inputmode="text"
						class="h-6 w-14 px-1 text-center font-mono text-xs font-bold"
						value={editingHp ?? String(combatant.hp_current)}
						aria-label={`${combatant.name} current HP`}
						onfocus={(e) => {
							editingHp = String(combatant.hp_current);
							e.currentTarget.select();
						}}
						oninput={(e) => {
							editingHp = e.currentTarget.value;
						}}
						onblur={() => commitHpInput()}
						onkeydown={(e) => {
							if (e.key === 'Enter') {
								e.preventDefault();
								commitHpInput();
								e.currentTarget.blur();
							} else if (e.key === 'Escape') {
								editingHp = null;
								e.currentTarget.blur();
							}
						}}
					/>
					<span class="min-w-8 font-mono text-xs font-semibold text-muted-foreground">
						/ {combatant.hp_max}
					</span>
					<Button
						variant="outline"
						size="icon-xs"
						class="size-6"
						onmousedown={(e) => e.preventDefault()}
						onclick={() => stepHp(1)}
						aria-label={`Increase ${combatant.name} HP`}
					>
						<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} />
					</Button>
				</div>
			</div>

			<!-- Magic Points (MP) Control -->
			<div
				class="flex items-center gap-2 rounded-md border border-border bg-muted/25 px-2.5 py-1.5"
			>
				<span
					class="w-6 shrink-0 text-[11px] font-bold tracking-wider text-muted-foreground uppercase"
				>
					MP
				</span>
				<div class="h-2 min-w-10 flex-1 overflow-hidden rounded-full bg-muted">
					<div
						class="h-full bg-secondary transition-all duration-150"
						style:width={`${mpPct}%`}
					></div>
				</div>
				<div class="flex shrink-0 items-center gap-1">
					<Button
						variant="outline"
						size="icon-xs"
						class="size-6"
						onmousedown={(e) => e.preventDefault()}
						onclick={() => stepMp(-1)}
						aria-label={`Decrease ${combatant.name} MP`}
					>
						<HugeiconsIcon icon={MinusSignIcon} strokeWidth={2} />
					</Button>
					<Input
						type="text"
						inputmode="text"
						class="h-6 w-14 px-1 text-center font-mono text-xs font-bold"
						value={editingMp ?? String(combatant.mp_current)}
						aria-label={`${combatant.name} current MP`}
						onfocus={(e) => {
							editingMp = String(combatant.mp_current);
							e.currentTarget.select();
						}}
						oninput={(e) => {
							editingMp = e.currentTarget.value;
						}}
						onblur={() => commitMpInput()}
						onkeydown={(e) => {
							if (e.key === 'Enter') {
								e.preventDefault();
								commitMpInput();
								e.currentTarget.blur();
							} else if (e.key === 'Escape') {
								editingMp = null;
								e.currentTarget.blur();
							}
						}}
					/>
					<span class="min-w-8 font-mono text-xs font-semibold text-muted-foreground">
						/ {combatant.mp_max}
					</span>
					<Button
						variant="outline"
						size="icon-xs"
						class="size-6"
						onmousedown={(e) => e.preventDefault()}
						onclick={() => stepMp(1)}
						aria-label={`Increase ${combatant.name} MP`}
					>
						<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} />
					</Button>
				</div>
			</div>
		</div>

		<!-- Bottom Row: Status Conditions & Tactical Notes -->
		<div class="flex flex-wrap items-center justify-between gap-1.5">
			<div class="flex flex-wrap items-center gap-1">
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
					<Select.Trigger size="sm" class="h-6 px-2 text-xs" aria-label="Add status condition">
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
					<Badge variant="secondary" class="gap-1 px-1.5 py-0 text-[11px]">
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

			<div class="min-w-36 flex-1 sm:max-w-56">
				<Input
					type="text"
					placeholder="Notes (cover, concentration...)"
					class="h-6 px-2 text-xs"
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
