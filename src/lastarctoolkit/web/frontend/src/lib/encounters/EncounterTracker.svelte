<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Empty from '#lib/components/ui/empty/index.js';
	import * as ScrollArea from '#lib/components/ui/scroll-area/index.js';
	import { RefreshIcon, Sword01Icon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import EncounterDetails from './EncounterDetails.svelte';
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
		onSaveState
	}: Props = $props();

	let manualSelectedId = $state<string | null>(null);

	function resolveMonsterEntry(
		combatant: CombatantInstance | null
	): BuilderMonsterEntry | undefined {
		if (!combatant || combatant.type !== 'monster') return undefined;
		if (typeof combatant.ref_id === 'number' && monsterLookup[combatant.ref_id]) {
			return monsterLookup[combatant.ref_id];
		}
		const baseName = combatant.name
			.replace(/\s+#\d+$/, '')
			.trim()
			.toLowerCase();
		return Object.values(monsterLookup).find((m) => m.name.toLowerCase() === baseName);
	}

	let selectedCombatant = $derived.by<CombatantInstance | null>(() => {
		if (manualSelectedId) {
			const manual = stateData.combatants.find(
				(c) => c.instance_id === manualSelectedId && c.type === 'monster'
			);
			if (manual) return manual;
		}
		const active = stateData.combatants[stateData.active_turn_index];
		if (active && active.type === 'monster') {
			return active;
		}
		return stateData.combatants.find((c) => c.type === 'monster') ?? null;
	});

	let selectedMonster = $derived(resolveMonsterEntry(selectedCombatant) ?? null);
</script>

<!-- Split 80/20 Combat Tracker Workspace (Roster -> Details) -->
<div class="grid grid-cols-1 items-start gap-4 lg:grid-cols-[minmax(0,4fr)_minmax(0,2fr)]">
	<!-- Left (60%): Combatant Turn Order List -->
	{#if stateData.combatants.length === 0}
		<Card.Root
			class="flex items-center justify-center py-10 lg:h-[calc(100dvh-11.5rem)] lg:max-h-184 lg:min-h-104"
		>
			<Empty.Root>
				<Empty.Header>
					<Empty.Media variant="icon">
						<HugeiconsIcon icon={Sword01Icon} strokeWidth={2} />
					</Empty.Media>
					<Empty.Title>No active combatants</Empty.Title>
					<Empty.Description>
						Populate your encounter in the Builder tab and click "Launch Combat Tracker", or add a
						custom combatant in the panel.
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
		<Card.Root
			class="flex flex-col gap-0 py-3 lg:h-[calc(100dvh-11.5rem)] lg:max-h-184 lg:min-h-104"
		>
			<Card.Header
				class="flex shrink-0 items-center justify-between gap-2 border-b border-border px-3.5 pt-0 pb-2.5"
			>
				<div class="flex items-center gap-2">
					<HugeiconsIcon icon={Sword01Icon} strokeWidth={2} class="size-4 text-primary" />
					<Card.Title class="text-sm font-bold">Initiative Order</Card.Title>
					<Badge variant="secondary" class="px-1.5 py-0 text-[10px]">
						{stateData.combatants.length}
					</Badge>
				</div>
				<span class="text-xs text-muted-foreground">Lowest roll acts first</span>
			</Card.Header>

			<Card.Content class="flex min-h-0 flex-1 flex-col px-3 pt-2.5 pb-0">
				<ScrollArea.Root orientation="vertical" class="min-h-0 flex-1 pe-2.5">
					<div class="flex flex-col gap-2 pb-1">
						{#each stateData.combatants as combatant, idx (combatant.instance_id)}
							{@const isCurrentTurn = idx === stateData.active_turn_index}
							{@const isSelected = selectedCombatant?.instance_id === combatant.instance_id}
							{@const refMonster = resolveMonsterEntry(combatant)}
							<CombatantCard
								{combatant}
								{isCurrentTurn}
								{isSelected}
								{refMonster}
								onSelect={combatant.type === 'monster'
									? () => {
											manualSelectedId = combatant.instance_id;
										}
									: undefined}
								{onUpdateCombatant}
								{onRemoveCombatant}
								{onSortByInitiative}
							/>
						{/each}
					</div>
				</ScrollArea.Root>
			</Card.Content>
		</Card.Root>
	{/if}

	<!-- Right Half: EncounterDetails (Control Bar Header + Selected Monster Sheet Body) -->
	<EncounterDetails
		{encounterName}
		{stateData}
		{selectedCombatant}
		{selectedMonster}
		{savingState}
		onPrevTurn={() => {
			manualSelectedId = null;
			onPrevTurn();
		}}
		onNextTurn={() => {
			manualSelectedId = null;
			onNextTurn();
		}}
		onRollAllInitiatives={() => {
			manualSelectedId = null;
			onRollAllInitiatives();
		}}
		onRebuildFromRoster={(rollInit) => {
			manualSelectedId = null;
			onRebuildFromRoster(rollInit);
		}}
		{onAddCustomCombatant}
		{onSaveState}
	/>
</div>
