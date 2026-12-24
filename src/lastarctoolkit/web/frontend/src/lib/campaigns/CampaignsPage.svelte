<script lang="ts">
	import { serverStatus } from '#lib/api/status.svelte.js';
	import { authState } from '#lib/auth/client.svelte.js';
	import { characterVault } from '#lib/storage/characterVault.svelte.js';
	import * as Alert from '#lib/components/ui/alert/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Empty from '#lib/components/ui/empty/index.js';
	import * as Field from '#lib/components/ui/field/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import * as Sheet from '#lib/components/ui/sheet/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import { Textarea } from '#lib/components/ui/textarea/index.js';
	import { Toggle } from '#lib/components/ui/toggle/index.js';
	import { fetchBooks } from '#lib/encounters/calculator.js';
	import type { BookSource } from '#lib/encounters/types.js';
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import {
		AlertCircleIcon,
		CheckmarkCircle02Icon,
		CloudOffIcon,
		Globe02Icon,
		HardDriveIcon,
		Login01Icon,
		RefreshIcon,
		UserGroupIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { onMount } from 'svelte';
	import CampaignDetail from './CampaignDetail.svelte';
	import CampaignList from './CampaignList.svelte';
	import CampaignToolbar from './CampaignToolbar.svelte';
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

	let searchQuery = $state('');
	let filterScope = $state<'all' | 'mine' | 'public'>('all');
	let mobileSheetOpen = $state(false);

	let loading = $state(true);
	let busy = $state(false);
	let errorMessage = $state<string | null>(null);
	let statusMessage = $state<string | null>(null);
	let isMounted = true;
	let loadController: AbortController | null = null;

	// Create Campaign Form State
	let showCreateForm = $state(false);
	let newCampaignName = $state('');
	let newCampaignDesc = $state('');
	let newCampaignPublic = $state(true);

	let filteredCampaigns = $derived.by(() => {
		const q = searchQuery.trim().toLowerCase();
		return campaigns.filter((c) => {
			if (filterScope === 'mine') {
				const uid = authState.user?.id;
				if (!uid) return false;
				const isOwner = c.creator_id === uid;
				const isMember = c.characters.some((cc) => cc.user_id === uid);
				if (!isOwner && !isMember) return false;
			} else if (filterScope === 'public') {
				if (!c.public) return false;
			}

			if (q) {
				const haystack = `${c.name} ${c.description ?? ''} ${c.creator_name ?? ''}`.toLowerCase();
				if (!haystack.includes(q)) return false;
			}
			return true;
		});
	});

	let selectedCampaign = $derived(
		campaigns.find((c) => c.campaign_id === selectedCampaignId) ?? null
	);

	let isCampaignCreator = $derived(
		Boolean(selectedCampaign && authState.user && selectedCampaign.creator_id === authState.user.id)
	);

	function selectCampaign(campaign: CampaignRecord | null, openMobileDrawer = false) {
		if (!isMounted) return;
		selectedCampaignId = campaign?.campaign_id ?? null;
		if (openMobileDrawer && campaign && typeof window !== 'undefined' && window.innerWidth < 1024) {
			mobileSheetOpen = true;
		}
		if (typeof window !== 'undefined' && window.location.pathname === resolve('/campaigns')) {
			const url = new URL(window.location.href);
			if (campaign) url.searchParams.set('id', campaign.campaign_id);
			else url.searchParams.delete('id');
			const qs = url.searchParams.toString();
			const target = resolve(qs ? `/campaigns?${qs}` : '/campaigns');
			if (target !== `${window.location.pathname}${window.location.search}`) {
				void goto(target, { replace: true, reset: false });
			}
		}
	}

	async function loadAll(preferredCampaignId?: string | null) {
		loadController?.abort();
		const controller = new AbortController();
		loadController = controller;
		loading = true;
		errorMessage = null;
		try {
			const [loadedCampaigns, loadedBooks, loadedChars] = await Promise.all([
				fetchCampaigns(true, controller.signal),
				fetchBooks(controller.signal),
				authState.isAuthenticated ? fetchUserCharacters(controller.signal) : Promise.resolve([])
			]);
			if (controller.signal.aborted || loadController !== controller || !isMounted) {
				return;
			}
			campaigns = loadedCampaigns;
			books = loadedBooks;
			userCharacters = loadedChars;

			const targetId = preferredCampaignId ?? selectedCampaignId;
			const explicitMatch = preferredCampaignId
				? (loadedCampaigns.find((c) => c.campaign_id === preferredCampaignId) ?? null)
				: null;
			const matched =
				explicitMatch ??
				loadedCampaigns.find((c) => c.campaign_id === targetId) ??
				loadedCampaigns[0] ??
				null;
			selectCampaign(matched, Boolean(explicitMatch));
		} catch (err) {
			if (err instanceof DOMException && err.name === 'AbortError') return;
			if (controller.signal.aborted || loadController !== controller || !isMounted) return;
			errorMessage = err instanceof Error ? err.message : 'Failed to load campaigns.';
		} finally {
			if (loadController === controller && isMounted) {
				loading = false;
			}
		}
	}

	function replaceUpdatedCampaign(updated: CampaignRecord) {
		campaigns = campaigns.map((c) => (c.campaign_id === updated.campaign_id ? updated : c));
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
			selectCampaign(created, true);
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

	async function handleSaveSettings(data: { name: string; description: string; public: boolean }) {
		if (!selectedCampaign) return;
		const targetCampaignId = selectedCampaign.campaign_id;
		busy = true;
		errorMessage = null;
		statusMessage = null;
		try {
			const updated = await updateCampaignApi(targetCampaignId, data);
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
		const deletedId = selectedCampaign.campaign_id;
		busy = true;
		errorMessage = null;
		statusMessage = null;
		try {
			await deleteCampaignApi(deletedId);
			const remaining = campaigns.filter((c) => c.campaign_id !== deletedId);
			campaigns = remaining;
			if (selectedCampaignId === deletedId) {
				mobileSheetOpen = false;
				selectCampaign(remaining[0] ?? null, false);
			}
			statusMessage = 'Campaign deleted.';
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Unable to delete campaign.';
		} finally {
			busy = false;
		}
	}

	async function handleToggleBookSource(bookId: string, nextEnabled: boolean) {
		if (!selectedCampaign) return;
		const targetCampaignId = selectedCampaign.campaign_id;
		const currentSources = selectedCampaign.sources;
		busy = true;
		errorMessage = null;
		try {
			const existingMap: Record<string, boolean> = {};
			for (const b of books) {
				existingMap[b.uuid] = false;
			}
			for (const s of currentSources) {
				existingMap[s.book_id] = s.enabled;
			}
			existingMap[bookId] = nextEnabled;

			const payload = Object.entries(existingMap).map(([id, enabled]) => ({
				book_id: id,
				enabled
			}));
			const updated = await updateCampaignSourcesApi(targetCampaignId, payload);
			replaceUpdatedCampaign(updated);
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Failed to update source books.';
		} finally {
			busy = false;
		}
	}

	let pendingUnassignedCharacter = $state<{
		campaignId: string;
		character: CharacterRecord;
		signature: string;
	} | null>(null);

	async function retryPendingCharacterAssignment(): Promise<boolean> {
		if (!pendingUnassignedCharacter) return false;
		const { campaignId, character } = pendingUnassignedCharacter;
		busy = true;
		errorMessage = null;
		try {
			const updated = await upsertCampaignCharacterApi(campaignId, character.id, true);
			pendingUnassignedCharacter = null;
			replaceUpdatedCampaign(updated);
			statusMessage = `Added ${character.name} to the campaign roster.`;
			return true;
		} catch (err) {
			const reason = err instanceof Error ? err.message : 'Failed to assign character.';
			errorMessage = `Character "${character.name}" was saved, but could not be assigned to the campaign: ${reason}`;
			return false;
		} finally {
			busy = false;
		}
	}

	async function handleCreateAndAssignCharacter(data: {
		name: string;
		level: number;
		max_hp: number;
		max_mp: number;
		init_bonus: string;
	}): Promise<boolean> {
		if (!selectedCampaign) return false;
		if (!authState.isAuthenticated) {
			authState.openSheet('sign-in');
			return false;
		}
		const targetCampaignId = selectedCampaign.campaign_id;
		const signature = JSON.stringify({
			name: data.name,
			level: data.level,
			max_hp: data.max_hp,
			max_mp: data.max_mp,
			init_bonus: data.init_bonus
		});

		if (
			pendingUnassignedCharacter &&
			pendingUnassignedCharacter.campaignId === targetCampaignId &&
			pendingUnassignedCharacter.signature === signature
		) {
			return await retryPendingCharacterAssignment();
		}

		busy = true;
		errorMessage = null;
		let createdChar: CharacterRecord;
		try {
			createdChar = await createCharacterApi(data);
			userCharacters = [...userCharacters, createdChar];
			pendingUnassignedCharacter = {
				campaignId: targetCampaignId,
				character: createdChar,
				signature
			};
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Failed to create character.';
			busy = false;
			return false;
		}

		try {
			const updated = await upsertCampaignCharacterApi(targetCampaignId, createdChar.id, true);
			pendingUnassignedCharacter = null;
			replaceUpdatedCampaign(updated);
			statusMessage = `Added ${createdChar.name} to the campaign roster.`;
			return true;
		} catch (err) {
			const reason = err instanceof Error ? err.message : 'Failed to assign character.';
			errorMessage = `Character "${createdChar.name}" was saved, but could not be assigned to the campaign: ${reason}`;
			return false;
		} finally {
			busy = false;
		}
	}

	async function handleAssignExistingCharacter(characterId: string) {
		if (!selectedCampaign || !characterId) return;
		const targetCampaignId = selectedCampaign.campaign_id;
		busy = true;
		errorMessage = null;
		try {
			const updated = await upsertCampaignCharacterApi(targetCampaignId, characterId, true);
			replaceUpdatedCampaign(updated);
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Failed to assign character.';
		} finally {
			busy = false;
		}
	}

	async function handleToggleCharacterActive(characterId: string, active: boolean) {
		if (!selectedCampaign) return;
		const targetCampaignId = selectedCampaign.campaign_id;
		busy = true;
		errorMessage = null;
		try {
			const updated = await upsertCampaignCharacterApi(targetCampaignId, characterId, active);
			replaceUpdatedCampaign(updated);
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Failed to update character status.';
		} finally {
			busy = false;
		}
	}

	async function handleRemoveCampaignCharacter(characterId: string) {
		if (!selectedCampaign) return;
		const targetCampaignId = selectedCampaign.campaign_id;
		busy = true;
		errorMessage = null;
		try {
			const updated = await removeCampaignCharacterApi(targetCampaignId, characterId);
			replaceUpdatedCampaign(updated);
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Failed to remove character.';
		} finally {
			busy = false;
		}
	}

	async function handleCreateCampaignEncounter(data: {
		name: string;
		summary: string;
	}): Promise<boolean> {
		if (!selectedCampaign) return false;
		const targetCampaignId = selectedCampaign.campaign_id;
		busy = true;
		errorMessage = null;
		try {
			const updated = await attachOrCreateCampaignEncounterApi(targetCampaignId, data);
			replaceUpdatedCampaign(updated);
			statusMessage = 'Created new campaign encounter.';
			return true;
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Failed to create encounter.';
			return false;
		} finally {
			busy = false;
		}
	}

	async function handleDetachEncounter(encounterId: string) {
		if (!selectedCampaign) return;
		const targetCampaignId = selectedCampaign.campaign_id;
		busy = true;
		errorMessage = null;
		try {
			const updated = await detachCampaignEncounterApi(targetCampaignId, encounterId);
			replaceUpdatedCampaign(updated);
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Failed to detach encounter.';
		} finally {
			busy = false;
		}
	}

	function handleOpenEncounter(encounterId: string, mode: 'builder' | 'tracker') {
		if (!selectedCampaign) return;
		mobileSheetOpen = false;
		const modeParam = mode === 'tracker' ? '&mode=tracker' : '';
		void goto(
			resolve(
				`/encounters?id=${encodeURIComponent(encounterId)}&campaign_id=${encodeURIComponent(selectedCampaign.campaign_id)}${modeParam}`
			)
		);
	}

	let lastAuthUserId: string | null = null;

	$effect(() => {
		if (!authState.initialized) return;
		const currentUserId = authState.user?.id ?? null;
		if (!currentUserId) {
			loadController?.abort();
			loadController = null;
			lastAuthUserId = null;
			campaigns = [];
			books = [];
			userCharacters = [];
			selectedCampaignId = null;
			mobileSheetOpen = false;
			showCreateForm = false;
			newCampaignName = '';
			newCampaignDesc = '';
			newCampaignPublic = true;
			errorMessage = null;
			statusMessage = null;
			pendingUnassignedCharacter = null;
			loading = false;
			return;
		}
		if (currentUserId !== lastAuthUserId) {
			lastAuthUserId = currentUserId;
			errorMessage = null;
			statusMessage = null;
			const params = new URLSearchParams(window.location.search);
			const initialId = params.get('id');
			void loadAll(initialId);
		}
	});

	onMount(() => {
		isMounted = true;
		return () => {
			isMounted = false;
			loadController?.abort();
			loadController = null;
		};
	});
</script>

<svelte:head>
	<title>Campaigns — Last Arc Toolkit</title>
</svelte:head>

<main class="mx-auto flex max-w-7xl flex-col gap-6 px-4 py-6 sm:px-6">
	<CampaignToolbar
		campaignCount={filteredCampaigns.length}
		{searchQuery}
		{filterScope}
		{showCreateForm}
		onSearchChange={(val) => (searchQuery = val)}
		onFilterScopeChange={(scope) => (filterScope = scope)}
		onToggleCreateForm={() => (showCreateForm = !showCreateForm)}
	/>

	{#if errorMessage}
		<Alert.Root variant="destructive">
			<HugeiconsIcon icon={AlertCircleIcon} strokeWidth={2} />
			<Alert.Title>Campaign Error</Alert.Title>
			<Alert.Description class="flex flex-wrap items-center justify-between gap-2">
				<span>{errorMessage}</span>
				{#if pendingUnassignedCharacter}
					<Button
						variant="outline"
						size="xs"
						disabled={busy}
						onclick={() => void retryPendingCharacterAssignment()}
					>
						Retry Assignment
					</Button>
				{/if}
			</Alert.Description>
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

	<!-- Main Split Content Area: Campaign Directory + Desktop Workspace -->
	{#if !authState.initialized}
		<Card.Root class="flex items-center justify-center py-16">
			<Spinner class="size-8 text-primary" />
		</Card.Root>
	{:else if !authState.isAuthenticated && serverStatus.offline}
		<Card.Root class="py-12">
			<Empty.Root>
				<Empty.Header>
					<Empty.Media variant="icon">
						<HugeiconsIcon icon={CloudOffIcon} strokeWidth={2} />
					</Empty.Media>
					<Empty.Title>Campaigns require a live server connection</Empty.Title>
					<Empty.Description>
						The Last Arc API server is currently offline. Shared campaigns and party sync will
						resume automatically once reconnected — meanwhile your locally stored characters remain
						ready in your browser vault.
					</Empty.Description>
				</Empty.Header>
				<Empty.Content>
					<div class="flex flex-wrap items-center justify-center gap-2">
						<Button
							variant="default"
							size="sm"
							disabled={serverStatus.checking}
							onclick={async () => {
								const online = await serverStatus.checkConnection();
								if (online) {
									await authState.refreshSession();
								}
							}}
						>
							<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
							<span>{serverStatus.checking ? 'Checking...' : 'Retry Connection'}</span>
						</Button>
						<Button variant="outline" size="sm" href={resolve('/characters')}>
							<HugeiconsIcon icon={HardDriveIcon} strokeWidth={2} data-icon="inline-start" />
							<span>
								Local Characters{characterVault.localCount > 0
									? ` (${characterVault.localCount})`
									: ''}
							</span>
						</Button>
					</div>
				</Empty.Content>
			</Empty.Root>
		</Card.Root>
	{:else if !authState.isAuthenticated}
		<Card.Root class="py-12">
			<Empty.Root>
				<Empty.Header>
					<Empty.Media variant="icon">
						<HugeiconsIcon icon={Login01Icon} strokeWidth={2} />
					</Empty.Media>
					<Empty.Title>Sign in to access Campaigns &amp; Characters</Empty.Title>
					<Empty.Description>
						Authentication is required to view or manage campaigns, party rosters, and character
						records.
					</Empty.Description>
				</Empty.Header>
				<Empty.Content>
					<div class="flex flex-wrap items-center justify-center gap-2">
						<Button variant="default" size="sm" onclick={() => authState.openSheet('sign-in')}>
							<HugeiconsIcon icon={Login01Icon} strokeWidth={2} data-icon="inline-start" />
							<span>Sign In</span>
						</Button>
						<Button variant="outline" size="sm" onclick={() => authState.openSheet('sign-up')}>
							<span>Create Account</span>
						</Button>
					</div>
				</Empty.Content>
			</Empty.Root>
		</Card.Root>
	{:else}
		<div class="grid grid-cols-1 items-start gap-6 lg:grid-cols-[22rem_minmax(0,1fr)]">
			<section aria-label="Campaign Directory" class="flex min-w-0 flex-col gap-4">
				<CampaignList
					campaigns={filteredCampaigns}
					{selectedCampaignId}
					{loading}
					hasActiveFilters={Boolean(searchQuery.trim() || filterScope !== 'all')}
					onSelectCampaign={(camp) => selectCampaign(camp, true)}
					onResetFilters={() => {
						searchQuery = '';
						filterScope = 'all';
					}}
				/>
			</section>

			<!-- Desktop Campaign Workspace (Hidden on < lg where Slide-Over Sheet is used) -->
			<aside aria-label="Selected Campaign Workspace" class="hidden min-w-0 lg:block">
				{#if !selectedCampaign}
					<Card.Root class="py-12">
						<Empty.Root>
							<Empty.Header>
								<Empty.Media variant="icon">
									<HugeiconsIcon icon={UserGroupIcon} strokeWidth={2} />
								</Empty.Media>
								<Empty.Title>Select or create a campaign</Empty.Title>
								<Empty.Description>
									Choose a campaign from the directory or create a new campaign above.
								</Empty.Description>
							</Empty.Header>
						</Empty.Root>
					</Card.Root>
				{:else if !mobileSheetOpen}
					<Card.Root class="overflow-hidden p-6">
						<CampaignDetail
							campaign={selectedCampaign}
							{books}
							{userCharacters}
							{isCampaignCreator}
							{busy}
							bind:detailTab
							onOpenBuilder={() =>
								void goto(
									resolve(
										`/encounters?campaign_id=${encodeURIComponent(selectedCampaign!.campaign_id)}`
									)
								)}
							onOpenEncounter={handleOpenEncounter}
							onToggleCharacterActive={(id, active) => void handleToggleCharacterActive(id, active)}
							onRemoveCharacter={(id) => void handleRemoveCampaignCharacter(id)}
							onAssignExistingCharacter={(id) => void handleAssignExistingCharacter(id)}
							onCreateAndAssignCharacter={handleCreateAndAssignCharacter}
							onDetachEncounter={(id) => void handleDetachEncounter(id)}
							onCreateEncounter={handleCreateCampaignEncounter}
							onToggleBookSource={(id, enabled) => void handleToggleBookSource(id, enabled)}
							onSaveSettings={(data) => void handleSaveSettings(data)}
							onDeleteCampaign={() => void handleDeleteCampaign()}
						/>
					</Card.Root>
				{/if}
			</aside>
		</div>
	{/if}
</main>

<!-- Mobile / Tablet Slide-Over Campaign Workspace Sheet -->
<Sheet.Root bind:open={mobileSheetOpen}>
	<Sheet.Content side="right" class="w-full overflow-hidden p-6 sm:max-w-xl">
		<Sheet.Header class="sr-only">
			<Sheet.Title>{selectedCampaign?.name ?? 'Campaign Workspace'}</Sheet.Title>
			<Sheet.Description>
				Manage party characters, encounters, and sources for {selectedCampaign?.name ??
					'the selected campaign'}.
			</Sheet.Description>
		</Sheet.Header>
		{#if selectedCampaign}
			<CampaignDetail
				campaign={selectedCampaign}
				{books}
				{userCharacters}
				{isCampaignCreator}
				{busy}
				bind:detailTab
				class="h-[calc(100dvh-3rem)] max-h-none"
				onOpenBuilder={() => {
					mobileSheetOpen = false;
					void goto(
						resolve(`/encounters?campaign_id=${encodeURIComponent(selectedCampaign!.campaign_id)}`)
					);
				}}
				onOpenEncounter={handleOpenEncounter}
				onToggleCharacterActive={(id, active) => void handleToggleCharacterActive(id, active)}
				onRemoveCharacter={(id) => void handleRemoveCampaignCharacter(id)}
				onAssignExistingCharacter={(id) => void handleAssignExistingCharacter(id)}
				onCreateAndAssignCharacter={handleCreateAndAssignCharacter}
				onDetachEncounter={(id) => void handleDetachEncounter(id)}
				onCreateEncounter={handleCreateCampaignEncounter}
				onToggleBookSource={(id, enabled) => void handleToggleBookSource(id, enabled)}
				onSaveSettings={(data) => void handleSaveSettings(data)}
				onDeleteCampaign={() => void handleDeleteCampaign()}
			/>
		{/if}
	</Sheet.Content>
</Sheet.Root>
