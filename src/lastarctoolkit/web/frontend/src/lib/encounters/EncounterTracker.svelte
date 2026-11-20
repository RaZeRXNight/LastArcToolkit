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
	import {
		ArrowLeft01Icon,
		ArrowRight01Icon,
		DiceFaces05Icon,
		FloppyDiskIcon,
		PlusSignIcon,
		RefreshIcon,
		Sword01Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import CombatantCard from './tracker/CombatantCard.svelte';
	import type { BuilderMonsterEntry, CombatantInstance, EncounterStateData } from './types.js';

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
				{@const refMonster =
					combatant.type === 'monster' && typeof combatant.ref_id === 'number'
						? monsterLookup[combatant.ref_id]
						: undefined}
				<CombatantCard
					{combatant}
					{isCurrentTurn}
					{refMonster}
					{onUpdateCombatant}
					{onRemoveCombatant}
					{onSortByInitiative}
					{onInspectMonster}
				/>
			{/each}
		</div>
	{/if}
</div>
