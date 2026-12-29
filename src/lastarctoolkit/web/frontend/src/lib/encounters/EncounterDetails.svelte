<script lang="ts">
	import CompendiumItemLink from '#lib/compendium/CompendiumItemLink.svelte';
	import MonsterDetail from '#lib/compendium/detail/MonsterDetail.svelte';
	import type { MonsterEntry } from '#lib/compendium/types.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Empty from '#lib/components/ui/empty/index.js';
	import * as Field from '#lib/components/ui/field/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import * as Popover from '#lib/components/ui/popover/index.js';
	import * as ScrollArea from '#lib/components/ui/scroll-area/index.js';
	import * as Select from '#lib/components/ui/select/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import WeaponRangeReferenceTable from '#lib/shared/WeaponRangeReferenceTable.svelte';
	import {
		ArrowLeft01Icon,
		ArrowRight01Icon,
		ArrowUpRight01Icon,
		DiceFaces05Icon,
		FloppyDiskIcon,
		PlusSignIcon,
		RefreshIcon,
		SkullIcon,
		Target02Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import type { BuilderMonsterEntry, CombatantInstance, EncounterStateData } from './types.js';

	interface Props {
		encounterName: string;
		stateData: EncounterStateData;
		selectedCombatant: CombatantInstance | null;
		selectedMonster: BuilderMonsterEntry | null;
		savingState: boolean;
		onPrevTurn: () => void;
		onNextTurn: () => void;
		onRollAllInitiatives: () => void;
		onRebuildFromRoster: (rollInitiative: boolean) => void;
		onAddCustomCombatant: (combatant: {
			name: string;
			type: 'monster' | 'character' | 'custom';
			initiative: number;
			hp_max: number;
			mp_max: number;
		}) => void;
		onSaveState: () => void;
	}

	let {
		encounterName,
		stateData,
		selectedCombatant,
		selectedMonster,
		savingState,
		onPrevTurn,
		onNextTurn,
		onRollAllInitiatives,
		onRebuildFromRoster,
		onAddCustomCombatant,
		onSaveState
	}: Props = $props();

	let showAddCustom = $state(false);
	let customName = $state('');
	let customType = $state<'monster' | 'character' | 'custom'>('character');
	let customInit = $state('6');
	let customHp = $state('24');
	let customMp = $state('10');

	let activeCombatant = $derived(stateData.combatants[stateData.active_turn_index] ?? null);

	let effectiveMonster = $derived.by<MonsterEntry | null>(() => {
		if (selectedMonster) return selectedMonster;
		if (selectedCombatant && selectedCombatant.type === 'monster') {
			return {
				name: selectedCombatant.name,
				header: {
					cr: selectedCombatant.cr ?? undefined,
					level:
						selectedCombatant.level !== null && selectedCombatant.level !== undefined
							? String(selectedCombatant.level)
							: undefined,
					hp: String(selectedCombatant.hp_max),
					mp: String(selectedCombatant.mp_max),
					init: selectedCombatant.init_die
				},
				defence: selectedCombatant.defences
					? {
							ref: selectedCombatant.defences.ref ?? undefined,
							fort: selectedCombatant.defences.fort ?? undefined,
							will: selectedCombatant.defences.will ?? undefined,
							dr: selectedCombatant.defences.dr ?? undefined
						}
					: undefined
			};
		}
		return null;
	});

	function submitCustomCombatant(e: SubmitEvent) {
		e.preventDefault();
		const clean = customName.trim();
		if (!clean) return;
		onAddCustomCombatant({
			name: clean,
			type: customType,
			initiative: Math.max(1, Number.parseInt(customInit, 10) || 6),
			hp_max: Math.max(1, Number.parseInt(customHp, 10) || 20),
			mp_max: Math.max(0, Number.parseInt(customMp, 10) || 0)
		});
		customName = '';
		showAddCustom = false;
	}
</script>

<Card.Root class="flex flex-col gap-0 py-3 lg:h-[calc(100dvh-11.5rem)] lg:max-h-184 lg:min-h-104">
	<!-- Header: Top Tracker Control Bar -->
	<Card.Header class="flex shrink-0 flex-col gap-2.5 border-b border-border px-3.5 pt-0 pb-3">
		<div class="flex flex-wrap items-center justify-between gap-2">
			<div class="flex min-w-0 items-center gap-2">
				<Badge variant="default" class="px-2 py-0.5 font-mono text-xs font-bold uppercase">
					Round {stateData.round_number}
				</Badge>
				<div class="flex min-w-0 flex-col">
					<h2 class="truncate text-base font-bold tracking-tight">
						{encounterName || 'Live Combat Tracker'}
					</h2>
					{#if activeCombatant}
						<span class="truncate text-xs text-muted-foreground">
							Active Turn: <strong class="text-foreground">{activeCombatant.name}</strong>
							(Init {activeCombatant.initiative})
						</span>
					{:else}
						<span class="text-xs text-muted-foreground">No combatants initialized</span>
					{/if}
				</div>
			</div>

			<div class="flex items-center gap-1">
				<Button
					variant="outline"
					size="xs"
					disabled={stateData.combatants.length === 0}
					onclick={onPrevTurn}
				>
					<HugeiconsIcon icon={ArrowLeft01Icon} strokeWidth={2} data-icon="inline-start" />
					<span>Prev</span>
				</Button>

				<Button
					variant="default"
					size="xs"
					disabled={stateData.combatants.length === 0}
					onclick={onNextTurn}
				>
					<span>Next Turn</span>
					<HugeiconsIcon icon={ArrowRight01Icon} strokeWidth={2} data-icon="inline-end" />
				</Button>
			</div>
		</div>

		<!-- Secondary Control Row: Roll, Add, Reset, Save -->
		<div class="flex flex-wrap items-center gap-1.5">
			<Button
				variant="secondary"
				size="xs"
				disabled={stateData.combatants.length === 0}
				onclick={onRollAllInitiatives}
			>
				<HugeiconsIcon icon={DiceFaces05Icon} strokeWidth={2} data-icon="inline-start" />
				<span>Roll Init</span>
			</Button>

			<Button variant="outline" size="xs" onclick={() => (showAddCustom = !showAddCustom)}>
				<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} data-icon="inline-start" />
				<span>Add Combatant</span>
			</Button>

			<Button
				variant="outline"
				size="xs"
				onclick={() => onRebuildFromRoster(true)}
				title="Reset combatants from current encounter roster"
			>
				<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
				<span>Reset Roster</span>
			</Button>

			<Button variant="outline" size="xs" disabled={savingState} onclick={onSaveState}>
				{#if savingState}
					<Spinner data-icon="inline-start" />
				{:else}
					<HugeiconsIcon icon={FloppyDiskIcon} strokeWidth={2} data-icon="inline-start" />
				{/if}
				<span>Save State</span>
			</Button>

			<Popover.Root>
				<Popover.Trigger>
					{#snippet child({ props })}
						<Button
							{...props}
							variant="outline"
							size="xs"
							title="View Last Arc weapon range penalties"
						>
							<HugeiconsIcon icon={Target02Icon} strokeWidth={2} data-icon="inline-start" />
							<span>Ranges</span>
						</Button>
					{/snippet}
				</Popover.Trigger>
				<Popover.Content align="end" class="w-80 p-3 sm:w-96">
					<WeaponRangeReferenceTable />
				</Popover.Content>
			</Popover.Root>
		</div>

		<!-- Expandable Add Custom Combatant / Reinforcement Form -->
		{#if showAddCustom}
			<form onsubmit={submitCustomCombatant} class="border-t border-border pt-2.5">
				<Field.FieldGroup class="grid grid-cols-1 items-end gap-2 sm:grid-cols-6">
					<Field.Field class="sm:col-span-2">
						<Field.FieldLabel for="custom-combatant-name">Name</Field.FieldLabel>
						<Input
							id="custom-combatant-name"
							type="text"
							placeholder="e.g. Guard Captain"
							required
							class="h-8 text-xs"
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
							<Select.Trigger
								id="custom-combatant-type"
								size="sm"
								class="h-8 w-full text-xs"
								aria-label="Role"
							>
								<span class="capitalize">{customType}</span>
							</Select.Trigger>
							<Select.Content>
								<Select.Group>
									<Select.Item value="character" label="Party Character">
										Party Character
									</Select.Item>
									<Select.Item value="monster" label="Enemy / Monster">Enemy / Monster</Select.Item>
									<Select.Item value="custom" label="Ally / Neutral">Ally / Neutral</Select.Item>
								</Select.Group>
							</Select.Content>
						</Select.Root>
					</Field.Field>

					<Field.Field>
						<Field.FieldLabel for="custom-combatant-init">Init</Field.FieldLabel>
						<Input
							id="custom-combatant-init"
							type="number"
							class="h-8 font-mono text-xs"
							bind:value={customInit}
						/>
					</Field.Field>

					<Field.Field>
						<Field.FieldLabel for="custom-combatant-hp">HP / MP</Field.FieldLabel>
						<div class="flex items-center gap-1">
							<Input
								id="custom-combatant-hp"
								type="number"
								min="1"
								placeholder="HP"
								class="h-8 px-1.5 font-mono text-xs"
								bind:value={customHp}
							/>
							<Input
								type="number"
								min="0"
								placeholder="MP"
								class="h-8 px-1.5 font-mono text-xs"
								aria-label="Max MP"
								bind:value={customMp}
							/>
						</div>
					</Field.Field>

					<div class="flex items-center justify-end gap-1">
						<Button type="submit" size="xs">Add</Button>
						<Button type="button" variant="ghost" size="xs" onclick={() => (showAddCustom = false)}>
							Cancel
						</Button>
					</div>
				</Field.FieldGroup>
			</form>
		{/if}
	</Card.Header>

	<!-- Body: Sheet of Currently Selected Monster -->
	<Card.Content class="flex min-h-0 flex-1 flex-col gap-3 px-3.5 pt-3 pb-0">
		{#if effectiveMonster}
			{@const h = effectiveMonster.header ?? {}}
			<div class="flex shrink-0 flex-wrap items-start justify-between gap-2">
				<div class="flex min-w-0 flex-col gap-1">
					<div class="flex flex-wrap items-center gap-1.5">
						<Badge variant="default" class="text-[10px]">Monster Sheet</Badge>
						{#if h.cr}
							<Badge variant="secondary" class="font-mono text-[10px]">CR {h.cr}</Badge>
						{/if}
						{#if h.level}
							<Badge variant="outline" class="font-mono text-[10px]">Level {h.level}</Badge>
						{/if}
						{#if h.size}
							<Badge variant="outline" class="text-[10px]">{h.size}</Badge>
						{/if}
						{#if h.type}
							<Badge variant="outline" class="text-[10px] capitalize">{h.type}</Badge>
						{/if}
					</div>
					<div class="flex flex-wrap items-baseline gap-2">
						<h3 class="text-lg font-bold tracking-tight text-foreground">
							{#if selectedMonster}
								<CompendiumItemLink
									type="monsters"
									target={selectedMonster}
									class="hover:text-primary hover:underline"
								>
									{effectiveMonster.name}
								</CompendiumItemLink>
							{:else}
								{effectiveMonster.name}
							{/if}
						</h3>
						{#if selectedCombatant && selectedCombatant.name !== effectiveMonster.name}
							<span class="text-xs font-medium text-muted-foreground">
								({selectedCombatant.name} • {selectedCombatant.hp_current}/{selectedCombatant.hp_max}
								HP)
							</span>
						{/if}
					</div>
				</div>

				{#if selectedMonster}
					<CompendiumItemLink
						as="button"
						variant="outline"
						size="xs"
						type="monsters"
						target={selectedMonster}
						ariaLabel={`Open full page for ${selectedMonster.name}`}
					>
						<span>Open Page</span>
						<HugeiconsIcon icon={ArrowUpRight01Icon} strokeWidth={2} data-icon="inline-end" />
					</CompendiumItemLink>
				{/if}
			</div>

			<Separator class="shrink-0" />

			<ScrollArea.Root orientation="vertical" class="min-h-0 flex-1 pe-3">
				<div class="flex min-w-0 flex-col gap-4 pb-2">
					<MonsterDetail monster={effectiveMonster} />
				</div>
			</ScrollArea.Root>
		{:else}
			<div class="flex flex-1 items-center justify-center py-8">
				<Empty.Root>
					<Empty.Header>
						<Empty.Media variant="icon">
							<HugeiconsIcon icon={SkullIcon} strokeWidth={2} />
						</Empty.Media>
						<Empty.Title>No monster selected</Empty.Title>
						<Empty.Description>
							Select a monster from the turn order list to inspect its full statblock sheet during
							combat.
						</Empty.Description>
					</Empty.Header>
				</Empty.Root>
			</div>
		{/if}
	</Card.Content>
</Card.Root>
