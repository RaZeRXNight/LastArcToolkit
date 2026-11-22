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
	import { Textarea } from '#lib/components/ui/textarea/index.js';
	import { MAX_MONSTER_COUNT } from '#lib/constants.js';
	import { resolve } from '$app/paths';
	import {
		Delete02Icon,
		EyeIcon,
		FloppyDiskIcon,
		MinusSignIcon,
		PlayIcon,
		PlusSignIcon,
		Sword01Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import type { EncounterDifficulty, EncounterMonsterItem, EncounterRecord } from './types.js';

	interface Props {
		encounterId: string | null;
		encounterName: string;
		encounterSummary: string;
		roster: EncounterMonsterItem[];
		savedEncounters: EncounterRecord[];
		difficulty: EncounterDifficulty;
		saving: boolean;
		onNameChange: (name: string) => void;
		onSummaryChange: (summary: string) => void;
		onUpdateMonsterCount: (monsterId: number, nextCount: number) => void;
		onUpdateMonsterCustomName: (monsterId: number, customName: string) => void;
		onSaveEncounter: () => void;
		onNewEncounter: () => void;
		onDeleteEncounter: () => void;
		onLoadEncounter: (encounterId: string) => void;
		onLaunchTracker: () => void;
	}

	let {
		encounterId,
		encounterName,
		encounterSummary,
		roster,
		savedEncounters,
		difficulty,
		saving,
		onNameChange,
		onSummaryChange,
		onUpdateMonsterCount,
		onUpdateMonsterCustomName,
		onSaveEncounter,
		onNewEncounter,
		onDeleteEncounter,
		onLoadEncounter,
		onLaunchTracker
	}: Props = $props();
</script>

<Card.Root class="py-4">
	<Card.Header class="px-4 py-0">
		<div class="flex flex-wrap items-center justify-between gap-2">
			<div class="flex items-center gap-2">
				<HugeiconsIcon icon={Sword01Icon} strokeWidth={2} class="size-4 text-primary" />
				<Card.Title class="text-base font-bold">Encounter Roster</Card.Title>
				<Badge variant="secondary">
					{difficulty.total_monsters}
					{difficulty.total_monsters === 1 ? 'Creature' : 'Creatures'}
				</Badge>
				{#if encounterId}
					<Badge variant="outline">Saved</Badge>
				{/if}
			</div>

			<div class="flex flex-wrap items-center gap-1.5">
				{#if savedEncounters.length > 0}
					<Select.Root
						type="single"
						value={encounterId ?? '__unsaved__'}
						onValueChange={(val) => {
							if (val && val !== '__unsaved__') onLoadEncounter(val);
						}}
					>
						<Select.Trigger size="sm" aria-label="Load saved encounter">
							<span class="truncate text-xs">
								{savedEncounters.find((e) => e.id === encounterId)?.name ?? 'Load Encounter...'}
							</span>
						</Select.Trigger>
						<Select.Content class="max-h-64">
							<Select.Group>
								<Select.Item value="__unsaved__" label="Current Draft">Current Draft</Select.Item>
								{#each savedEncounters as enc (enc.id)}
									<Select.Item value={enc.id} label={enc.name}>
										{enc.name} ({enc.difficulty?.total_monsters ?? 0} foes)
									</Select.Item>
								{/each}
							</Select.Group>
						</Select.Content>
					</Select.Root>
				{/if}

				<Button variant="outline" size="xs" onclick={onNewEncounter}>
					<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} data-icon="inline-start" />
					<span>New</span>
				</Button>

				{#if encounterId}
					<Button
						variant="ghost"
						size="icon-xs"
						onclick={onDeleteEncounter}
						aria-label="Delete saved encounter"
						title="Delete saved encounter"
					>
						<HugeiconsIcon icon={Delete02Icon} strokeWidth={2} />
					</Button>
				{/if}
			</div>
		</div>
	</Card.Header>

	<Card.Content class="flex flex-col gap-4 px-4 pt-3 pb-0">
		<!-- Encounter Name & Summary Fields -->
		<Field.FieldGroup class="grid grid-cols-1 gap-3">
			<Field.Field>
				<Field.FieldLabel for="encounter-name-input">Encounter Title</Field.FieldLabel>
				<Input
					id="encounter-name-input"
					type="text"
					placeholder="e.g. Ambush at Blackthorn Bridge"
					value={encounterName}
					oninput={(e) => onNameChange(e.currentTarget.value)}
				/>
			</Field.Field>

			<Field.Field>
				<Field.FieldLabel for="encounter-summary-input">
					Tactical Summary & Terrain Notes
				</Field.FieldLabel>
				<Textarea
					id="encounter-summary-input"
					rows={2}
					placeholder="Objectives, terrain hazards, reinforcements, or treasure notes..."
					value={encounterSummary}
					oninput={(e) => onSummaryChange(e.currentTarget.value)}
				/>
			</Field.Field>
		</Field.FieldGroup>

		<Separator />

		<!-- Monster Roster Line Items -->
		{#if roster.length === 0}
			<Empty.Root class="py-6">
				<Empty.Header>
					<Empty.Media variant="icon">
						<HugeiconsIcon icon={Sword01Icon} strokeWidth={2} />
					</Empty.Media>
					<Empty.Title>No adversaries in roster</Empty.Title>
					<Empty.Description>
						Select creatures from the Bestiary Catalog to calculate encounter score, XP budget, and
						prepare combat tracking.
					</Empty.Description>
				</Empty.Header>
			</Empty.Root>
		{:else}
			<div class="flex flex-col gap-2.5">
				{#each roster as item (item.monster_id)}
					{@const m = item.monster}
					{@const h = m?.header ?? {}}
					{@const crNum = m?.cr_value ?? 0}
					{@const unitXp = m?.xp_value ?? 0}
					{@const lineCr = Math.round((crNum * item.count + Number.EPSILON) * 100) / 100}
					{@const lineXp = unitXp * item.count}
					<div
						class="flex flex-col gap-2 rounded-xl border border-border bg-muted/25 p-3 transition-colors"
					>
						<div class="flex flex-wrap items-start justify-between gap-2">
							<div class="flex min-w-0 flex-1 flex-col gap-0.5">
								<div class="flex flex-wrap items-center gap-1.5">
									{#if m}
										<a
											href={resolve(
												`/compendium?type=monsters&query=${encodeURIComponent(m.name)}&item=${encodeURIComponent(m.name)}`
											)}
											class="truncate text-left text-sm font-bold text-foreground hover:text-primary hover:underline"
										>
											{m.name}
										</a>
									{:else}
										<span class="text-sm font-bold">Monster #{item.monster_id}</span>
									{/if}
									{#if h.cr}
										<Badge variant="secondary" class="font-mono text-[10px]">CR {h.cr}</Badge>
									{/if}
									{#if h.level}
										<Badge variant="outline" class="font-mono text-[10px]">Lv {h.level}</Badge>
									{/if}
								</div>
								<span class="font-mono text-xs text-muted-foreground">
									HP {h.hp ?? '10'} • MP {h.mp ?? '0'} • Init {h.init ?? 'd8'} • Line: {lineCr} CR /
									{lineXp.toLocaleString()} XP
								</span>
							</div>

							<!-- Quantity Stepper + Inspect + Remove -->
							<div class="flex items-center gap-1">
								<Button
									variant="outline"
									size="icon-xs"
									onclick={() => onUpdateMonsterCount(item.monster_id, item.count - 1)}
									aria-label="Decrease count"
								>
									<HugeiconsIcon icon={MinusSignIcon} strokeWidth={2} />
								</Button>
								<span class="w-7 text-center font-mono text-sm font-bold">{item.count}</span>
								<Button
									variant="outline"
									size="icon-xs"
									disabled={item.count >= MAX_MONSTER_COUNT}
									onclick={() => onUpdateMonsterCount(item.monster_id, item.count + 1)}
									aria-label="Increase count"
								>
									<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} />
								</Button>

								{#if m}
									<Button
										variant="ghost"
										size="icon-xs"
										href={resolve(
											`/compendium?type=monsters&query=${encodeURIComponent(m.name)}&item=${encodeURIComponent(m.name)}`
										)}
										aria-label={`View ${m.name} in Compendium`}
										title="View in Compendium"
									>
										<HugeiconsIcon icon={EyeIcon} strokeWidth={2} />
									</Button>
								{/if}

								<Button
									variant="ghost"
									size="icon-xs"
									onclick={() => onUpdateMonsterCount(item.monster_id, 0)}
									aria-label="Remove from encounter"
									title="Remove"
								>
									<HugeiconsIcon icon={Delete02Icon} strokeWidth={2} />
								</Button>
							</div>
						</div>

						<!-- Optional Custom Label -->
						<div class="flex items-center gap-2">
							<Input
								type="text"
								placeholder={`Custom label (default: ${m?.name ?? 'Monster'})`}
								class="h-7 text-xs"
								value={item.custom_name ?? ''}
								aria-label={`Custom label for ${m?.name ?? 'monster'}`}
								oninput={(e) => onUpdateMonsterCustomName(item.monster_id, e.currentTarget.value)}
							/>
						</div>
					</div>
				{/each}
			</div>
		{/if}
	</Card.Content>

	<Card.Footer class="flex flex-wrap items-center justify-between gap-2 px-4 pt-4 pb-0">
		<Button variant="outline" size="sm" disabled={saving} onclick={onSaveEncounter}>
			{#if saving}
				<Spinner data-icon="inline-start" />
			{:else}
				<HugeiconsIcon icon={FloppyDiskIcon} strokeWidth={2} data-icon="inline-start" />
			{/if}
			<span>{encounterId ? 'Save Changes' : 'Save Encounter'}</span>
		</Button>

		<Button variant="default" size="sm" disabled={roster.length === 0} onclick={onLaunchTracker}>
			<HugeiconsIcon icon={PlayIcon} strokeWidth={2} data-icon="inline-start" />
			<span>Launch Combat Tracker</span>
		</Button>
	</Card.Footer>
</Card.Root>
