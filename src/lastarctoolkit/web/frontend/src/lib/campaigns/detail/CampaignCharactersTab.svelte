<script lang="ts">
	import { authState } from '#lib/auth/client.svelte.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Empty from '#lib/components/ui/empty/index.js';
	import * as Field from '#lib/components/ui/field/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import * as Select from '#lib/components/ui/select/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import { resolve } from '$app/paths';
	import {
		CrownIcon,
		Delete02Icon,
		EyeIcon,
		PlusSignIcon,
		Settings02Icon,
		SparklesIcon,
		UserGroupIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import type { CampaignRecord, CharacterRecord } from '../types.js';

	interface Props {
		campaign: CampaignRecord;
		userCharacters: CharacterRecord[];
		isCampaignCreator: boolean;
		busy: boolean;
		onToggleCharacterActive: (characterId: string, active: boolean) => void;
		onRemoveCharacter: (characterId: string) => void;
		onAssignExistingCharacter: (characterId: string) => void;
		onCreateAndAssignCharacter: (data: {
			name: string;
			level: number;
			max_hp: number;
			max_mp: number;
			init_bonus: string;
		}) => Promise<boolean> | boolean;
	}

	let {
		campaign,
		userCharacters,
		isCampaignCreator,
		busy,
		onToggleCharacterActive,
		onRemoveCharacter,
		onAssignExistingCharacter,
		onCreateAndAssignCharacter
	}: Props = $props();

	const uid = $props.id();

	let selectedExistingCharId = $state('');
	let newCharName = $state('');
	let newCharLevel = $state('1');
	let newCharHp = $state('24');
	let newCharMp = $state('10');
	let newCharInit = $state('d8');

	async function submitNewCharacter(e: SubmitEvent) {
		e.preventDefault();
		const cleanName = newCharName.trim();
		if (!cleanName) return;
		const parsedMp = Number.parseInt(newCharMp, 10);
		const ok = await onCreateAndAssignCharacter({
			name: cleanName,
			level: Math.max(1, Number.parseInt(newCharLevel, 10) || 1),
			max_hp: Math.max(1, Number.parseInt(newCharHp, 10) || 24),
			max_mp: Math.max(0, Number.isNaN(parsedMp) ? 10 : parsedMp),
			init_bonus: newCharInit.trim() || 'd8'
		});
		if (ok) {
			newCharName = '';
		}
	}
</script>

<div class="flex flex-col gap-4">
	<!-- Action Bar to Launch Character Builder for Campaign -->
	<div
		class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-border/70 bg-muted/20 px-3.5 py-2.5"
	>
		<div class="flex flex-col">
			<span class="text-xs font-bold text-foreground">Campaign Character Roster</span>
			<span class="text-xs text-muted-foreground">
				Build a complete hero using this campaign’s enabled sourcebooks or assign an existing
				character.
			</span>
		</div>
		<div class="flex flex-wrap items-center gap-2">
			<Button
				variant="outline"
				size="xs"
				href={resolve(`/characters?campaign_id=${encodeURIComponent(campaign.campaign_id)}`)}
			>
				<span>View in Characters</span>
			</Button>
			{#if authState.isAuthenticated}
				<Button
					variant="default"
					size="xs"
					href={resolve(
						`/characters/builder?campaign_id=${encodeURIComponent(campaign.campaign_id)}`
					)}
				>
					<HugeiconsIcon icon={SparklesIcon} strokeWidth={2} data-icon="inline-start" />
					<span>Build Character</span>
				</Button>
			{/if}
		</div>
	</div>

	{#if campaign.characters.length === 0}
		<Empty.Root class="py-6">
			<Empty.Header>
				<Empty.Media variant="icon">
					<HugeiconsIcon icon={UserGroupIcon} strokeWidth={2} />
				</Empty.Media>
				<Empty.Title>No characters in this campaign</Empty.Title>
				<Empty.Description>
					Build a new character in the Character Builder or assign one below so the Encounter
					Builder automatically calculates party APL and populates combat initiative.
				</Empty.Description>
			</Empty.Header>
		</Empty.Root>
	{:else}
		<div class="flex flex-col gap-2.5">
			{#each campaign.characters as cc (cc.character_id)}
				{@const ch = cc.character}
				{@const comp = ch?.computed}
				<div
					class="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-muted/25 p-3"
				>
					<div class="flex min-w-0 flex-1 flex-col gap-1">
						<div class="flex flex-wrap items-center gap-2">
							<a
								href={resolve(`/characters/sheet?id=${encodeURIComponent(cc.character_id)}`)}
								class="font-bold text-foreground hover:underline"
							>
								{ch?.name ?? 'Character'}
							</a>
							<Badge variant="secondary" class="font-mono text-xs">
								Lv {ch?.level ?? 1}
							</Badge>
							{#if ch?.race_name}
								<Badge variant="outline" class="text-[11px]">{ch.race_name}</Badge>
							{/if}
							{#if ch?.class_name}
								<Badge variant="outline" class="text-[11px]">
									<HugeiconsIcon icon={CrownIcon} strokeWidth={2} data-icon="inline-start" />
									{ch.class_name}
								</Badge>
							{/if}
							<Badge variant={cc.active ? 'default' : 'outline'} class="text-[10px]">
								{cc.active ? 'Active in Party' : 'Inactive'}
							</Badge>
						</div>
						<div class="flex flex-wrap items-center gap-2 font-mono text-xs text-muted-foreground">
							<span>HP {ch?.max_hp ?? comp?.stats.max_hp ?? 24}</span>
							<span>•</span>
							<span>MP {ch?.max_mp ?? comp?.stats.max_mp ?? 10}</span>
							<span>•</span>
							<span>Init {ch?.init_bonus ?? comp?.stats.init_die ?? 'd8'}</span>
							{#if comp?.stats?.defences}
								<span>•</span>
								<span>
									Ref {comp.stats.defences.ref} / Fort {comp.stats.defences.fort} / Will {comp.stats
										.defences.will}
								</span>
							{/if}
						</div>
					</div>

					<div class="flex flex-wrap items-center gap-1.5">
						<Button
							variant="secondary"
							size="xs"
							href={resolve(`/characters/sheet?id=${encodeURIComponent(cc.character_id)}`)}
						>
							<HugeiconsIcon icon={EyeIcon} strokeWidth={2} data-icon="inline-start" />
							<span>Sheet</span>
						</Button>

						{#if authState.isAuthenticated && cc.user_id === authState.user?.id}
							<Button
								variant="outline"
								size="xs"
								href={resolve(
									`/characters/builder?id=${encodeURIComponent(cc.character_id)}&campaign_id=${encodeURIComponent(campaign.campaign_id)}`
								)}
							>
								<HugeiconsIcon icon={Settings02Icon} strokeWidth={2} data-icon="inline-start" />
								<span>Edit</span>
							</Button>
						{/if}

						{#if authState.isAuthenticated && (isCampaignCreator || cc.user_id === authState.user?.id)}
							<Button
								variant="outline"
								size="xs"
								disabled={busy}
								onclick={() => onToggleCharacterActive(cc.character_id, !cc.active)}
							>
								{cc.active ? 'Set Inactive' : 'Set Active'}
							</Button>
							<Button
								variant="ghost"
								size="icon-xs"
								disabled={busy}
								onclick={() => onRemoveCharacter(cc.character_id)}
								aria-label="Remove character from campaign"
							>
								<HugeiconsIcon icon={Delete02Icon} strokeWidth={2} />
							</Button>
						{/if}
					</div>
				</div>
			{/each}
		</div>
	{/if}

	{#if authState.isAuthenticated}
		<Separator />

		{#if userCharacters.length > 0}
			<div class="flex flex-col gap-2 sm:flex-row sm:items-end">
				<Field.Field class="flex-1">
					<Field.FieldLabel for={`${uid}-assign-existing-char`}>
						Assign Existing Character
					</Field.FieldLabel>
					<Select.Root
						type="single"
						value={selectedExistingCharId}
						onValueChange={(v) => (selectedExistingCharId = v ?? '')}
					>
						<Select.Trigger
							id={`${uid}-assign-existing-char`}
							class="w-full"
							aria-label="Select existing character"
						>
							<span class="truncate">
								{userCharacters.find((c) => c.id === selectedExistingCharId)?.name ??
									'Choose from your characters...'}
							</span>
						</Select.Trigger>
						<Select.Content>
							<Select.Group>
								{#each userCharacters as uc (uc.id)}
									<Select.Item
										value={uc.id}
										label={`${uc.name} (Lv ${uc.level}${uc.class_name ? ` ${uc.class_name}` : ''})`}
									>
										{uc.name} (Lv {uc.level}{uc.class_name ? ` ${uc.class_name}` : ''})
									</Select.Item>
								{/each}
							</Select.Group>
						</Select.Content>
					</Select.Root>
				</Field.Field>
				<Button
					variant="secondary"
					size="sm"
					disabled={!selectedExistingCharId || busy}
					onclick={() => {
						if (!selectedExistingCharId) return;
						onAssignExistingCharacter(selectedExistingCharId);
						selectedExistingCharId = '';
					}}
				>
					Assign to Campaign
				</Button>
			</div>
		{/if}

		<form onsubmit={submitNewCharacter} class="flex flex-col gap-3">
			<h3 class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
				Quick Create &amp; Add Party Character
			</h3>
			<Field.FieldGroup class="grid grid-cols-2 gap-3 sm:grid-cols-6">
				<Field.Field class="col-span-2">
					<Field.FieldLabel for={`${uid}-new-char-name`}>Name</Field.FieldLabel>
					<Input
						id={`${uid}-new-char-name`}
						type="text"
						placeholder="Character name"
						required
						bind:value={newCharName}
					/>
				</Field.Field>
				<Field.Field>
					<Field.FieldLabel for={`${uid}-new-char-level`}>Level</Field.FieldLabel>
					<Input
						id={`${uid}-new-char-level`}
						type="number"
						min="1"
						max="25"
						class="font-mono"
						bind:value={newCharLevel}
					/>
				</Field.Field>
				<Field.Field>
					<Field.FieldLabel for={`${uid}-new-char-hp`}>Max HP</Field.FieldLabel>
					<Input
						id={`${uid}-new-char-hp`}
						type="number"
						min="1"
						class="font-mono"
						bind:value={newCharHp}
					/>
				</Field.Field>
				<Field.Field>
					<Field.FieldLabel for={`${uid}-new-char-mp`}>Max MP</Field.FieldLabel>
					<Input
						id={`${uid}-new-char-mp`}
						type="number"
						min="0"
						class="font-mono"
						bind:value={newCharMp}
					/>
				</Field.Field>
				<Field.Field>
					<Field.FieldLabel for={`${uid}-new-char-init`}>Init Die</Field.FieldLabel>
					<Input
						id={`${uid}-new-char-init`}
						type="text"
						placeholder="d8"
						class="font-mono"
						bind:value={newCharInit}
					/>
				</Field.Field>
			</Field.FieldGroup>
			<div class="flex justify-end">
				<Button type="submit" size="sm" disabled={busy}>
					<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} data-icon="inline-start" />
					<span>Create &amp; Add Character</span>
				</Button>
			</div>
		</form>
	{/if}
</div>
