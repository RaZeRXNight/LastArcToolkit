<script lang="ts">
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Empty from '#lib/components/ui/empty/index.js';
	import * as Field from '#lib/components/ui/field/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import { Delete02Icon, PlayIcon, PlusSignIcon, Sword01Icon } from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import type { CampaignRecord } from '../types.js';

	interface Props {
		campaign: CampaignRecord;
		isCampaignCreator: boolean;
		busy: boolean;
		onOpenEncounter: (encounterId: string, mode: 'builder' | 'tracker') => void;
		onDetachEncounter: (encounterId: string) => void;
		onCreateEncounter: (data: { name: string; summary: string }) => Promise<boolean> | boolean;
	}

	let {
		campaign,
		isCampaignCreator,
		busy,
		onOpenEncounter,
		onDetachEncounter,
		onCreateEncounter
	}: Props = $props();

	const uid = $props.id();

	let newEncounterName = $state('');
	let newEncounterSummary = $state('');

	async function submitNewEncounter(e: SubmitEvent) {
		e.preventDefault();
		const clean = newEncounterName.trim();
		if (!clean) return;
		const ok = await onCreateEncounter({
			name: clean,
			summary: newEncounterSummary.trim()
		});
		if (ok) {
			newEncounterName = '';
			newEncounterSummary = '';
		}
	}
</script>

<div class="flex flex-col gap-4">
	{#if campaign.encounters.length === 0}
		<Empty.Root class="py-6">
			<Empty.Header>
				<Empty.Media variant="icon">
					<HugeiconsIcon icon={Sword01Icon} strokeWidth={2} />
				</Empty.Media>
				<Empty.Title>No encounters linked</Empty.Title>
				<Empty.Description>
					Create an encounter below or build one in the Encounter Architect.
				</Empty.Description>
			</Empty.Header>
		</Empty.Root>
	{:else}
		<div class="flex flex-col gap-2">
			{#each campaign.encounters as ce (ce.encounter_id)}
				<div
					class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-border bg-muted/25 p-3"
				>
					<div class="flex flex-col gap-0.5">
						<div class="flex flex-wrap items-center gap-2">
							<span class="font-bold">{ce.name ?? 'Encounter'}</span>
							<Badge variant="secondary" class="text-[10px] capitalize">
								{ce.status}
							</Badge>
							<Badge variant="outline" class="font-mono text-[10px]">
								{ce.total_monsters} foes
							</Badge>
						</div>
						{#if ce.summary}
							<p class="text-xs text-muted-foreground">{ce.summary}</p>
						{/if}
					</div>

					<div class="flex flex-wrap items-center gap-1.5">
						<Button
							variant="outline"
							size="xs"
							onclick={() => onOpenEncounter(ce.encounter_id, 'builder')}
						>
							<HugeiconsIcon icon={Sword01Icon} strokeWidth={2} data-icon="inline-start" />
							<span>Builder</span>
						</Button>
						<Button
							variant="default"
							size="xs"
							onclick={() => onOpenEncounter(ce.encounter_id, 'tracker')}
						>
							<HugeiconsIcon icon={PlayIcon} strokeWidth={2} data-icon="inline-start" />
							<span>Tracker</span>
						</Button>
						{#if isCampaignCreator}
							<Button
								variant="ghost"
								size="icon-xs"
								disabled={busy}
								onclick={() => onDetachEncounter(ce.encounter_id)}
								aria-label="Detach encounter"
							>
								<HugeiconsIcon icon={Delete02Icon} strokeWidth={2} />
							</Button>
						{/if}
					</div>
				</div>
			{/each}
		</div>
	{/if}

	{#if isCampaignCreator}
		<Separator />
		<form onsubmit={submitNewEncounter} class="flex flex-col gap-3">
			<h3 class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
				Create Campaign Encounter
			</h3>
			<Field.FieldGroup class="grid grid-cols-1 gap-3 sm:grid-cols-2">
				<Field.Field>
					<Field.FieldLabel for={`${uid}-camp-enc-name`}>Encounter Title</Field.FieldLabel>
					<Input
						id={`${uid}-camp-enc-name`}
						type="text"
						placeholder="e.g. Siege of the Sun Gate"
						required
						bind:value={newEncounterName}
					/>
				</Field.Field>
				<Field.Field>
					<Field.FieldLabel for={`${uid}-camp-enc-summary`}>Summary</Field.FieldLabel>
					<Input
						id={`${uid}-camp-enc-summary`}
						type="text"
						placeholder="Optional tactical notes..."
						bind:value={newEncounterSummary}
					/>
				</Field.Field>
			</Field.FieldGroup>
			<div class="flex justify-end">
				<Button type="submit" size="sm" disabled={busy}>
					<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} data-icon="inline-start" />
					<span>Create Encounter</span>
				</Button>
			</div>
		</form>
	{/if}
</div>
