<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Empty from '#lib/components/ui/empty/index.js';
	import * as Field from '#lib/components/ui/field/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import * as Select from '#lib/components/ui/select/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import { cn } from '#lib/utils.js';
	import {
		ArrowLeft01Icon,
		ArrowRight01Icon,
		Cancel01Icon,
		Delete02Icon,
		DiceFaces05Icon,
		EyeIcon,
		FloppyDiskIcon,
		PlusSignIcon,
		RefreshIcon,
		Shield01Icon,
		SkullIcon,
		Sword01Icon,
		UserIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import {
		COMMON_CONDITIONS,
		type BuilderMonsterEntry,
		type CombatantInstance,
		type EncounterStateData
	} from './types.js';

	interface Props {
		encounterName: string;
		stateData: EncounterStateData;
		monsterLookup: Record<number, BuilderMonsterEntry>;
		savingState: boolean;
		onPrevTurn: () => void;
		onNextTurn: () => void;
		onRollAllInitiatives: () => void;
		onRebuildFromRoster: (rollInitiative: boolean) => void;
		onUpdateCombatant: (
			instanceId: string,
			updater: (c: CombatantInstance) => CombatantInstance
		) => void;
		onRemoveCombatant: (instanceId: string) => void;
		onAddCustomCombatant: (combatant: {
			name: string;
			type: 'monster' | 'character' | 'custom';
			initiative: number;
			hp_max: number;
			mp_max: number;
		}) => void;
		onSortByInitiative: () => void;
		onSaveState: () => void;
		onInspectMonster: (monster: BuilderMonsterEntry) => void;
	}

	let {
		encounterName,
		stateData,
		monsterLookup,
		savingState,
		onPrevTurn,
		onNextTurn,
		onRollAllInitiatives,
		onRebuildFromRoster,
		onUpdateCombatant,
		onRemoveCombatant,
		onAddCustomCombatant,
		onSortByInitiative,
		onSaveState,
		onInspectMonster
	}: Props = $props();

	let showAddCustom = $state(false);
	let customName = $state('');
	let customType = $state<'monster' | 'character' | 'custom'>('character');
	let customInit = $state('12');
	let customHp = $state('24');
	let customMp = $state('10');

	let customHpDeltas = $state<Record<string, string>>({});
	let customMpDeltas = $state<Record<string, string>>({});

	let activeCombatant = $derived(stateData.combatants[stateData.active_turn_index] ?? null);

	function submitCustomCombatant(e: SubmitEvent) {
		e.preventDefault();
		const clean = customName.trim();
		if (!clean) return;
		onAddCustomCombatant({
			name: clean,
			type: customType,
			initiative: Number.parseInt(customInit, 10) || 10,
			hp_max: Math.max(1, Number.parseInt(customHp, 10) || 20),
			mp_max: Math.max(0, Number.parseInt(customMp, 10) || 0)
		});
		customName = '';
		showAddCustom = false;
	}

	function applyCustomHpInput(instanceId: string, sign: 1 | -1) {
		const raw = customHpDeltas[instanceId];
		const val = Number.parseInt(raw ?? '', 10);
		if (!Number.isFinite(val) || val <= 0) return;
		onUpdateCombatant(instanceId, (c) => {
			const nextHp = Math.max(0, Math.min(c.hp_max, c.hp_current + sign * val));
			return {
				...c,
				hp_current: nextHp,
				is_defeated: nextHp <= 0 ? true : false
			};
		});
		customHpDeltas[instanceId] = '';
	}

	function applyCustomMpInput(instanceId: string, sign: 1 | -1) {
		const raw = customMpDeltas[instanceId];
		const val = Number.parseInt(raw ?? '', 10);
		if (!Number.isFinite(val) || val <= 0) return;
		onUpdateCombatant(instanceId, (c) => {
			const nextMp = Math.max(0, Math.min(c.mp_max, c.mp_current + sign * val));
			return {
				...c,
				mp_current: nextMp
			};
		});
		customMpDeltas[instanceId] = '';
	}
</script>

<div class="flex flex-col gap-4">
	<!-- Top Tracker Control Bar -->
	<Card.Root class="py-4">
		<Card.Content class="flex flex-col gap-4 px-4 py-0">
			<div class="flex flex-wrap items-center justify-between gap-3">
				<div class="flex flex-wrap items-center gap-2.5">
					<Badge variant="default" class="px-2.5 py-1 font-mono text-xs font-bold uppercase">
						Round {stateData.round_number}
					</Badge>
					<div class="flex flex-col">
						<h2 class="text-lg font-bold tracking-tight">
							{encounterName || 'Live Combat Tracker'}
						</h2>
						{#if activeCombatant}
							<span class="text-xs text-muted-foreground">
								Active Turn: <strong class="text-foreground">{activeCombatant.name}</strong>
								(Init {activeCombatant.initiative})
							</span>
						{:else}
							<span class="text-xs text-muted-foreground">No combatants initialized</span>
						{/if}
					</div>
				</div>

				<!-- Turn & Initiative Actions -->
				<div class="flex flex-wrap items-center gap-1.5">
					<Button
						variant="outline"
						size="sm"
						disabled={stateData.combatants.length === 0}
						onclick={onPrevTurn}
					>
						<HugeiconsIcon icon={ArrowLeft01Icon} strokeWidth={2} data-icon="inline-start" />
						<span>Prev Turn</span>
					</Button>

					<Button
						variant="default"
						size="sm"
						disabled={stateData.combatants.length === 0}
						onclick={onNextTurn}
					>
						<span>Next Turn</span>
						<HugeiconsIcon icon={ArrowRight01Icon} strokeWidth={2} data-icon="inline-end" />
					</Button>

					<Separator orientation="vertical" class="mx-1 hidden h-6 sm:block" />

					<Button
						variant="secondary"
						size="sm"
						disabled={stateData.combatants.length === 0}
						onclick={onRollAllInitiatives}
					>
						<HugeiconsIcon icon={DiceFaces05Icon} strokeWidth={2} data-icon="inline-start" />
						<span>Roll Initiatives</span>
					</Button>

					<Button variant="outline" size="sm" onclick={() => (showAddCustom = !showAddCustom)}>
						<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} data-icon="inline-start" />
						<span>Add Combatant</span>
					</Button>

					<Button
						variant="outline"
						size="sm"
						onclick={() => onRebuildFromRoster(true)}
						title="Reset combatants from current encounter roster"
					>
						<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
						<span>Reset Roster</span>
					</Button>

					<Button variant="outline" size="sm" disabled={savingState} onclick={onSaveState}>
						{#if savingState}
							<Spinner data-icon="inline-start" />
						{:else}
							<HugeiconsIcon icon={FloppyDiskIcon} strokeWidth={2} data-icon="inline-start" />
						{/if}
						<span>Save State</span>
					</Button>
				</div>
			</div>

			<!-- Expandable Add Custom Combatant / Reinforcement Form -->
			{#if showAddCustom}
				<form onsubmit={submitCustomCombatant} class="border-t border-border pt-3">
					<Field.FieldGroup class="grid grid-cols-1 items-end gap-3 sm:grid-cols-6">
						<Field.Field class="sm:col-span-2">
							<Field.FieldLabel for="custom-combatant-name">Combatant Name</Field.FieldLabel>
							<Input
								id="custom-combatant-name"
								type="text"
								placeholder="e.g. Sir Kaelen or Guard Captain"
								required
								bind:value={customName}
							/>
						</Field.Field>

						<Field.Field>
							<Field.FieldLabel for="custom-combatant-type">Role</Field.FieldLabel>
							<Select.Root
								type="single"
								value={customType}
								onValueChange={(v) => {
									if (v === 'monster' || v === 'character' || v === 'custom') customType = v;
								}}
							>
								<Select.Trigger id="custom-combatant-type" class="w-full" aria-label="Role">
									<span class="capitalize">{customType}</span>
								</Select.Trigger>
								<Select.Content>
									<Select.Group>
										<Select.Item value="character" label="Party Character">
											Party Character
										</Select.Item>
										<Select.Item value="monster" label="Enemy / Monster">
											Enemy / Monster
										</Select.Item>
										<Select.Item value="custom" label="Ally / Neutral">Ally / Neutral</Select.Item>
									</Select.Group>
								</Select.Content>
							</Select.Root>
						</Field.Field>

						<Field.Field>
							<Field.FieldLabel for="custom-combatant-init">Initiative</Field.FieldLabel>
							<Input
								id="custom-combatant-init"
								type="number"
								class="font-mono"
								bind:value={customInit}
							/>
						</Field.Field>

						<Field.Field>
							<Field.FieldLabel for="custom-combatant-hp">Max HP / MP</Field.FieldLabel>
							<div class="flex items-center gap-1">
								<Input
									id="custom-combatant-hp"
									type="number"
									min="1"
									placeholder="HP"
									class="font-mono"
									bind:value={customHp}
								/>
								<Input
									type="number"
									min="0"
									placeholder="MP"
									class="font-mono"
									aria-label="Max MP"
									bind:value={customMp}
								/>
							</div>
						</Field.Field>

						<div class="flex items-center justify-end gap-1.5">
							<Button type="submit" size="sm">Add</Button>
							<Button
								type="button"
								variant="ghost"
								size="sm"
								onclick={() => (showAddCustom = false)}
							>
								Cancel
							</Button>
						</div>
					</Field.FieldGroup>
				</form>
			{/if}
		</Card.Content>
	</Card.Root>

	<!-- Combatant Turn Order List -->
	{#if stateData.combatants.length === 0}
		<Card.Root class="py-10">
			<Empty.Root>
				<Empty.Header>
					<Empty.Media variant="icon">
						<HugeiconsIcon icon={Sword01Icon} strokeWidth={2} />
					</Empty.Media>
					<Empty.Title>No active combatants</Empty.Title>
					<Empty.Description>
						Populate your encounter in the Builder tab and click "Launch Combat Tracker", or add a
						custom combatant above.
					</Empty.Description>
				</Empty.Header>
				<Empty.Content>
					<Button variant="default" size="sm" onclick={() => onRebuildFromRoster(true)}>
						<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
						Populate from Roster
					</Button>
				</Empty.Content>
			</Empty.Root>
		</Card.Root>
	{:else}
		<div class="flex flex-col gap-3">
			{#each stateData.combatants as combatant, idx (combatant.instance_id)}
				{@const isCurrentTurn = idx === stateData.active_turn_index}
				{@const hpPct =
					combatant.hp_max > 0
						? Math.max(
								0,
								Math.min(100, Math.round((combatant.hp_current / combatant.hp_max) * 100))
							)
						: 0}
				{@const mpPct =
					combatant.mp_max > 0
						? Math.max(
								0,
								Math.min(100, Math.round((combatant.mp_current / combatant.mp_max) * 100))
							)
						: 0}
				{@const refMonster =
					combatant.type === 'monster' && typeof combatant.ref_id === 'number'
						? monsterLookup[combatant.ref_id]
						: undefined}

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
								<!-- Editable Initiative Box -->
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

									<!-- Defences Line -->
									{#if combatant.defences}
										<div
											class="flex flex-wrap items-center gap-2 font-mono text-xs text-muted-foreground"
										>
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

							<!-- Right Actions: Inspect Statblock, Defeated Toggle, Delete -->
							<div class="flex items-center gap-1.5">
								{#if refMonster}
									<Button variant="outline" size="xs" onclick={() => onInspectMonster(refMonster)}>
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
															is_defeated: nextHp <= 0 ? true : false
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
											value={customHpDeltas[combatant.instance_id] ?? ''}
											aria-label="Custom HP amount"
											oninput={(e) => {
												customHpDeltas[combatant.instance_id] = e.currentTarget.value;
											}}
										/>
										<Button
											variant="destructive"
											size="xs"
											class="h-6 px-2 text-xs"
											onclick={() => applyCustomHpInput(combatant.instance_id, -1)}
										>
											Dmg
										</Button>
										<Button
											variant="secondary"
											size="xs"
											class="h-6 px-2 text-xs"
											onclick={() => applyCustomHpInput(combatant.instance_id, 1)}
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
											value={customMpDeltas[combatant.instance_id] ?? ''}
											aria-label="Custom MP amount"
											oninput={(e) => {
												customMpDeltas[combatant.instance_id] = e.currentTarget.value;
											}}
										/>
										<Button
											variant="outline"
											size="xs"
											class="h-6 px-2 text-xs"
											onclick={() => applyCustomMpInput(combatant.instance_id, -1)}
										>
											Spend
										</Button>
										<Button
											variant="secondary"
											size="xs"
											class="h-6 px-2 text-xs"
											onclick={() => applyCustomMpInput(combatant.instance_id, 1)}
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
			{/each}
		</div>
	{/if}
</div>
