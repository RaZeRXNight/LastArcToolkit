<script lang="ts">
	import { authState } from '#lib/auth/client.svelte.js';
	import * as Alert from '#lib/components/ui/alert/index.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Empty from '#lib/components/ui/empty/index.js';
	import * as Field from '#lib/components/ui/field/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import * as Select from '#lib/components/ui/select/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import { Skeleton } from '#lib/components/ui/skeleton/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import * as Tabs from '#lib/components/ui/tabs/index.js';
	import { Textarea } from '#lib/components/ui/textarea/index.js';
	import { Toggle } from '#lib/components/ui/toggle/index.js';
	import { fetchBooks } from '#lib/encounters/calculator.js';
	import type { BookSource } from '#lib/encounters/types.js';
	import { cn } from '#lib/utils.js';
	import { goto, replaceState } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import {
		AlertCircleIcon,
		BookOpen01Icon,
		CheckmarkCircle02Icon,
		Delete02Icon,
		FloppyDiskIcon,
		Globe02Icon,
		Login01Icon,
		PlayIcon,
		PlusSignIcon,
		Settings02Icon,
		Sword01Icon,
		UserGroupIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { onMount } from 'svelte';
	import {
		attachOrCreateCampaignEncounterApi,
		createCampaignApi,
		createCharacterApi,
		deleteCampaignApi,
		detachCampaignEncounterApi,
		fetchCampaigns,
		fetchUserCharacters,
		removeCampaignCharacterApi,
		updateCampaignApi,
		updateCampaignSourcesApi,
		upsertCampaignCharacterApi,
		type CampaignRecord,
		type CharacterRecord
	} from './types.js';

	let campaigns = $state.raw<CampaignRecord[]>([]);
	let books = $state.raw<BookSource[]>([]);
	let userCharacters = $state.raw<CharacterRecord[]>([]);
	let selectedCampaignId = $state<string | null>(null);
	let detailTab = $state<'characters' | 'encounters' | 'sources'>('characters');

	let loading = $state(true);
	let busy = $state(false);
	let errorMessage = $state<string | null>(null);
	let statusMessage = $state<string | null>(null);

	// Create Campaign Form State
	let showCreateForm = $state(false);
	let newCampaignName = $state('');
	let newCampaignDesc = $state('');
	let newCampaignPublic = $state(true);

	// Edit Campaign State
	let editName = $state('');
	let editDesc = $state('');
	let editPublic = $state(false);

	// New Character Quick Form
	let newCharName = $state('');
	let newCharLevel = $state('1');
	let newCharHp = $state('24');
	let newCharMp = $state('10');
	let newCharInit = $state('+2');
	let selectedExistingCharId = $state('');

	// New Encounter Quick Form
	let newEncounterName = $state('');
	let newEncounterSummary = $state('');

	let selectedCampaign = $derived(
		campaigns.find((c) => c.campaign_id === selectedCampaignId) ?? null
	);

	let isCampaignCreator = $derived(
		Boolean(selectedCampaign && authState.user && selectedCampaign.creator_id === authState.user.id)
	);

	let activePartyStats = $derived.by(() => {
		if (!selectedCampaign) return { count: 0, apl: 1 };
		const active = selectedCampaign.characters.filter((cc) => cc.active && cc.character);
		if (active.length === 0) return { count: 0, apl: 1 };
		const sum = active.reduce((acc, cc) => acc + (cc.character?.level ?? 1), 0);
		return {
			count: active.length,
			apl: Math.round((sum / active.length + Number.EPSILON) * 100) / 100
		};
	});

	function selectCampaign(campaign: CampaignRecord | null) {
		selectedCampaignId = campaign?.campaign_id ?? null;
		if (campaign) {
			editName = campaign.name;
			editDesc = campaign.description ?? '';
			editPublic = campaign.public;
		}
		if (typeof window !== 'undefined') {
			const url = new URL(window.location.href);
			if (campaign) url.searchParams.set('id', campaign.campaign_id);
			else url.searchParams.delete('id');
			const qs = url.searchParams.toString();
			replaceState(resolve(qs ? `/campaigns?${qs}` : '/campaigns'), page.state);
		}
	}

	async function loadAll(preferredCampaignId?: string | null) {
		loading = true;
		errorMessage = null;
		try {
			const [loadedCampaigns, loadedBooks, loadedChars] = await Promise.all([
				fetchCampaigns(true),
				fetchBooks(),
				authState.isAuthenticated ? fetchUserCharacters() : Promise.resolve([])
			]);
			campaigns = loadedCampaigns;
			books = loadedBooks;
			userCharacters = loadedChars;

			const targetId = preferredCampaignId ?? selectedCampaignId;
			const matched =
				loadedCampaigns.find((c) => c.campaign_id === targetId) ?? loadedCampaigns[0] ?? null;
			selectCampaign(matched);
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Failed to load campaigns.';
		} finally {
			loading = false;
		}
	}

	function replaceUpdatedCampaign(updated: CampaignRecord) {
		campaigns = campaigns.map((c) => (c.campaign_id === updated.campaign_id ? updated : c));
		selectCampaign(updated);
	}

	async function handleCreateCampaign(e: SubmitEvent) {
		e.preventDefault();
		if (!authState.isAuthenticated) {
			authState.openSheet('sign-in');
			return;
		}
		busy = true;
		errorMessage = null;
		statusMessage = null;
		try {
			const created = await createCampaignApi({
				name: newCampaignName.trim() || 'Untitled Campaign',
				description: newCampaignDesc.trim(),
				public: newCampaignPublic
			});
			campaigns = [created, ...campaigns];
			selectCampaign(created);
			newCampaignName = '';
			newCampaignDesc = '';
			showCreateForm = false;
			statusMessage = `Created campaign "${created.name}".`;
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Unable to create campaign.';
		} finally {
			busy = false;
		}
	}

	async function handleSaveCampaignSettings(e: SubmitEvent) {
		e.preventDefault();
		if (!selectedCampaign) return;
		busy = true;
		errorMessage = null;
		statusMessage = null;
		try {
			const updated = await updateCampaignApi(selectedCampaign.campaign_id, {
				name: editName.trim() || 'Untitled Campaign',
				description: editDesc.trim(),
				public: editPublic
			});
			replaceUpdatedCampaign(updated);
			statusMessage = 'Campaign settings updated.';
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Unable to update campaign.';
		} finally {
			busy = false;
		}
	}

	async function handleDeleteCampaign() {
		if (!selectedCampaign) return;
		busy = true;
		errorMessage = null;
		statusMessage = null;
		try {
			const deletedId = selectedCampaign.campaign_id;
			await deleteCampaignApi(deletedId);
			const remaining = campaigns.filter((c) => c.campaign_id !== deletedId);
			campaigns = remaining;
			selectCampaign(remaining[0] ?? null);
			statusMessage = 'Campaign deleted.';
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Unable to delete campaign.';
		} finally {
			busy = false;
		}
	}

	async function handleToggleBookSource(bookId: string, nextEnabled: boolean) {
		if (!selectedCampaign) return;
		busy = true;
		errorMessage = null;
		try {
			const existingMap: Record<string, boolean> = {};
			for (const b of books) {
				existingMap[b.uuid] = true;
			}
			for (const s of selectedCampaign.sources) {
				existingMap[s.book_id] = s.enabled;
			}
			existingMap[bookId] = nextEnabled;

			const payload = Object.entries(existingMap).map(([id, enabled]) => ({
				book_id: id,
				enabled
			}));
			const updated = await updateCampaignSourcesApi(selectedCampaign.campaign_id, payload);
			replaceUpdatedCampaign(updated);
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Failed to update source books.';
		} finally {
			busy = false;
		}
	}

	async function handleCreateAndAssignCharacter(e: SubmitEvent) {
		e.preventDefault();
		if (!selectedCampaign) return;
		if (!authState.isAuthenticated) {
			authState.openSheet('sign-in');
			return;
		}
		const cleanName = newCharName.trim();
		if (!cleanName) return;

		busy = true;
		errorMessage = null;
		try {
			const createdChar = await createCharacterApi({
				name: cleanName,
				level: Math.max(1, Number.parseInt(newCharLevel, 10) || 1),
				max_hp: Math.max(1, Number.parseInt(newCharHp, 10) || 24),
				max_mp: Math.max(0, Number.parseInt(newCharMp, 10) || 10),
				init_bonus: newCharInit.trim() || '+0'
			});
			userCharacters = [...userCharacters, createdChar];
			const updated = await upsertCampaignCharacterApi(
				selectedCampaign.campaign_id,
				createdChar.id,
				true
			);
			replaceUpdatedCampaign(updated);
			newCharName = '';
			statusMessage = `Added ${createdChar.name} to the campaign roster.`;
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Failed to create character.';
		} finally {
			busy = false;
		}
	}

	async function handleAssignExistingCharacter() {
		if (!selectedCampaign || !selectedExistingCharId) return;
		busy = true;
		errorMessage = null;
		try {
			const updated = await upsertCampaignCharacterApi(
				selectedCampaign.campaign_id,
				selectedExistingCharId,
				true
			);
			replaceUpdatedCampaign(updated);
			selectedExistingCharId = '';
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Failed to assign character.';
		} finally {
			busy = false;
		}
	}

	async function handleToggleCharacterActive(characterId: string, active: boolean) {
		if (!selectedCampaign) return;
		busy = true;
		errorMessage = null;
		try {
			const updated = await upsertCampaignCharacterApi(
				selectedCampaign.campaign_id,
				characterId,
				active
			);
			replaceUpdatedCampaign(updated);
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Failed to update character status.';
		} finally {
			busy = false;
		}
	}

	async function handleRemoveCampaignCharacter(characterId: string) {
		if (!selectedCampaign) return;
		busy = true;
		errorMessage = null;
		try {
			const updated = await removeCampaignCharacterApi(selectedCampaign.campaign_id, characterId);
			replaceUpdatedCampaign(updated);
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Failed to remove character.';
		} finally {
			busy = false;
		}
	}

	async function handleCreateCampaignEncounter(e: SubmitEvent) {
		e.preventDefault();
		if (!selectedCampaign) return;
		busy = true;
		errorMessage = null;
		try {
			const updated = await attachOrCreateCampaignEncounterApi(selectedCampaign.campaign_id, {
				name: newEncounterName.trim() || 'Untitled Campaign Encounter',
				summary: newEncounterSummary.trim()
			});
			replaceUpdatedCampaign(updated);
			newEncounterName = '';
			newEncounterSummary = '';
			statusMessage = 'Created new campaign encounter.';
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Failed to create encounter.';
		} finally {
			busy = false;
		}
	}

	async function handleDetachEncounter(encounterId: string) {
		if (!selectedCampaign) return;
		busy = true;
		errorMessage = null;
		try {
			const updated = await detachCampaignEncounterApi(selectedCampaign.campaign_id, encounterId);
			replaceUpdatedCampaign(updated);
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Failed to detach encounter.';
		} finally {
			busy = false;
		}
	}

	onMount(() => {
		const params = new URLSearchParams(window.location.search);
		const initialId = params.get('id');
		void loadAll(initialId);
	});
</script>

<svelte:head>
	<title>Campaigns — Last Arc Toolkit</title>
</svelte:head>

<main class="mx-auto flex max-w-7xl flex-col gap-6 px-4 py-6 sm:px-6">
	<!-- Top Banner -->
	<div class="flex flex-wrap items-center justify-between gap-4">
		<div class="flex flex-col gap-1">
			<div class="flex flex-wrap items-center gap-2">
				<h1 class="text-2xl font-bold tracking-tight">Campaigns & Party Rosters</h1>
				<Badge variant="secondary">Campaign Manager</Badge>
			</div>
			<p class="text-sm text-muted-foreground">
				Organize campaigns, enable rulebook sources, manage active player characters, and launch
				linked encounters.
			</p>
		</div>

		<div class="flex flex-wrap items-center gap-2">
			{#if !authState.isAuthenticated}
				<Button variant="outline" size="sm" onclick={() => authState.openSheet('sign-in')}>
					<HugeiconsIcon icon={Login01Icon} strokeWidth={2} data-icon="inline-start" />
					<span>Sign In to Create Campaigns</span>
				</Button>
			{:else}
				<Button variant="default" size="sm" onclick={() => (showCreateForm = !showCreateForm)}>
					<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} data-icon="inline-start" />
					<span>New Campaign</span>
				</Button>
			{/if}
		</div>
	</div>

	{#if errorMessage}
		<Alert.Root variant="destructive">
			<HugeiconsIcon icon={AlertCircleIcon} strokeWidth={2} />
			<Alert.Title>Campaign Error</Alert.Title>
			<Alert.Description>{errorMessage}</Alert.Description>
		</Alert.Root>
	{/if}

	{#if statusMessage}
		<Alert.Root>
			<HugeiconsIcon icon={CheckmarkCircle02Icon} strokeWidth={2} />
			<Alert.Title>{statusMessage}</Alert.Title>
		</Alert.Root>
	{/if}

	<!-- Expandable Create Campaign Card -->
	{#if showCreateForm}
		<Card.Root class="py-4">
			<Card.Header class="px-4 py-0">
				<Card.Title class="text-base font-bold">Create New Campaign</Card.Title>
				<Card.Description>
					All imported rulebook sources will be enabled by default and can be customized anytime.
				</Card.Description>
			</Card.Header>
			<Card.Content class="px-4 pt-3 pb-0">
				<form onsubmit={handleCreateCampaign} class="flex flex-col gap-4">
					<Field.FieldGroup class="grid grid-cols-1 gap-4 sm:grid-cols-2">
						<Field.Field>
							<Field.FieldLabel for="new-campaign-name">Campaign Name</Field.FieldLabel>
							<Input
								id="new-campaign-name"
								type="text"
								placeholder="e.g. Chronicles of Ivalice"
								required
								bind:value={newCampaignName}
							/>
						</Field.Field>

						<Field.Field>
							<Field.FieldLabel for="new-campaign-visibility">Visibility</Field.FieldLabel>
							<div class="flex items-center gap-2 pt-1">
								<Toggle
									id="new-campaign-visibility"
									variant="outline"
									pressed={newCampaignPublic}
									onPressedChange={(v) => (newCampaignPublic = v)}
								>
									<HugeiconsIcon icon={Globe02Icon} strokeWidth={2} />
									<span>{newCampaignPublic ? 'Public Campaign' : 'Private Campaign'}</span>
								</Toggle>
							</div>
						</Field.Field>

						<Field.Field class="sm:col-span-2">
							<Field.FieldLabel for="new-campaign-desc">Description</Field.FieldLabel>
							<Textarea
								id="new-campaign-desc"
								rows={2}
								placeholder="Setting overview, house rules, or session notes..."
								bind:value={newCampaignDesc}
							/>
						</Field.Field>
					</Field.FieldGroup>

					<div class="flex justify-end gap-2">
						<Button
							type="button"
							variant="ghost"
							size="sm"
							onclick={() => (showCreateForm = false)}
						>
							Cancel
						</Button>
						<Button type="submit" size="sm" disabled={busy}>
							{#if busy}
								<Spinner data-icon="inline-start" />
							{/if}
							<span>Create Campaign</span>
						</Button>
					</div>
				</form>
			</Card.Content>
		</Card.Root>
	{/if}

	<!-- Main Two-Column Layout: Campaign List + Selected Campaign Workspace -->
	<div class="grid grid-cols-1 items-start gap-6 lg:grid-cols-12">
		<!-- Left Column: Campaign Directory (4 cols) -->
		<section class="flex flex-col gap-3 lg:col-span-4" aria-label="Campaign Directory">
			<Card.Root class="py-4">
				<Card.Header class="px-4 py-0">
					<div class="flex items-center justify-between gap-2">
						<Card.Title class="text-base font-bold">Campaigns</Card.Title>
						<Badge variant="secondary">{campaigns.length}</Badge>
					</div>
				</Card.Header>
				<Card.Content class="flex flex-col gap-2 px-4 pt-3 pb-0">
					{#if loading}
						{#each [1, 2, 3] as idx (idx)}
							<Skeleton class="h-18 w-full rounded-xl" />
						{/each}
					{:else if campaigns.length === 0}
						<Empty.Root class="py-6">
							<Empty.Header>
								<Empty.Media variant="icon">
									<HugeiconsIcon icon={BookOpen01Icon} strokeWidth={2} />
								</Empty.Media>
								<Empty.Title>No campaigns yet</Empty.Title>
								<Empty.Description>
									Create your first campaign to track party characters, sources, and encounters.
								</Empty.Description>
							</Empty.Header>
						</Empty.Root>
					{:else}
						{#each campaigns as camp (camp.campaign_id)}
							{@const isSelected = camp.campaign_id === selectedCampaignId}
							<button
								type="button"
								onclick={() => selectCampaign(camp)}
								class={cn(
									'flex w-full flex-col gap-1.5 rounded-xl border p-3 text-left transition-colors',
									isSelected
										? 'border-primary bg-primary/10'
										: 'border-border bg-muted/20 hover:bg-muted/50'
								)}
							>
								<div class="flex items-center justify-between gap-2">
									<span class="truncate text-sm font-bold text-foreground">{camp.name}</span>
									<Badge variant={camp.public ? 'secondary' : 'outline'} class="text-[10px]">
										{camp.public ? 'Public' : 'Private'}
									</Badge>
								</div>
								{#if camp.description}
									<p class="line-clamp-2 text-xs text-muted-foreground">{camp.description}</p>
								{/if}
								<div class="flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
									<span>{camp.characters.length} characters</span>
									<span>•</span>
									<span>{camp.encounters.length} encounters</span>
									{#if camp.creator_name}
										<span>•</span>
										<span>by {camp.creator_name}</span>
									{/if}
								</div>
							</button>
						{/each}
					{/if}
				</Card.Content>
			</Card.Root>
		</section>

		<!-- Right Column: Selected Campaign Workspace (8 cols) -->
		<section class="flex flex-col gap-4 lg:col-span-8" aria-label="Campaign Workspace">
			{#if !selectedCampaign}
				<Card.Root class="py-12">
					<Empty.Root>
						<Empty.Header>
							<Empty.Media variant="icon">
								<HugeiconsIcon icon={UserGroupIcon} strokeWidth={2} />
							</Empty.Media>
							<Empty.Title>Select or create a campaign</Empty.Title>
							<Empty.Description>
								Choose a campaign from the directory or sign in to create a new campaign.
							</Empty.Description>
						</Empty.Header>
					</Empty.Root>
				</Card.Root>
			{:else}
				<Card.Root class="py-4">
					<Card.Header class="px-4 py-0">
						<div class="flex flex-wrap items-start justify-between gap-3">
							<div class="flex flex-col gap-1">
								<div class="flex flex-wrap items-center gap-2">
									<Card.Title class="text-xl font-bold">{selectedCampaign.name}</Card.Title>
									<Badge variant={selectedCampaign.public ? 'secondary' : 'outline'}>
										{selectedCampaign.public ? 'Public' : 'Private'}
									</Badge>
									<Badge variant="default">
										Active Party: {activePartyStats.count} (APL {activePartyStats.apl})
									</Badge>
								</div>
								{#if selectedCampaign.description}
									<Card.Description>{selectedCampaign.description}</Card.Description>
								{/if}
							</div>

							<Button
								variant="default"
								size="sm"
								onclick={() =>
									void goto(
										resolve(
											`/encounters?campaign_id=${encodeURIComponent(selectedCampaign.campaign_id)}`
										)
									)}
							>
								<HugeiconsIcon icon={Sword01Icon} strokeWidth={2} data-icon="inline-start" />
								<span>Open in Encounter Builder</span>
							</Button>
						</div>
					</Card.Header>

					<Card.Content class="flex flex-col gap-4 px-4 pt-4 pb-0">
						<Tabs.Root
							value={detailTab}
							onValueChange={(v) => {
								if (v === 'characters' || v === 'encounters' || v === 'sources') {
									detailTab = v;
								}
							}}
						>
							<Tabs.List class="grid w-full grid-cols-3">
								<Tabs.Trigger value="characters" class="gap-1.5">
									<HugeiconsIcon icon={UserGroupIcon} strokeWidth={2} class="size-4" />
									<span>Characters ({selectedCampaign.characters.length})</span>
								</Tabs.Trigger>
								<Tabs.Trigger value="encounters" class="gap-1.5">
									<HugeiconsIcon icon={Sword01Icon} strokeWidth={2} class="size-4" />
									<span>Encounters ({selectedCampaign.encounters.length})</span>
								</Tabs.Trigger>
								<Tabs.Trigger value="sources" class="gap-1.5">
									<HugeiconsIcon icon={Settings02Icon} strokeWidth={2} class="size-4" />
									<span>Sources &amp; Settings</span>
								</Tabs.Trigger>
							</Tabs.List>

							<!-- TAB 1: Campaign Characters -->
							<Tabs.Content value="characters" class="mt-4 flex flex-col gap-4">
								{#if selectedCampaign.characters.length === 0}
									<Empty.Root class="py-6">
										<Empty.Header>
											<Empty.Media variant="icon">
												<HugeiconsIcon icon={UserGroupIcon} strokeWidth={2} />
											</Empty.Media>
											<Empty.Title>No characters in this campaign</Empty.Title>
											<Empty.Description>
												Add player characters below so the Encounter Builder automatically
												calculates party APL and populates combat initiative.
											</Empty.Description>
										</Empty.Header>
									</Empty.Root>
								{:else}
									<div class="flex flex-col gap-2">
										{#each selectedCampaign.characters as cc (cc.character_id)}
											{@const ch = cc.character}
											<div
												class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-border bg-muted/25 p-3"
											>
												<div class="flex flex-col gap-0.5">
													<div class="flex items-center gap-2">
														<span class="font-bold">{ch?.name ?? 'Character'}</span>
														<Badge variant="secondary" class="font-mono text-xs">
															Lv {ch?.level ?? 1}
														</Badge>
														<Badge variant={cc.active ? 'default' : 'outline'} class="text-[10px]">
															{cc.active ? 'Active in Party' : 'Inactive'}
														</Badge>
													</div>
													<span class="font-mono text-xs text-muted-foreground">
														HP {ch?.max_hp ?? 24} • MP {ch?.max_mp ?? 10} • Init {ch?.init_bonus ??
															'+0'}
													</span>
												</div>

												{#if authState.isAuthenticated}
													<div class="flex items-center gap-1.5">
														<Button
															variant="outline"
															size="xs"
															disabled={busy}
															onclick={() =>
																void handleToggleCharacterActive(cc.character_id, !cc.active)}
														>
															{cc.active ? 'Set Inactive' : 'Set Active'}
														</Button>
														<Button
															variant="ghost"
															size="icon-xs"
															disabled={busy}
															onclick={() => void handleRemoveCampaignCharacter(cc.character_id)}
															aria-label="Remove character from campaign"
														>
															<HugeiconsIcon icon={Delete02Icon} strokeWidth={2} />
														</Button>
													</div>
												{/if}
											</div>
										{/each}
									</div>
								{/if}

								{#if authState.isAuthenticated}
									<Separator />
									<!-- Assign Existing Character if any -->
									{#if userCharacters.length > 0}
										<div class="flex flex-wrap items-end gap-2">
											<Field.Field class="flex-1">
												<Field.FieldLabel for="assign-existing-char">
													Assign Existing Character
												</Field.FieldLabel>
												<Select.Root
													type="single"
													value={selectedExistingCharId}
													onValueChange={(v) => (selectedExistingCharId = v ?? '')}
												>
													<Select.Trigger
														id="assign-existing-char"
														class="w-full"
														aria-label="Select existing character"
													>
														<span>
															{userCharacters.find((c) => c.id === selectedExistingCharId)?.name ??
																'Choose from your characters...'}
														</span>
													</Select.Trigger>
													<Select.Content>
														<Select.Group>
															{#each userCharacters as uc (uc.id)}
																<Select.Item value={uc.id} label={`${uc.name} (Lv ${uc.level})`}>
																	{uc.name} (Lv {uc.level})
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
												onclick={() => void handleAssignExistingCharacter()}
											>
												Assign to Campaign
											</Button>
										</div>
									{/if}

									<!-- Create & Assign New Character Form -->
									<form onsubmit={handleCreateAndAssignCharacter} class="flex flex-col gap-3">
										<h3 class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
											Create &amp; Add New Party Character
										</h3>
										<Field.FieldGroup class="grid grid-cols-2 gap-3 sm:grid-cols-6">
											<Field.Field class="col-span-2">
												<Field.FieldLabel for="new-char-name">Name</Field.FieldLabel>
												<Input
													id="new-char-name"
													type="text"
													placeholder="Character name"
													required
													bind:value={newCharName}
												/>
											</Field.Field>
											<Field.Field>
												<Field.FieldLabel for="new-char-level">Level</Field.FieldLabel>
												<Input
													id="new-char-level"
													type="number"
													min="1"
													max="25"
													class="font-mono"
													bind:value={newCharLevel}
												/>
											</Field.Field>
											<Field.Field>
												<Field.FieldLabel for="new-char-hp">Max HP</Field.FieldLabel>
												<Input
													id="new-char-hp"
													type="number"
													min="1"
													class="font-mono"
													bind:value={newCharHp}
												/>
											</Field.Field>
											<Field.Field>
												<Field.FieldLabel for="new-char-mp">Max MP</Field.FieldLabel>
												<Input
													id="new-char-mp"
													type="number"
													min="0"
													class="font-mono"
													bind:value={newCharMp}
												/>
											</Field.Field>
											<Field.Field>
												<Field.FieldLabel for="new-char-init">Init Mod</Field.FieldLabel>
												<Input
													id="new-char-init"
													type="text"
													placeholder="+2"
													class="font-mono"
													bind:value={newCharInit}
												/>
											</Field.Field>
										</Field.FieldGroup>
										<div class="flex justify-end">
											<Button type="submit" size="sm" disabled={busy}>
												<HugeiconsIcon
													icon={PlusSignIcon}
													strokeWidth={2}
													data-icon="inline-start"
												/>
												<span>Create &amp; Add Character</span>
											</Button>
										</div>
									</form>
								{/if}
							</Tabs.Content>

							<!-- TAB 2: Campaign Encounters -->
							<Tabs.Content value="encounters" class="mt-4 flex flex-col gap-4">
								{#if selectedCampaign.encounters.length === 0}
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
										{#each selectedCampaign.encounters as ce (ce.encounter_id)}
											<div
												class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-border bg-muted/25 p-3"
											>
												<div class="flex flex-col gap-0.5">
													<div class="flex items-center gap-2">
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
														onclick={() =>
															void goto(
																resolve(
																	`/encounters?id=${encodeURIComponent(ce.encounter_id)}&campaign_id=${encodeURIComponent(selectedCampaign!.campaign_id)}`
																)
															)}
													>
														<HugeiconsIcon
															icon={Sword01Icon}
															strokeWidth={2}
															data-icon="inline-start"
														/>
														<span>Builder</span>
													</Button>
													<Button
														variant="default"
														size="xs"
														onclick={() =>
															void goto(
																resolve(
																	`/encounters?id=${encodeURIComponent(ce.encounter_id)}&campaign_id=${encodeURIComponent(selectedCampaign!.campaign_id)}&mode=tracker`
																)
															)}
													>
														<HugeiconsIcon
															icon={PlayIcon}
															strokeWidth={2}
															data-icon="inline-start"
														/>
														<span>Tracker</span>
													</Button>
													{#if isCampaignCreator}
														<Button
															variant="ghost"
															size="icon-xs"
															disabled={busy}
															onclick={() => void handleDetachEncounter(ce.encounter_id)}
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
									<form onsubmit={handleCreateCampaignEncounter} class="flex flex-col gap-3">
										<h3 class="text-xs font-bold tracking-wider text-muted-foreground uppercase">
											Create Campaign Encounter
										</h3>
										<Field.FieldGroup class="grid grid-cols-1 gap-3 sm:grid-cols-2">
											<Field.Field>
												<Field.FieldLabel for="camp-enc-name">Encounter Title</Field.FieldLabel>
												<Input
													id="camp-enc-name"
													type="text"
													placeholder="e.g. Siege of the Sun Gate"
													required
													bind:value={newEncounterName}
												/>
											</Field.Field>
											<Field.Field>
												<Field.FieldLabel for="camp-enc-summary">Summary</Field.FieldLabel>
												<Input
													id="camp-enc-summary"
													type="text"
													placeholder="Optional tactical notes..."
													bind:value={newEncounterSummary}
												/>
											</Field.Field>
										</Field.FieldGroup>
										<div class="flex justify-end">
											<Button type="submit" size="sm" disabled={busy}>
												<HugeiconsIcon
													icon={PlusSignIcon}
													strokeWidth={2}
													data-icon="inline-start"
												/>
												<span>Create Encounter</span>
											</Button>
										</div>
									</form>
								{/if}
							</Tabs.Content>

							<!-- TAB 3: Campaign Sources & Settings -->
							<Tabs.Content value="sources" class="mt-4 flex flex-col gap-6">
								<!-- Book Sources Section -->
								<div class="flex flex-col gap-3">
									<div class="flex items-center justify-between">
										<div>
											<h3 class="text-sm font-bold">Enabled Rulebook Sources</h3>
											<p class="text-xs text-muted-foreground">
												Control which imported PDF source books are active for this campaign.
											</p>
										</div>
									</div>

									{#if books.length === 0}
										<p class="text-xs text-muted-foreground">No source books imported yet.</p>
									{:else}
										<div class="flex flex-col gap-2">
											{#each books as book (book.uuid)}
												{@const sourceEntry = selectedCampaign.sources.find(
													(s) => s.book_id === book.uuid
												)}
												{@const isEnabled = sourceEntry ? sourceEntry.enabled : true}
												<div
													class="flex items-center justify-between gap-2 rounded-xl border border-border bg-muted/20 p-3"
												>
													<div class="flex items-center gap-2">
														<HugeiconsIcon
															icon={BookOpen01Icon}
															strokeWidth={2}
															class="size-4 text-primary"
														/>
														<span class="text-sm font-medium">{book.name}</span>
													</div>
													<Button
														variant={isEnabled ? 'default' : 'outline'}
														size="xs"
														disabled={!isCampaignCreator || busy}
														onclick={() => void handleToggleBookSource(book.uuid, !isEnabled)}
													>
														{isEnabled ? 'Enabled' : 'Disabled'}
													</Button>
												</div>
											{/each}
										</div>
									{/if}
								</div>

								{#if isCampaignCreator}
									<Separator />
									<form onsubmit={handleSaveCampaignSettings} class="flex flex-col gap-4">
										<h3 class="text-sm font-bold">Campaign Settings</h3>
										<Field.FieldGroup class="grid grid-cols-1 gap-3 sm:grid-cols-2">
											<Field.Field>
												<Field.FieldLabel for="edit-campaign-name">Campaign Name</Field.FieldLabel>
												<Input id="edit-campaign-name" type="text" required bind:value={editName} />
											</Field.Field>

											<Field.Field>
												<Field.FieldLabel for="edit-campaign-public">Visibility</Field.FieldLabel>
												<div class="pt-1">
													<Toggle
														id="edit-campaign-public"
														variant="outline"
														pressed={editPublic}
														onPressedChange={(v) => (editPublic = v)}
													>
														<HugeiconsIcon icon={Globe02Icon} strokeWidth={2} />
														<span>{editPublic ? 'Public' : 'Private'}</span>
													</Toggle>
												</div>
											</Field.Field>

											<Field.Field class="sm:col-span-2">
												<Field.FieldLabel for="edit-campaign-desc">Description</Field.FieldLabel>
												<Textarea id="edit-campaign-desc" rows={3} bind:value={editDesc} />
											</Field.Field>
										</Field.FieldGroup>

										<div class="flex items-center justify-between gap-2">
											<Button
												type="button"
												variant="destructive"
												size="sm"
												disabled={busy}
												onclick={() => void handleDeleteCampaign()}
											>
												<HugeiconsIcon
													icon={Delete02Icon}
													strokeWidth={2}
													data-icon="inline-start"
												/>
												<span>Delete Campaign</span>
											</Button>

											<Button type="submit" size="sm" disabled={busy}>
												<HugeiconsIcon
													icon={FloppyDiskIcon}
													strokeWidth={2}
													data-icon="inline-start"
												/>
												<span>Save Campaign</span>
											</Button>
										</div>
									</form>
								{/if}
							</Tabs.Content>
						</Tabs.Root>
					</Card.Content>
				</Card.Root>
			{/if}
		</section>
	</div>
</main>
