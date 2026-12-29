<script lang="ts">
	import { serverStatus } from '#lib/api/status.svelte.js';
	import { authState } from '#lib/auth/client.svelte.js';
	import ConfirmActionDialog from '#lib/shared/ConfirmActionDialog.svelte';
	import { characterVault } from '#lib/storage/characterVault.svelte.js';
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
		CloudOffIcon,
		Globe02Icon,
		HardDriveIcon,
		Login01Icon,
		RefreshIcon,
		UserGroupIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { onMount } from 'svelte';
	import { toast } from 'svelte-sonner';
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
	let isMounted = true;
	let loadController: AbortController | null = null;

	// Create Campaign Form State
	let showCreateForm = $state(false);
	let newCampaignName = $state('');
	let newCampaignDesc = $state('');
	let newCampaignPublic = $state(true);

	type PendingCampaignConfirm =
		| {
				kind: 'delete_campaign';
				campaignId: string;
				campaignName: string;
				characterCount: number;
				encounterCount: number;
		  }
		| {
				kind: 'remove_character';
				campaignId: string;
				campaignName: string;
				characterId: string;
				characterName: string;
		  }
		| {
				kind: 'detach_encounter';
				campaignId: string;
				campaignName: string;
				encounterId: string;
				encounterName: string;
		  };

	let confirmDialogOpen = $state(false);
	let pendingConfirm = $state.raw<PendingCampaignConfirm | null>(null);

	let confirmDialogConfig = $derived.by(() => {
		if (!pendingConfirm) {
			return {
				title: '',
				description: '',
				details: [] as string[],
				confirmLabel: 'Confirm',
				confirmingLabel: 'Working...'
			};
		}
		if (pendingConfirm.kind === 'delete_campaign') {
			const details: string[] = [];
			if (pendingConfirm.characterCount > 0) {
				details.push(
					`Unlinks ${pendingConfirm.characterCount} party ${pendingConfirm.characterCount === 1 ? 'character' : 'characters'} (characters themselves are not deleted).`
				);
			}
			if (pendingConfirm.encounterCount > 0) {
				details.push(
					`Unlinks ${pendingConfirm.encounterCount} linked ${pendingConfirm.encounterCount === 1 ? 'encounter' : 'encounters'}.`
				);
			}
			return {
				title: `Delete "${pendingConfirm.campaignName}"?`,
				description: `This will permanently delete the campaign "${pendingConfirm.campaignName}" and its source settings. This action cannot be undone.`,
				details,
				confirmLabel: 'Delete Campaign',
				confirmingLabel: 'Deleting...'
			};
		}
		if (pendingConfirm.kind === 'remove_character') {
			return {
				title: `Remove "${pendingConfirm.characterName}"?`,
				description: `Remove ${pendingConfirm.characterName} from "${pendingConfirm.campaignName}"?`,
				details: [
					'The character itself will not be deleted — you can re-assign them to this campaign anytime.'
				],
				confirmLabel: 'Remove Character',
				confirmingLabel: 'Removing...'
			};
		}
		return {
			title: `Detach "${pendingConfirm.encounterName}"?`,
			description: `Detach "${pendingConfirm.encounterName}" from "${pendingConfirm.campaignName}"?`,
			details: ["The encounter will be removed from this campaign's encounter list."],
			confirmLabel: 'Detach Encounter',
			confirmingLabel: 'Detaching...'
		};
	});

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
			toast.error(err instanceof Error ? err.message : 'Failed to load campaigns.');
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
			toast.success(`Created campaign "${created.name}".`);
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Unable to create campaign.');
		} finally {
			busy = false;
		}
	}

	async function handleSaveSettings(data: { name: string; description: string; public: boolean }) {
		if (!selectedCampaign) return;
		const targetCampaignId = selectedCampaign.campaign_id;
		busy = true;
		try {
			const updated = await updateCampaignApi(targetCampaignId, data);
			replaceUpdatedCampaign(updated);
			toast.success('Campaign settings updated.');
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Unable to update campaign.');
		} finally {
			busy = false;
		}
	}

	function requestDeleteCampaign() {
		if (!selectedCampaign) return;
		pendingConfirm = {
			kind: 'delete_campaign',
			campaignId: selectedCampaign.campaign_id,
			campaignName: selectedCampaign.name,
			characterCount: selectedCampaign.characters.length,
			encounterCount: selectedCampaign.encounters.length
		};
		confirmDialogOpen = true;
	}

	async function handleDeleteCampaign(targetCampaignId: string) {
		busy = true;
		try {
			await deleteCampaignApi(targetCampaignId);
			const remaining = campaigns.filter((c) => c.campaign_id !== targetCampaignId);
			campaigns = remaining;
			if (selectedCampaignId === targetCampaignId) {
				mobileSheetOpen = false;
				selectCampaign(remaining[0] ?? null, false);
			}
			toast.success('Campaign deleted.');
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Unable to delete campaign.');
		} finally {
			busy = false;
		}
	}

	async function handleToggleBookSource(bookId: string, nextEnabled: boolean) {
		if (!selectedCampaign) return;
		const targetCampaignId = selectedCampaign.campaign_id;
		const currentSources = selectedCampaign.sources;
		busy = true;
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
			toast.error(err instanceof Error ? err.message : 'Failed to update source books.');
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
		try {
			const updated = await upsertCampaignCharacterApi(campaignId, character.id, true);
			pendingUnassignedCharacter = null;
			replaceUpdatedCampaign(updated);
			toast.success(`Added ${character.name} to the campaign roster.`);
			return true;
		} catch (err) {
			const reason = err instanceof Error ? err.message : 'Failed to assign character.';
			toast.error(
				`Character "${character.name}" was saved, but could not be assigned to the campaign: ${reason}`,
				{
					action: {
						label: 'Retry Assignment',
						onClick: () => void retryPendingCharacterAssignment()
					}
				}
			);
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
			toast.error(err instanceof Error ? err.message : 'Failed to create character.');
			busy = false;
			return false;
		}

		try {
			const updated = await upsertCampaignCharacterApi(targetCampaignId, createdChar.id, true);
			pendingUnassignedCharacter = null;
			replaceUpdatedCampaign(updated);
			toast.success(`Added ${createdChar.name} to the campaign roster.`);
			return true;
		} catch (err) {
			const reason = err instanceof Error ? err.message : 'Failed to assign character.';
			toast.error(
				`Character "${createdChar.name}" was saved, but could not be assigned to the campaign: ${reason}`,
				{
					action: {
						label: 'Retry Assignment',
						onClick: () => void retryPendingCharacterAssignment()
					}
				}
			);
			return false;
		} finally {
			busy = false;
		}
	}

	async function handleAssignExistingCharacter(characterId: string) {
		if (!selectedCampaign || !characterId) return;
		const targetCampaignId = selectedCampaign.campaign_id;
		busy = true;
		try {
			const updated = await upsertCampaignCharacterApi(targetCampaignId, characterId, true);
			replaceUpdatedCampaign(updated);
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to assign character.');
		} finally {
			busy = false;
		}
	}

	async function handleToggleCharacterActive(characterId: string, active: boolean) {
		if (!selectedCampaign) return;
		const targetCampaignId = selectedCampaign.campaign_id;
		busy = true;
		try {
			const updated = await upsertCampaignCharacterApi(targetCampaignId, characterId, active);
			replaceUpdatedCampaign(updated);
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to update character status.');
		} finally {
			busy = false;
		}
	}

	function requestRemoveCampaignCharacter(characterId: string) {
		if (!selectedCampaign) return;
		const entry = selectedCampaign.characters.find((cc) => cc.character_id === characterId);
		pendingConfirm = {
			kind: 'remove_character',
			campaignId: selectedCampaign.campaign_id,
			campaignName: selectedCampaign.name,
			characterId,
			characterName: entry?.character?.name ?? 'Character'
		};
		confirmDialogOpen = true;
	}

	async function handleRemoveCampaignCharacter(targetCampaignId: string, characterId: string) {
		busy = true;
		try {
			const updated = await removeCampaignCharacterApi(targetCampaignId, characterId);
			replaceUpdatedCampaign(updated);
			toast.success('Removed character from campaign.');
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to remove character.');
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
		try {
			const updated = await attachOrCreateCampaignEncounterApi(targetCampaignId, data);
			replaceUpdatedCampaign(updated);
			toast.success('Created new campaign encounter.');
			return true;
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to create encounter.');
			return false;
		} finally {
			busy = false;
		}
	}

	function requestDetachEncounter(encounterId: string) {
		if (!selectedCampaign) return;
		const entry = selectedCampaign.encounters.find((ce) => ce.encounter_id === encounterId);
		pendingConfirm = {
			kind: 'detach_encounter',
			campaignId: selectedCampaign.campaign_id,
			campaignName: selectedCampaign.name,
			encounterId,
			encounterName: entry?.name ?? 'Encounter'
		};
		confirmDialogOpen = true;
	}

	async function handleDetachEncounter(targetCampaignId: string, encounterId: string) {
		busy = true;
		try {
			const updated = await detachCampaignEncounterApi(targetCampaignId, encounterId);
			replaceUpdatedCampaign(updated);
			toast.success('Detached encounter from campaign.');
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to detach encounter.');
		} finally {
			busy = false;
		}
	}

	async function handleConfirmCampaignAction() {
		const action = pendingConfirm;
		if (!action) return;
		if (action.kind === 'delete_campaign') {
			await handleDeleteCampaign(action.campaignId);
		} else if (action.kind === 'remove_character') {
			await handleRemoveCampaignCharacter(action.campaignId, action.characterId);
		} else if (action.kind === 'detach_encounter') {
			await handleDetachEncounter(action.campaignId, action.encounterId);
		}
		confirmDialogOpen = false;
		pendingConfirm = null;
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
			pendingUnassignedCharacter = null;
			loading = false;
			return;
		}
		if (currentUserId !== lastAuthUserId) {
			lastAuthUserId = currentUserId;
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
							onRemoveCharacter={requestRemoveCampaignCharacter}
							onAssignExistingCharacter={(id) => void handleAssignExistingCharacter(id)}
							onCreateAndAssignCharacter={handleCreateAndAssignCharacter}
							onDetachEncounter={requestDetachEncounter}
							onCreateEncounter={handleCreateCampaignEncounter}
							onToggleBookSource={(id, enabled) => void handleToggleBookSource(id, enabled)}
							onSaveSettings={(data) => void handleSaveSettings(data)}
							onDeleteCampaign={requestDeleteCampaign}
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
				onRemoveCharacter={requestRemoveCampaignCharacter}
				onAssignExistingCharacter={(id) => void handleAssignExistingCharacter(id)}
				onCreateAndAssignCharacter={handleCreateAndAssignCharacter}
				onDetachEncounter={requestDetachEncounter}
				onCreateEncounter={handleCreateCampaignEncounter}
				onToggleBookSource={(id, enabled) => void handleToggleBookSource(id, enabled)}
				onSaveSettings={(data) => void handleSaveSettings(data)}
				onDeleteCampaign={requestDeleteCampaign}
			/>
		{/if}
	</Sheet.Content>
</Sheet.Root>

<ConfirmActionDialog
	bind:open={confirmDialogOpen}
	title={confirmDialogConfig.title}
	description={confirmDialogConfig.description}
	details={confirmDialogConfig.details}
	confirmLabel={confirmDialogConfig.confirmLabel}
	confirmingLabel={confirmDialogConfig.confirmingLabel}
	{busy}
	onConfirm={handleConfirmCampaignAction}
	onCancel={() => {
		pendingConfirm = null;
	}}
/>
