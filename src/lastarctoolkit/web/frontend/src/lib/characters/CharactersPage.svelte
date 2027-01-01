<script lang="ts">
	import { isOfflineError, serverStatus } from '#lib/api/status.svelte.js';
	import { authState } from '#lib/auth/client.svelte.js';
	import {
		fetchCampaigns,
		upsertCampaignCharacterApi,
		type CampaignRecord
	} from '#lib/campaigns/types.js';
	import {
		ATTRIBUTES,
		ATTRIBUTE_ABBR,
		calculateCharacterSheet,
		extractBuildDataFromRecord,
		formatSignedModifier
	} from '#lib/characters/calculator.js';
	import {
		createCharacterFullApi,
		deleteCharacterFullApi,
		fetchCharacters,
		type CharacterFullRecord,
		type ComputedCharacterSheet
	} from '#lib/characters/types.js';
	import DeleteCharacterDialog from '#lib/characters/DeleteCharacterDialog.svelte';
	import {
		createSingleCharacterExport,
		slugifyFilename,
		triggerJsonDownload
	} from '#lib/storage/backup.js';
	import { characterVault } from '#lib/storage/characterVault.svelte.js';
	import { VAULT_SCHEMA_VERSION, type LocalCharacterEnvelope } from '#lib/storage/types.js';
	import VaultBackupSheet from '#lib/storage/VaultBackupSheet.svelte';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Empty from '#lib/components/ui/empty/index.js';
	import * as Field from '#lib/components/ui/field/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import * as InputGroup from '#lib/components/ui/input-group/index.js';
	import * as Select from '#lib/components/ui/select/index.js';
	import { Separator } from '#lib/components/ui/separator/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import {
		Cancel01Icon,
		CrownIcon,
		Delete02Icon,
		EyeIcon,
		HardDriveIcon,
		PlusSignIcon,
		Search01Icon,
		Settings02Icon,
		SparklesIcon,
		UserGroupIcon,
		UserIcon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { toast } from 'svelte-sonner';

	let cloudCharacters = $state.raw<CharacterFullRecord[]>([]);
	let campaigns = $state.raw<CampaignRecord[]>([]);
	let vaultBackupOpen = $state(false);

	let searchQuery = $state('');
	let campaignFilter = $state<string>('all');
	let classFilter = $state<string>('all');

	let loading = $state(true);
	let busy = $state(false);
	let deleteDialogOpen = $state(false);
	let deleteDialogSession = $state(0);
	let pendingDeleteItem = $state.raw<RosterItem | null>(null);

	let showQuickCreate = $state(false);
	let quickName = $state('');
	let quickLevel = $state('1');
	let quickHp = $state('24');
	let quickMp = $state('6');
	let quickInit = $state('d8');
	let quickCampaignId = $state('');

	let assignTargetByChar = $state<Record<string, string>>({});

	interface RosterItem {
		key: string;
		record: CharacterFullRecord;
		envelope: LocalCharacterEnvelope | null;
	}

	let visibleVaultEnvelopes = $derived(characterVault.visibleEnvelopes);

	let envelopesByCloudId = $derived.by(() => {
		const map: Record<string, LocalCharacterEnvelope> = Object.create(null);
		for (const env of visibleVaultEnvelopes) {
			if (env.cloudId) {
				map[env.cloudId] = env;
			}
		}
		return map;
	});

	let rosterItems = $derived.by<RosterItem[]>(() => {
		if (campaignFilter !== 'all' && authState.isAuthenticated) {
			const seenCloud: Record<string, true> = Object.create(null);
			const items: RosterItem[] = [];
			for (const rec of cloudCharacters) {
				if (seenCloud[rec.id]) continue;
				seenCloud[rec.id] = true;
				items.push({
					key: `cloud:${rec.id}`,
					record: rec,
					envelope: envelopesByCloudId[rec.id] ?? null
				});
			}
			return items;
		}
		const seenLocal: Record<string, true> = Object.create(null);
		const items: RosterItem[] = [];
		for (const env of visibleVaultEnvelopes) {
			if (seenLocal[env.localId]) continue;
			seenLocal[env.localId] = true;
			items.push({
				key: `local:${env.localId}`,
				record: env.record,
				envelope: env
			});
		}
		const seenCloud: Record<string, true> = Object.create(null);
		for (const rec of cloudCharacters) {
			if (!envelopesByCloudId[rec.id] && !seenCloud[rec.id]) {
				seenCloud[rec.id] = true;
				items.push({ key: `cloud:${rec.id}`, record: rec, envelope: null });
			}
		}
		return items;
	});

	let characters = $derived(rosterItems.map((item) => item.record));

	function getSheetQuery(item: RosterItem): string {
		if (item.envelope?.cloudId) {
			return `id=${encodeURIComponent(item.envelope.cloudId)}&local_id=${encodeURIComponent(item.envelope.localId)}`;
		}
		if (item.envelope) {
			return `local_id=${encodeURIComponent(item.envelope.localId)}`;
		}
		return `id=${encodeURIComponent(item.record.id)}`;
	}

	function getBuilderQuery(item: RosterItem, levelUp = false): string {
		const extra = levelUp ? '&level_up=1' : '';
		return `${getSheetQuery(item)}${extra}`;
	}

	let availableClassNames = $derived.by(() => {
		const list: string[] = [];
		for (const c of characters) {
			if (c.class_name && !list.includes(c.class_name)) {
				list.push(c.class_name);
			}
		}
		return list.sort();
	});

	let filteredRoster = $derived.by(() => {
		const q = searchQuery.trim().toLowerCase();
		return rosterItems.filter(({ record: c }) => {
			if (campaignFilter !== 'all') {
				const inCamp = (c.campaigns ?? []).some((link) => link.campaign_id === campaignFilter);
				if (!inCamp) return false;
			}
			if (classFilter !== 'all') {
				if ((c.class_name ?? '') !== classFilter) return false;
			}
			if (q) {
				const ethos = c.computed?.bio?.ethos ?? '';
				const haystack =
					`${c.name} ${c.race_name ?? ''} ${c.class_name ?? ''} ${ethos}`.toLowerCase();
				if (!haystack.includes(q)) return false;
			}
			return true;
		});
	});

	let filteredCharacters = $derived(filteredRoster.map((item) => item.record));

	function getSheet(record: CharacterFullRecord): ComputedCharacterSheet {
		if (record.computed) return record.computed;
		return calculateCharacterSheet(extractBuildDataFromRecord(record));
	}

	let filteredRosterWithSheets = $derived(
		filteredRoster.map((item) => ({
			...item,
			sheet: getSheet(item.record)
		}))
	);

	async function loadCharactersAndCampaigns(targetCampaignFilter = campaignFilter) {
		loading = true;
		try {
			await characterVault.init();
			if (authState.isAuthenticated) {
				const campId = targetCampaignFilter !== 'all' ? targetCampaignFilter : null;
				const [loadedChars, loadedCampaigns] = await Promise.all([
					fetchCharacters(campId),
					fetchCampaigns(true)
				]);
				cloudCharacters = loadedChars;
				campaigns = loadedCampaigns;
				if (!campId) {
					void characterVault.syncWithCloud({ pushLocalOnly: false }).catch(() => {});
				}
			} else {
				cloudCharacters = [];
				campaigns = [];
			}
		} catch (err) {
			if (isOfflineError(err) || serverStatus.offline) {
				// Local browser vault characters remain loaded and usable while offline
			} else {
				toast.error(err instanceof Error ? err.message : 'Failed to load characters.');
			}
		} finally {
			loading = false;
		}
	}

	async function handleQuickCreate(e: SubmitEvent) {
		e.preventDefault();
		const cleanName = quickName.trim();
		if (!cleanName) return;
		busy = true;
		try {
			const parsedLevel = Math.max(1, Number.parseInt(quickLevel, 10) || 1);
			const parsedHp = Math.max(1, Number.parseInt(quickHp, 10) || 24);
			const parsedMp = Math.max(0, Number.parseInt(quickMp, 10) || 0);
			const initVal = quickInit.trim() || 'd8';

			if (authState.isAuthenticated && (quickCampaignId || characterVault.meta.autoCloudBackup)) {
				const created = await createCharacterFullApi({
					name: cleanName,
					level: parsedLevel,
					max_hp: parsedHp,
					max_mp: parsedMp,
					init_bonus: initVal,
					campaign_id: quickCampaignId || null
				});
				await characterVault.cacheCloudCharacterLocally(created);
				cloudCharacters = [created, ...cloudCharacters];
				toast.success(`Created "${created.name}" and backed up to your cloud account.`);
			} else {
				const created = await characterVault.saveQuickLocalCharacter({
					name: cleanName,
					level: parsedLevel,
					max_hp: parsedHp,
					max_mp: parsedMp,
					init_bonus: initVal
				});
				toast.success(`Created "${created.record.name}" in your browser vault.`);
			}
			quickName = '';
			showQuickCreate = false;
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to create character.');
		} finally {
			busy = false;
		}
	}

	async function handleAssignCampaign(item: RosterItem) {
		if (!authState.isAuthenticated) return;
		const targetCampaignId = assignTargetByChar[item.key];
		if (!targetCampaignId) return;
		busy = true;
		try {
			let cloudCharId = item.envelope?.cloudId ?? item.record.id;
			if (item.envelope && !item.envelope.cloudId) {
				const backedUp = await characterVault.backupCharacterToCloud(item.envelope.localId, {
					campaignId: targetCampaignId
				});
				cloudCharId = backedUp.cloudId ?? cloudCharId;
			} else {
				await upsertCampaignCharacterApi(targetCampaignId, cloudCharId, true);
			}
			await loadCharactersAndCampaigns();
			assignTargetByChar = { ...assignTargetByChar, [item.key]: '' };
			const campName =
				campaigns.find((c) => c.campaign_id === targetCampaignId)?.name ?? 'campaign';
			toast.success(`Assigned "${item.record.name}" to ${campName}.`);
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to assign character to campaign.');
		} finally {
			busy = false;
		}
	}

	let pendingDeleteStorageScope = $derived.by<'local' | 'local_cloud_copy' | 'cloud' | 'both'>(
		() => {
			if (!pendingDeleteItem) return 'local';
			if (pendingDeleteItem.envelope) {
				if (pendingDeleteItem.envelope.cloudId) {
					return authState.isAuthenticated ? 'both' : 'local_cloud_copy';
				}
				return 'local';
			}
			return 'cloud';
		}
	);

	function openDeleteCharacterDialog(item: RosterItem) {
		pendingDeleteItem = item;
		deleteDialogSession += 1;
		deleteDialogOpen = true;
	}

	async function exportRosterCharacterJson(
		item: RosterItem,
		options?: { silent?: boolean }
	): Promise<string | null> {
		try {
			if (item.envelope) {
				const { filename } = await characterVault.exportSingleCharacterFile(item.envelope.localId);
				if (!options?.silent) {
					toast.success(`Exported ${filename}.`);
				}
				return filename;
			}
			const now = new Date().toISOString();
			const payload = createSingleCharacterExport({
				localId: item.record.id,
				cloudId: item.record.id,
				schemaVersion: VAULT_SCHEMA_VERSION,
				syncStatus: 'synced',
				localUpdatedAt: item.record.updated_at ?? now,
				cloudUpdatedAt: item.record.updated_at ?? now,
				record: item.record
			});
			const filename = `${slugifyFilename(item.record.name)}.lastarc-character.json`;
			triggerJsonDownload(filename, payload);
			if (!options?.silent) {
				toast.success(`Exported ${filename}.`);
			}
			return filename;
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Unable to export character JSON.');
			return null;
		}
	}

	async function handleConfirmDeleteCharacter(options: { backupFirst: boolean }) {
		const item = pendingDeleteItem;
		if (!item) return;
		busy = true;
		try {
			let exportedFilename: string | null = null;
			if (options.backupFirst) {
				exportedFilename = await exportRosterCharacterJson(item, { silent: true });
				if (!exportedFilename) {
					return;
				}
			}

			let deleted = false;
			if (item.envelope) {
				deleted = await characterVault.deleteLocalCharacter(item.envelope.localId, {
					alsoDeleteCloud: authState.isAuthenticated && Boolean(item.envelope.cloudId)
				});
				if (!deleted) {
					await characterVault.init(true);
					toast.error(`Could not delete "${item.record.name}". Refresh and try again.`);
					return;
				}
				if (item.envelope.cloudId && authState.isAuthenticated) {
					cloudCharacters = cloudCharacters.filter((c) => c.id !== item.envelope?.cloudId);
				}
			} else if (authState.isAuthenticated) {
				await deleteCharacterFullApi(item.record.id);
				cloudCharacters = cloudCharacters.filter((c) => c.id !== item.record.id);
				deleted = true;
			} else {
				toast.error('Sign in to delete cloud-only characters.');
				return;
			}

			if (!deleted) return;

			deleteDialogOpen = false;
			pendingDeleteItem = null;
			if (exportedFilename) {
				toast.success(`Backed up ${exportedFilename} and deleted "${item.record.name}".`);
			} else if (item.envelope?.cloudId && !authState.isAuthenticated) {
				toast.success(`Removed local offline copy of "${item.record.name}".`);
			} else {
				toast.success(`Deleted character "${item.record.name}".`);
			}
		} catch (err) {
			toast.error(err instanceof Error ? err.message : 'Failed to delete character.');
		} finally {
			busy = false;
		}
	}

	let lastAuthKey: string | null = null;

	$effect(() => {
		if (!authState.ready) return;
		const authKey = authState.user?.id ?? '__local__';
		if (authKey !== lastAuthKey) {
			lastAuthKey = authKey;
			const params = new URLSearchParams(window.location.search);
			const initialCamp = params.get('campaign_id');
			if (initialCamp) {
				campaignFilter = initialCamp;
			}
			void loadCharactersAndCampaigns();
		}
	});
</script>

<svelte:head>
	<title>Characters — Last Arc Toolkit</title>
</svelte:head>

<main class="page-container page-main">
	<!-- Page Header & Toolbar -->
	<Card.Root class="p-4 sm:p-5">
		<div class="flex flex-col gap-4">
			<div class="flex flex-wrap items-start justify-between gap-4">
				<div class="flex flex-col gap-1">
					<div class="flex flex-wrap items-center gap-2">
						<h1 class="font-serif text-2xl font-bold tracking-tight sm:text-3xl">Characters</h1>
						<Badge variant="secondary" class="font-mono">
							{filteredCharacters.length}
							{filteredCharacters.length === 1 ? 'Hero' : 'Heroes'}
						</Badge>
					</div>
					<p class="text-sm text-muted-foreground">
						Build Last Arc characters step-by-step from the core rulebook, manage live character
						sheets, and assign heroes to your campaigns.
					</p>
				</div>

				<div class="flex flex-wrap items-center gap-2">
					<Button variant="outline" size="sm" onclick={() => (vaultBackupOpen = true)}>
						<HugeiconsIcon icon={HardDriveIcon} strokeWidth={2} data-icon="inline-start" />
						<span>Vault Backup</span>
					</Button>

					<Button variant="outline" size="sm" onclick={() => (showQuickCreate = !showQuickCreate)}>
						<HugeiconsIcon icon={PlusSignIcon} strokeWidth={2} data-icon="inline-start" />
						<span>{showQuickCreate ? 'Hide Quick Create' : 'Quick Create'}</span>
					</Button>

					<Button
						variant="default"
						size="sm"
						href={resolve(
							campaignFilter !== 'all'
								? `/characters/builder?campaign_id=${encodeURIComponent(campaignFilter)}`
								: '/characters/builder'
						)}
					>
						<HugeiconsIcon icon={SparklesIcon} strokeWidth={2} data-icon="inline-start" />
						<span>Character Builder</span>
					</Button>
				</div>
			</div>

			<Separator />

			<!-- Search & Filter Controls -->
			<div class="grid grid-cols-1 gap-3 sm:grid-cols-12">
				<div class="sm:col-span-6">
					<InputGroup.Root class="w-full">
						<InputGroup.Addon align="inline-start">
							<HugeiconsIcon icon={Search01Icon} strokeWidth={2} />
						</InputGroup.Addon>
						<InputGroup.Input
							type="search"
							placeholder="Search by hero name, race, base class, or ethos..."
							bind:value={searchQuery}
							aria-label="Search characters"
						/>
						{#if searchQuery}
							<InputGroup.Addon align="inline-end">
								<InputGroup.Button
									type="button"
									variant="ghost"
									size="icon-xs"
									onclick={() => (searchQuery = '')}
									aria-label="Clear search"
								>
									<HugeiconsIcon icon={Cancel01Icon} strokeWidth={2} />
								</InputGroup.Button>
							</InputGroup.Addon>
						{/if}
					</InputGroup.Root>
				</div>

				<div class="sm:col-span-3">
					<Select.Root
						type="single"
						value={campaignFilter}
						onValueChange={(v) => {
							const next = v || 'all';
							campaignFilter = next;
							if (authState.isAuthenticated) {
								void loadCharactersAndCampaigns(next);
							}
						}}
					>
						<Select.Trigger class="w-full" aria-label="Filter by campaign">
							<span class="truncate">
								{campaignFilter === 'all'
									? 'All Campaigns'
									: (campaigns.find((c) => c.campaign_id === campaignFilter)?.name ??
										'Filtered Campaign')}
							</span>
						</Select.Trigger>
						<Select.Content>
							<Select.Group>
								<Select.Item value="all" label="All Campaigns">All Campaigns</Select.Item>
								{#each campaigns as camp (camp.campaign_id)}
									<Select.Item value={camp.campaign_id} label={camp.name}>
										{camp.name}
									</Select.Item>
								{/each}
							</Select.Group>
						</Select.Content>
					</Select.Root>
				</div>

				<div class="sm:col-span-3">
					<Select.Root
						type="single"
						value={classFilter}
						onValueChange={(v) => (classFilter = v || 'all')}
					>
						<Select.Trigger class="w-full" aria-label="Filter by base class">
							<span class="truncate">
								{classFilter === 'all' ? 'All Base Classes' : classFilter}
							</span>
						</Select.Trigger>
						<Select.Content>
							<Select.Group>
								<Select.Item value="all" label="All Base Classes">All Base Classes</Select.Item>
								{#each availableClassNames as clsName (clsName)}
									<Select.Item value={clsName} label={clsName}>{clsName}</Select.Item>
								{/each}
							</Select.Group>
						</Select.Content>
					</Select.Root>
				</div>
			</div>
		</div>
	</Card.Root>

	<!-- Quick Create Card -->
	{#if showQuickCreate}
		<Card.Root class="py-4">
			<Card.Header class="px-4 py-0">
				<Card.Title class="text-base font-bold">Quick Create Character</Card.Title>
				<Card.Description>
					Create a fast roster entry with core combat numbers, or open the guided 10-step Character
					Builder for full attributes, skills, talents, technicks, and equipage.
				</Card.Description>
			</Card.Header>
			<Card.Content class="px-4 pt-3 pb-0">
				<form onsubmit={handleQuickCreate} class="flex flex-col gap-4">
					<Field.FieldGroup class="grid grid-cols-2 gap-3 sm:grid-cols-6">
						<Field.Field class="col-span-2">
							<Field.FieldLabel for="quick-char-name">Name</Field.FieldLabel>
							<Input
								id="quick-char-name"
								type="text"
								placeholder="e.g. Agrias Oaks"
								required
								bind:value={quickName}
							/>
						</Field.Field>
						<Field.Field>
							<Field.FieldLabel for="quick-char-level">Level</Field.FieldLabel>
							<Input
								id="quick-char-level"
								type="number"
								min="1"
								max="20"
								class="font-mono"
								bind:value={quickLevel}
							/>
						</Field.Field>
						<Field.Field>
							<Field.FieldLabel for="quick-char-hp">Max HP</Field.FieldLabel>
							<Input
								id="quick-char-hp"
								type="number"
								min="1"
								class="font-mono"
								bind:value={quickHp}
							/>
						</Field.Field>
						<Field.Field>
							<Field.FieldLabel for="quick-char-mp">Max MP</Field.FieldLabel>
							<Input
								id="quick-char-mp"
								type="number"
								min="0"
								class="font-mono"
								bind:value={quickMp}
							/>
						</Field.Field>
						<Field.Field>
							<Field.FieldLabel for="quick-char-init">Init Die</Field.FieldLabel>
							<Input
								id="quick-char-init"
								type="text"
								placeholder="d8"
								class="font-mono"
								bind:value={quickInit}
							/>
						</Field.Field>
					</Field.FieldGroup>

					<div class="flex flex-wrap items-center justify-between gap-3">
						<div class="w-full sm:w-64">
							<Select.Root
								type="single"
								value={quickCampaignId}
								onValueChange={(v) => (quickCampaignId = v ?? '')}
							>
								<Select.Trigger class="w-full" aria-label="Optional campaign assignment">
									<span class="truncate">
										{campaigns.find((c) => c.campaign_id === quickCampaignId)?.name ??
											'Optional: Assign to campaign...'}
									</span>
								</Select.Trigger>
								<Select.Content>
									<Select.Group>
										<Select.Item value="" label="Unassigned">Unassigned</Select.Item>
										{#each campaigns as camp (camp.campaign_id)}
											<Select.Item value={camp.campaign_id} label={camp.name}>
												{camp.name}
											</Select.Item>
										{/each}
									</Select.Group>
								</Select.Content>
							</Select.Root>
						</div>

						<div class="flex items-center gap-2">
							<Button
								type="button"
								variant="ghost"
								size="sm"
								onclick={() => (showQuickCreate = false)}
							>
								Cancel
							</Button>
							<Button type="submit" size="sm" disabled={busy}>
								{#if busy}
									<Spinner data-icon="inline-start" />
								{/if}
								<span>Create Character</span>
							</Button>
						</div>
					</div>
				</form>
			</Card.Content>
		</Card.Root>
	{/if}

	<!-- Main Content -->
	{#if !authState.ready || loading}
		<Card.Root class="flex items-center justify-center py-16">
			<Spinner class="size-8 text-primary" />
		</Card.Root>
	{:else if filteredRoster.length === 0}
		<Card.Root class="py-12">
			<Empty.Root>
				<Empty.Header>
					<Empty.Media variant="icon">
						<HugeiconsIcon icon={UserIcon} strokeWidth={2} />
					</Empty.Media>
					<Empty.Title>
						{characters.length === 0 ? 'No characters yet' : 'No matching characters'}
					</Empty.Title>
					<Empty.Description>
						{characters.length === 0
							? 'Launch the guided Character Builder to create heroes directly in your browser (no login required), or restore a .lastarc.json backup.'
							: 'Try clearing your search query or campaign/class filters.'}
					</Empty.Description>
				</Empty.Header>
				<Empty.Content>
					<div class="flex flex-wrap items-center justify-center gap-2">
						<Button variant="default" size="sm" href={resolve('/characters/builder')}>
							<HugeiconsIcon icon={SparklesIcon} strokeWidth={2} data-icon="inline-start" />
							<span>Launch Character Builder</span>
						</Button>
						<Button variant="outline" size="sm" onclick={() => (vaultBackupOpen = true)}>
							<HugeiconsIcon icon={HardDriveIcon} strokeWidth={2} data-icon="inline-start" />
							<span>Import / Restore Backup</span>
						</Button>
						{#if characters.length > 0}
							<Button
								variant="outline"
								size="sm"
								onclick={() => {
									searchQuery = '';
									const hadCamp = campaignFilter !== 'all';
									campaignFilter = 'all';
									classFilter = 'all';
									if (hadCamp && authState.isAuthenticated) {
										void loadCharactersAndCampaigns('all');
									}
								}}
							>
								Reset Filters
							</Button>
						{/if}
					</div>
				</Empty.Content>
			</Empty.Root>
		</Card.Root>
	{:else}
		<div class="grid grid-cols-1 gap-4 md:grid-cols-2">
			{#each filteredRosterWithSheets as item (item.key)}
				{@const char = item.record}
				{@const sheet = item.sheet}
				<Card.Root class="flex flex-col justify-between border border-border/80">
					<Card.Header class="pb-3">
						<div class="flex flex-wrap items-start justify-between gap-2">
							<div class="flex flex-col gap-1">
								<div class="flex flex-wrap items-center gap-2">
									<Card.Title class="font-serif text-xl font-bold">
										<a
											href={resolve(`/characters/sheet?${getSheetQuery(item)}`)}
											class="hover:underline"
										>
											{char.name}
										</a>
									</Card.Title>
									<Badge variant="default" class="font-mono">Lv {char.level}</Badge>
									{#if item.envelope}
										<Badge variant="outline" class="font-mono text-[10px]">
											{#if !authState.isAuthenticated}
												{item.envelope.cloudId
													? item.envelope.syncStatus === 'local_modified'
														? 'Offline Copy · Edited'
														: 'Offline Copy'
													: 'Local'}
											{:else if item.envelope.syncStatus === 'synced'}
												Backed Up
											{:else if item.envelope.syncStatus === 'local_modified'}
												Unsynced
											{:else if item.envelope.syncStatus === 'cloud_conflict'}
												Conflict
											{:else}
												Local
											{/if}
										</Badge>
									{/if}
									{#if sheet.progression.can_level_up}
										<a
											href={resolve(`/characters/builder?${getBuilderQuery(item, true)}`)}
											class="level-up-pill"
											title={`Enough XP to reach Level ${sheet.progression.eligible_level}`}
										>
											<HugeiconsIcon icon={SparklesIcon} strokeWidth={2} class="size-3" />
											<span>Level Up!</span>
										</a>
									{/if}
									{#if char.race_name}
										<Badge variant="secondary">{char.race_name}</Badge>
									{/if}
									{#if sheet.class_summary || char.class_name}
										<Badge variant="outline">
											<HugeiconsIcon icon={CrownIcon} strokeWidth={2} data-icon="inline-start" />
											{sheet.class_summary ?? char.class_name}
										</Badge>
									{/if}
								</div>

								{#if sheet.bio.ethos}
									<span class="text-xs text-muted-foreground">
										Ethos: <strong class="font-medium text-foreground">{sheet.bio.ethos}</strong>
									</span>
								{/if}
							</div>

							<Badge variant="outline" class="font-mono">
								Init {char.init_bonus ?? sheet.stats.init_die}
							</Badge>
						</div>
					</Card.Header>

					<Card.Content class="flex flex-col gap-3 pb-3">
						<!-- Core Combat Statistics Bar -->
						<div class="grid grid-cols-3 gap-2 rounded-xl bg-muted/40 p-2.5 sm:grid-cols-6">
							<div class="flex flex-col">
								<span class="text-[10px] font-semibold text-muted-foreground uppercase">HP</span>
								<span class="font-mono text-sm font-bold text-foreground">
									{sheet.stats.hp_current}/{char.max_hp ?? sheet.stats.max_hp}
								</span>
							</div>
							<div class="flex flex-col">
								<span class="text-[10px] font-semibold text-muted-foreground uppercase">MP</span>
								<span class="font-mono text-sm font-bold text-foreground">
									{sheet.stats.mp_current}/{char.max_mp ?? sheet.stats.max_mp}
								</span>
							</div>
							<div class="flex flex-col">
								<span class="text-[10px] font-semibold text-muted-foreground uppercase">
									Reflex
								</span>
								<span class="font-mono text-sm font-bold text-foreground">
									{sheet.stats.defences.ref}
								</span>
							</div>
							<div class="flex flex-col">
								<span class="text-[10px] font-semibold text-muted-foreground uppercase">
									Fortitude
								</span>
								<span class="font-mono text-sm font-bold text-foreground">
									{sheet.stats.defences.fort}
								</span>
							</div>
							<div class="flex flex-col">
								<span class="text-[10px] font-semibold text-muted-foreground uppercase">Will</span>
								<span class="font-mono text-sm font-bold text-foreground">
									{sheet.stats.defences.will}
								</span>
							</div>
							<div class="flex flex-col">
								<span class="text-[10px] font-semibold text-muted-foreground uppercase">Break</span>
								<span class="font-mono text-sm font-bold text-foreground">
									{sheet.stats.break_threshold}
								</span>
							</div>
						</div>

						<!-- 6 Attributes Row -->
						<div class="grid grid-cols-6 gap-1.5">
							{#each ATTRIBUTES as attrKey (attrKey)}
								{@const score = sheet.attributes[attrKey]}
								{@const mod = sheet.attribute_modifiers[attrKey]}
								<div
									class="flex flex-col items-center rounded-lg border border-border/60 bg-background/60 px-1.5 py-1 text-center"
								>
									<span class="font-mono text-[10px] font-bold text-muted-foreground">
										{ATTRIBUTE_ABBR[attrKey]}
									</span>
									<span class="font-mono text-xs font-bold text-foreground">
										{score}
										<span class="text-[10px] text-primary">({formatSignedModifier(mod)})</span>
									</span>
								</div>
							{/each}
						</div>

						<!-- Campaigns Badges & Quick Assign -->
						<div class="flex flex-wrap items-center justify-between gap-2 pt-1">
							<div class="flex flex-wrap items-center gap-1.5">
								{#if (char.campaigns ?? []).length > 0}
									{#each char.campaigns ?? [] as campLink (campLink.campaign_id)}
										<a href={resolve(`/campaigns?id=${encodeURIComponent(campLink.campaign_id)}`)}>
											<Badge variant={campLink.active ? 'secondary' : 'outline'} class="text-xs">
												<HugeiconsIcon
													icon={UserGroupIcon}
													strokeWidth={2}
													data-icon="inline-start"
												/>
												{campLink.name ?? 'Campaign'}
											</Badge>
										</a>
									{/each}
								{:else}
									<span class="text-xs text-muted-foreground">Not assigned to a campaign</span>
								{/if}
							</div>

							{#if campaigns.length > 0 && char.can_edit !== false}
								<div class="flex items-center gap-1.5">
									<Select.Root
										type="single"
										value={assignTargetByChar[item.key] ?? ''}
										onValueChange={(v) =>
											(assignTargetByChar = { ...assignTargetByChar, [item.key]: v ?? '' })}
									>
										<Select.Trigger class="h-7 w-40 text-xs" aria-label="Assign to campaign">
											<span class="truncate">
												{campaigns.find(
													(c) => c.campaign_id === (assignTargetByChar[item.key] ?? '')
												)?.name ?? 'Join campaign...'}
											</span>
										</Select.Trigger>
										<Select.Content>
											<Select.Group>
												{#each campaigns as camp (camp.campaign_id)}
													<Select.Item value={camp.campaign_id} label={camp.name}>
														{camp.name}
													</Select.Item>
												{/each}
											</Select.Group>
										</Select.Content>
									</Select.Root>
									{#if assignTargetByChar[item.key]}
										<Button
											variant="secondary"
											size="xs"
											disabled={busy}
											onclick={() => void handleAssignCampaign(item)}
										>
											Join
										</Button>
									{/if}
								</div>
							{/if}
						</div>
					</Card.Content>

					<Card.Footer
						class="flex flex-wrap items-center justify-between gap-2 border-t border-border/60 pt-3"
					>
						<div class="flex flex-wrap items-center gap-2">
							<Button
								variant="default"
								size="xs"
								onclick={() => void goto(resolve(`/characters/sheet?${getSheetQuery(item)}`))}
							>
								<HugeiconsIcon icon={EyeIcon} strokeWidth={2} data-icon="inline-start" />
								<span>Character Sheet</span>
							</Button>
							{#if char.can_edit !== false}
								<Button
									variant="outline"
									size="xs"
									onclick={() => void goto(resolve(`/characters/builder?${getBuilderQuery(item)}`))}
								>
									<HugeiconsIcon icon={Settings02Icon} strokeWidth={2} data-icon="inline-start" />
									<span>Edit in Builder</span>
								</Button>
							{/if}
						</div>

						{#if char.can_edit !== false}
							<Button
								variant="ghost"
								size="icon-xs"
								disabled={busy}
								onclick={() => openDeleteCharacterDialog(item)}
								aria-label={`Delete ${char.name}`}
							>
								<HugeiconsIcon icon={Delete02Icon} strokeWidth={2} />
							</Button>
						{:else}
							<Badge variant="outline" class="text-[10px]">Party View</Badge>
						{/if}
					</Card.Footer>
				</Card.Root>
			{/each}
		</div>
	{/if}

	<DeleteCharacterDialog
		bind:open={deleteDialogOpen}
		session={deleteDialogSession}
		characterName={pendingDeleteItem?.record.name ?? 'Character'}
		characterLevel={pendingDeleteItem?.record.level ?? 1}
		storageScope={pendingDeleteStorageScope}
		{busy}
		onBackupJson={() =>
			pendingDeleteItem ? exportRosterCharacterJson(pendingDeleteItem) : Promise.resolve(null)}
		onConfirmDelete={handleConfirmDeleteCharacter}
	/>

	<VaultBackupSheet
		bind:open={vaultBackupOpen}
		onVaultChanged={() => void loadCharactersAndCampaigns()}
	/>
</main>
