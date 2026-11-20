<script lang="ts">
	import { fetchCampaigns, type CampaignRecord } from '#lib/campaigns/types.js';
	import CompendiumDetail from '#lib/compendium/CompendiumDetail.svelte';
	import type { ElementType } from '#lib/compendium/types.js';
	import * as Alert from '#lib/components/ui/alert/index.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Sheet from '#lib/components/ui/sheet/index.js';
	import * as Tabs from '#lib/components/ui/tabs/index.js';
	import { cn } from '#lib/utils.js';
	import { afterNavigate, goto, replaceState } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import {
		AlertCircleIcon,
		CheckmarkCircle02Icon,
		PlayIcon,
		Sword01Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { onMount } from 'svelte';
	import EncounterBestiaryBrowser from './EncounterBestiaryBrowser.svelte';
	import EncounterDifficultyBanner from './EncounterDifficultyBanner.svelte';
	import EncounterRosterPanel from './EncounterRosterPanel.svelte';
	import EncounterTracker from './EncounterTracker.svelte';
	import {
		advanceTurn,
		buildCombatantsFromRoster,
		calculateEncounterApi,
		createEmptyDifficulty,
		createEncounterApi,
		deleteEncounterApi,
		fetchBooks,
		fetchBuilderMonsters,
		fetchEncounterById,
		fetchEncounters,
		rollAllInitiatives,
		sortCombatantsByInitiative,
		startEncounterStateApi,
		updateEncounterApi,
		updateEncounterStateApi
	} from './calculator.js';
	import type {
		BookSource,
		BuilderMonsterEntry,
		CombatantInstance,
		EncounterDifficulty,
		EncounterMonsterItem,
		EncounterRecord,
		EncounterStateData
	} from './types.js';

	const PAGE_SIZE = 20;

	let activeTab = $state<'builder' | 'tracker'>('builder');

	// Encounter & Party State
	let encounterId = $state<string | null>(null);
	let encounterName = $state('New Tactical Encounter');
	let encounterSummary = $state('');
	let selectedCampaignId = $state<string | null>(null);
	let playerCount = $state(4);
	let partyLevel = $state(1);
	let playerLevels = $state<number[]>([1, 1, 1, 1]);
	let customLevelsMode = $state(false);
	let roster = $state<EncounterMonsterItem[]>([]);

	// Combat Tracker State
	let stateData = $state<EncounterStateData>({
		status: 'building',
		round_number: 1,
		active_turn_index: 0,
		combatants: [],
		log: []
	});

	// Bestiary Catalog State
	let monsters = $state.raw<BuilderMonsterEntry[]>([]);
	let monsterCache = $state<Record<number, BuilderMonsterEntry>>({});
	let books = $state.raw<BookSource[]>([]);
	let campaigns = $state.raw<CampaignRecord[]>([]);
	let savedEncounters = $state.raw<EncounterRecord[]>([]);

	let selectedSourceId = $state('');
	let searchQuery = $state('');
	let crFilter = $state('');
	let typeFilter = $state('');
	let sizeFilter = $state('');
	let levelFilter = $state('');
	let sortBy = $state('name');
	let sortOrder = $state<'asc' | 'desc'>('asc');
	let offset = $state(0);
	let viewMode = $state<'table' | 'cards'>(
		typeof window !== 'undefined' && window.matchMedia('(max-width: 767px)').matches
			? 'cards'
			: 'table'
	);
	let userSelectedViewMode = false;

	let loadingBestiary = $state(true);
	let savingEncounter = $state(false);
	let savingState = $state(false);
	let errorMessage = $state<string | null>(null);
	let statusMessage = $state<string | null>(null);

	// Statblock Inspector & Mobile Roster Drawer
	let inspectedMonster = $state.raw<BuilderMonsterEntry | null>(null);
	let mobileSheetOpen = $state(false);
	let mobileRosterOpen = $state(false);

	let difficulty = $state.raw<EncounterDifficulty>(createEmptyDifficulty(4, [1, 1, 1, 1]));
	let calcController: AbortController | null = null;

	async function refreshDifficulty() {
		calcController?.abort();
		if (roster.length === 0) {
			difficulty = createEmptyDifficulty(playerCount, playerLevels);
			return;
		}
		const controller = new AbortController();
		calcController = controller;
		try {
			difficulty = await calculateEncounterApi(
				{
					player_count: playerCount,
					player_levels: playerLevels,
					monsters: roster
				},
				controller.signal
			);
		} catch (err) {
			if (err instanceof DOMException && err.name === 'AbortError') return;
		}
	}

	let activeCampaign = $derived(
		campaigns.find((c) => c.campaign_id === selectedCampaignId) ?? null
	);

	let abortController: AbortController | null = null;
	let debounceTimer: ReturnType<typeof setTimeout> | null = null;

	function syncUrl() {
		if (typeof window === 'undefined') return;
		const url = new URL(window.location.href);
		if (encounterId) url.searchParams.set('id', encounterId);
		else url.searchParams.delete('id');

		if (selectedCampaignId) url.searchParams.set('campaign_id', selectedCampaignId);
		else url.searchParams.delete('campaign_id');

		if (activeTab === 'tracker') url.searchParams.set('mode', 'tracker');
		else url.searchParams.delete('mode');

		const qs = url.searchParams.toString();
		replaceState(resolve(qs ? `/encounters?${qs}` : '/encounters'), page.state);
	}

	async function loadBestiary() {
		abortController?.abort();
		const controller = new AbortController();
		abortController = controller;
		loadingBestiary = true;

		try {
			const res = await fetchBuilderMonsters(
				{
					campaign_id: selectedCampaignId,
					source_id: selectedSourceId || null,
					query: searchQuery,
					cr: crFilter,
					monster_type: typeFilter,
					size: sizeFilter,
					level: levelFilter,
					sort_by: sortBy,
					sort_order: sortOrder,
					limit: PAGE_SIZE,
					offset
				},
				controller.signal
			);
			monsters = res.results;
			const nextCache = { ...monsterCache };
			for (const m of res.results) {
				nextCache[m.id] = m;
			}
			monsterCache = nextCache;
			if (!inspectedMonster && res.results.length > 0) {
				inspectedMonster = res.results[0];
			}
		} catch (err) {
			if (err instanceof DOMException && err.name === 'AbortError') return;
			errorMessage = err instanceof Error ? err.message : 'Failed to load bestiary.';
		} finally {
			if (abortController === controller) {
				loadingBestiary = false;
			}
		}
	}

	function scheduleBestiaryLoad() {
		if (debounceTimer) clearTimeout(debounceTimer);
		debounceTimer = setTimeout(() => {
			offset = 0;
			void loadBestiary();
		}, 200);
	}

	async function refreshSavedEncounters() {
		savedEncounters = await fetchEncounters(selectedCampaignId);
	}

	function applyEncounterRecord(record: EncounterRecord) {
		encounterId = record.id;
		encounterName = record.name;
		encounterSummary = record.summary ?? '';
		playerCount = Math.max(1, record.player_count || 4);
		const lvls =
			record.player_levels && record.player_levels.length > 0
				? [...record.player_levels]
				: Array.from({ length: playerCount }, () => 1);
		playerLevels = lvls;
		partyLevel = lvls[0] ?? 1;
		customLevelsMode = lvls.some((l) => l !== lvls[0]);

		if (record.campaign_ids && record.campaign_ids.length > 0 && !selectedCampaignId) {
			selectedCampaignId = record.campaign_ids[0];
		}

		const nextRoster: EncounterMonsterItem[] = [];
		const nextCache = { ...monsterCache };
		for (const item of record.monsters ?? []) {
			if (item.monster) {
				nextCache[item.monster.id] = item.monster;
			}
			nextRoster.push({
				monster_id: item.monster_id,
				count: item.count,
				custom_name: item.custom_name ?? null,
				notes: item.notes ?? null,
				monster: item.monster ?? nextCache[item.monster_id]
			});
		}
		monsterCache = nextCache;
		roster = nextRoster;
		if (record.difficulty) {
			difficulty = record.difficulty;
		} else {
			void refreshDifficulty();
		}

		if (record.state) {
			stateData = {
				...record.state,
				combatants: [...(record.state.combatants ?? [])],
				log: [...(record.state.log ?? [])]
			};
		}
		syncUrl();
	}

	async function handleSelectCampaign(nextCampaignId: string | null) {
		selectedCampaignId = nextCampaignId;
		const camp = campaigns.find((c) => c.campaign_id === nextCampaignId);
		if (camp) {
			const activeChars = camp.characters
				.filter((cc) => cc.active && cc.character)
				.map((cc) => cc.character!);
			if (activeChars.length > 0) {
				playerCount = activeChars.length;
				playerLevels = activeChars.map((c) => c.level);
				partyLevel = activeChars[0].level;
				customLevelsMode = activeChars.some((c) => c.level !== activeChars[0].level);
			}
		}
		offset = 0;
		syncUrl();
		void refreshDifficulty();
		await Promise.all([loadBestiary(), refreshSavedEncounters()]);
	}

	function handleChangePartySize(nextCount: number) {
		const count = Math.max(1, Math.min(12, nextCount));
		playerCount = count;
		if (!customLevelsMode) {
			playerLevels = Array.from({ length: count }, () => partyLevel);
		} else if (playerLevels.length < count) {
			const fill = playerLevels[playerLevels.length - 1] ?? partyLevel;
			playerLevels = [
				...playerLevels,
				...Array.from({ length: count - playerLevels.length }, () => fill)
			];
		} else {
			playerLevels = playerLevels.slice(0, count);
		}
		void refreshDifficulty();
	}

	function handleChangeUniformLevel(nextLevel: number) {
		const level = Math.max(1, Math.min(25, nextLevel));
		partyLevel = level;
		playerLevels = Array.from({ length: playerCount }, () => level);
		void refreshDifficulty();
	}

	function handleChangeIndividualLevel(index: number, nextLevel: number) {
		const level = Math.max(1, Math.min(25, nextLevel));
		const next = [...playerLevels];
		next[index] = level;
		playerLevels = next;
		partyLevel = Math.round(next.reduce((a, b) => a + b, 0) / next.length);
		void refreshDifficulty();
	}

	function handleAddMonster(monster: BuilderMonsterEntry) {
		monsterCache = { ...monsterCache, [monster.id]: monster };
		const existingIdx = roster.findIndex((r) => r.monster_id === monster.id);
		if (existingIdx >= 0) {
			roster[existingIdx].count += 1;
		} else {
			roster.push({
				monster_id: monster.id,
				count: 1,
				custom_name: null,
				notes: null,
				monster
			});
		}
		void refreshDifficulty();
	}

	function handleUpdateMonsterCount(monsterId: number, nextCount: number) {
		if (nextCount <= 0) {
			roster = roster.filter((r) => r.monster_id !== monsterId);
		} else {
			const item = roster.find((r) => r.monster_id === monsterId);
			if (item) item.count = nextCount;
		}
		void refreshDifficulty();
	}

	function handleUpdateMonsterCustomName(monsterId: number, customName: string) {
		const item = roster.find((r) => r.monster_id === monsterId);
		if (item) {
			item.custom_name = customName;
		}
	}

	function handleInspectMonster(monster: BuilderMonsterEntry) {
		inspectedMonster = monster;
		if (typeof window !== 'undefined' && window.innerWidth < 1024) {
			mobileSheetOpen = true;
		}
	}

	async function handleSaveEncounter(): Promise<EncounterRecord | null> {
		savingEncounter = true;
		errorMessage = null;
		statusMessage = null;

		try {
			const monsterPayload = roster.map((r) => ({
				monster_id: r.monster_id,
				count: r.count,
				custom_name: r.custom_name?.trim() || null,
				notes: r.notes?.trim() || null
			}));

			let saved: EncounterRecord;
			if (encounterId) {
				saved = await updateEncounterApi(encounterId, {
					name: encounterName.trim() || 'Untitled Encounter',
					summary: encounterSummary,
					player_count: playerCount,
					player_levels: playerLevels,
					monsters: monsterPayload,
					state: stateData
				});
			} else {
				saved = await createEncounterApi({
					name: encounterName.trim() || 'Untitled Encounter',
					summary: encounterSummary,
					player_count: playerCount,
					player_levels: playerLevels,
					campaign_id: selectedCampaignId,
					monsters: monsterPayload
				});
			}
			applyEncounterRecord(saved);
			await refreshSavedEncounters();
			statusMessage = 'Encounter saved.';
			return saved;
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Failed to save encounter.';
			return null;
		} finally {
			savingEncounter = false;
		}
	}

	function handleNewEncounter() {
		encounterId = null;
		encounterName = 'New Tactical Encounter';
		encounterSummary = '';
		roster = [];
		difficulty = createEmptyDifficulty(playerCount, playerLevels);
		stateData = {
			status: 'building',
			round_number: 1,
			active_turn_index: 0,
			combatants: [],
			log: []
		};
		statusMessage = null;
		errorMessage = null;
		activeTab = 'builder';
		syncUrl();
	}

	async function handleDeleteEncounter() {
		if (!encounterId) return;
		try {
			await deleteEncounterApi(encounterId);
			handleNewEncounter();
			await refreshSavedEncounters();
			statusMessage = 'Encounter deleted.';
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Failed to delete encounter.';
		}
	}

	async function handleLoadEncounter(id: string) {
		errorMessage = null;
		statusMessage = null;
		try {
			const record = await fetchEncounterById(id);
			applyEncounterRecord(record);
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Failed to load encounter.';
		}
	}

	function populateLocalTracker(rollInit: boolean) {
		const activeChars =
			activeCampaign?.characters
				.filter((cc) => cc.active && cc.character)
				.map((cc) => ({
					id: cc.character!.id,
					name: cc.character!.name,
					level: cc.character!.level,
					max_hp: cc.character!.max_hp,
					max_mp: cc.character!.max_mp,
					init_bonus: cc.character!.init_bonus
				})) ?? [];

		const combatants = buildCombatantsFromRoster(roster, activeChars, {
			rollInitiative: rollInit
		});
		stateData = {
			...stateData,
			status: 'active',
			round_number: 1,
			active_turn_index: 0,
			combatants
		};
	}

	async function handleLaunchTracker() {
		if (stateData.combatants.length === 0 || stateData.status === 'building') {
			const saved = await handleSaveEncounter();
			if (saved && saved.id) {
				try {
					const startedState = await startEncounterStateApi(saved.id, {
						include_campaign_characters: true,
						roll_initiative: true
					});
					stateData = startedState;
				} catch {
					populateLocalTracker(true);
				}
			} else {
				populateLocalTracker(true);
			}
		}
		activeTab = 'tracker';
		syncUrl();
	}

	async function persistStateIfSaved() {
		if (!encounterId) return;
		savingState = true;
		try {
			const updated = await updateEncounterStateApi(encounterId, stateData);
			stateData = updated;
			statusMessage = 'Combat state saved.';
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Failed to save combat state.';
		} finally {
			savingState = false;
		}
	}

	function handleUpdateCombatant(
		instanceId: string,
		updater: (c: CombatantInstance) => CombatantInstance
	) {
		stateData = {
			...stateData,
			combatants: stateData.combatants.map((c) => (c.instance_id === instanceId ? updater(c) : c))
		};
	}

	function handleRemoveCombatant(instanceId: string) {
		const next = stateData.combatants.filter((c) => c.instance_id !== instanceId);
		const clampedTurn = Math.max(0, Math.min(stateData.active_turn_index, next.length - 1));
		stateData = {
			...stateData,
			combatants: next,
			active_turn_index: clampedTurn
		};
	}

	function handleAddCustomCombatant(custom: {
		name: string;
		type: 'monster' | 'character' | 'custom';
		initiative: number;
		hp_max: number;
		mp_max: number;
	}) {
		const instance: CombatantInstance = {
			instance_id: `custom-${Date.now()}-${Math.floor(Math.random() * 1000)}`,
			type: custom.type,
			name: custom.name,
			initiative: custom.initiative,
			init_modifier: 0,
			hp_current: custom.hp_max,
			hp_max: custom.hp_max,
			mp_current: custom.mp_max,
			mp_max: custom.mp_max,
			conditions: [],
			notes: '',
			is_defeated: false
		};
		stateData = {
			...stateData,
			status: 'active',
			combatants: sortCombatantsByInitiative([...stateData.combatants, instance])
		};
	}

	async function initFromUrl() {
		if (typeof window === 'undefined') return;
		const params = new URLSearchParams(window.location.search);
		const urlEncounterId = params.get('id');
		const urlCampaignId = params.get('campaign_id');
		const urlMode = params.get('mode');

		if (urlMode === 'tracker') {
			activeTab = 'tracker';
		}

		const [loadedBooks, loadedCampaigns] = await Promise.all([fetchBooks(), fetchCampaigns(true)]);
		books = loadedBooks;
		campaigns = loadedCampaigns;

		if (urlCampaignId) {
			selectedCampaignId = urlCampaignId;
			const camp = loadedCampaigns.find((c) => c.campaign_id === urlCampaignId);
			if (camp) {
				const activeChars = camp.characters
					.filter((cc) => cc.active && cc.character)
					.map((cc) => cc.character!);
				if (activeChars.length > 0) {
					playerCount = activeChars.length;
					playerLevels = activeChars.map((c) => c.level);
					partyLevel = activeChars[0].level;
					customLevelsMode = activeChars.some((c) => c.level !== activeChars[0].level);
				}
			}
		}

		await Promise.all([
			loadBestiary(),
			refreshSavedEncounters(),
			urlEncounterId ? handleLoadEncounter(urlEncounterId) : Promise.resolve()
		]);
	}

	afterNavigate(() => {
		const params = new URLSearchParams(window.location.search);
		const idParam = params.get('id');
		if (idParam && idParam !== encounterId) {
			void handleLoadEncounter(idParam);
		}
	});

	onMount(() => {
		const mediaQuery = window.matchMedia('(max-width: 767px)');
		if (!userSelectedViewMode) {
			viewMode = mediaQuery.matches ? 'cards' : 'table';
		}
		const handleMediaChange = (e: MediaQueryListEvent) => {
			if (!userSelectedViewMode) {
				viewMode = e.matches ? 'cards' : 'table';
			}
		};
		mediaQuery.addEventListener('change', handleMediaChange);
		void initFromUrl();
		return () => mediaQuery.removeEventListener('change', handleMediaChange);
	});
</script>

<svelte:head>
	<title>{encounterName} — Last Arc Encounter Builder & Tracker</title>
</svelte:head>

<main class="mx-auto flex max-w-7xl flex-col gap-6 px-4 py-6 sm:px-6">
	<!-- Page Header + Mode Switcher -->
	<div class="flex flex-wrap items-center justify-between gap-4">
		<div class="flex flex-col gap-1">
			<div class="flex flex-wrap items-center gap-2">
				<h1 class="text-2xl font-bold tracking-tight">Encounter Architect & Combat Tracker</h1>
				<Badge variant="secondary">Last Arc Tactics</Badge>
			</div>
			<p class="text-sm text-muted-foreground">
				Build balanced encounters using Last Arc APL &amp; CR/3 rules, then track initiative, HP,
				MP, and status conditions live.
			</p>
		</div>

		<Tabs.Root
			value={activeTab}
			onValueChange={(val) => {
				if (val === 'builder' || val === 'tracker') {
					activeTab = val;
					syncUrl();
				}
			}}
		>
			<Tabs.List>
				<Tabs.Trigger value="builder" class="gap-1.5 px-4">
					<HugeiconsIcon icon={Sword01Icon} strokeWidth={2} class="size-4" />
					<span>Encounter Builder</span>
				</Tabs.Trigger>
				<Tabs.Trigger value="tracker" class="gap-1.5 px-4">
					<HugeiconsIcon icon={PlayIcon} strokeWidth={2} class="size-4" />
					<span>Live Combat Tracker</span>
					{#if stateData.combatants.length > 0}
						<Badge variant="default" class="ms-1 px-1.5 py-0 text-[10px]">
							{stateData.combatants.length}
						</Badge>
					{/if}
				</Tabs.Trigger>
			</Tabs.List>
		</Tabs.Root>
	</div>

	<!-- Status / Error Banners -->
	{#if errorMessage}
		<Alert.Root variant="destructive">
			<HugeiconsIcon icon={AlertCircleIcon} strokeWidth={2} />
			<Alert.Title>Encounter Error</Alert.Title>
			<Alert.Description>{errorMessage}</Alert.Description>
		</Alert.Root>
	{/if}

	{#if statusMessage}
		<Alert.Root>
			<HugeiconsIcon icon={CheckmarkCircle02Icon} strokeWidth={2} />
			<Alert.Title>{statusMessage}</Alert.Title>
		</Alert.Root>
	{/if}

	<!-- Always-Visible Party Configuration & Last Arc Difficulty Gauge -->
	<EncounterDifficultyBanner
		{campaigns}
		{selectedCampaignId}
		{playerCount}
		{partyLevel}
		{playerLevels}
		{customLevelsMode}
		{difficulty}
		onSelectCampaign={(id) => void handleSelectCampaign(id)}
		onChangePartySize={handleChangePartySize}
		onChangeUniformLevel={handleChangeUniformLevel}
		onChangeIndividualLevel={handleChangeIndividualLevel}
		onToggleCustomLevels={(enabled) => {
			customLevelsMode = enabled;
			if (!enabled) {
				playerLevels = Array.from({ length: playerCount }, () => partyLevel);
				void refreshDifficulty();
			}
		}}
	/>

	<!-- Main Workspace + Sticky Statblock Inspector -->
	<div
		class={cn(
			'grid grid-cols-1 items-start gap-6',
			inspectedMonster && 'lg:grid-cols-[minmax(0,1fr)_26rem] xl:grid-cols-[minmax(0,1fr)_30rem]'
		)}
	>
		<!-- Left / Primary Workspace -->
		<div class="flex min-w-0 flex-col gap-6">
			{#if activeTab === 'builder'}
				<!-- Mobile Quick Roster Bar (< xl) -->
				<div
					class="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-border bg-card px-4 py-3 xl:hidden"
				>
					<div class="flex items-center gap-2">
						<HugeiconsIcon icon={Sword01Icon} strokeWidth={2} class="size-4 text-primary" />
						<span class="text-sm font-bold">{encounterName}</span>
						<Badge variant="secondary">{difficulty.total_monsters} foes</Badge>
					</div>
					<div class="flex items-center gap-1.5">
						<Button variant="outline" size="xs" onclick={() => (mobileRosterOpen = true)}>
							<span>Roster ({roster.length})</span>
						</Button>
						<Button
							variant="default"
							size="xs"
							disabled={roster.length === 0}
							onclick={() => void handleLaunchTracker()}
						>
							<HugeiconsIcon icon={PlayIcon} strokeWidth={2} data-icon="inline-start" />
							<span>Tracker</span>
						</Button>
					</div>
				</div>

				<div class="grid grid-cols-1 items-start gap-6 xl:grid-cols-12">
					<!-- Roster Panel (Desktop XL column) -->
					<div class="hidden xl:order-2 xl:col-span-5 xl:block">
						<EncounterRosterPanel
							{encounterId}
							{encounterName}
							{encounterSummary}
							{roster}
							{savedEncounters}
							{difficulty}
							saving={savingEncounter}
							onNameChange={(v) => (encounterName = v)}
							onSummaryChange={(v) => (encounterSummary = v)}
							onUpdateMonsterCount={handleUpdateMonsterCount}
							onUpdateMonsterCustomName={handleUpdateMonsterCustomName}
							onInspectMonster={handleInspectMonster}
							onSaveEncounter={() => void handleSaveEncounter()}
							onNewEncounter={handleNewEncounter}
							onDeleteEncounter={() => void handleDeleteEncounter()}
							onLoadEncounter={(id) => void handleLoadEncounter(id)}
							onLaunchTracker={() => void handleLaunchTracker()}
						/>
					</div>

					<!-- Bestiary Browser (Left 7 cols on XL) -->
					<div class="xl:order-1 xl:col-span-7">
						<EncounterBestiaryBrowser
							{monsters}
							{roster}
							{books}
							{selectedCampaignId}
							{selectedSourceId}
							{searchQuery}
							{crFilter}
							{typeFilter}
							{sizeFilter}
							{levelFilter}
							{sortBy}
							{sortOrder}
							bind:viewMode
							onViewModeChange={(mode) => {
								userSelectedViewMode = true;
								viewMode = mode;
							}}
							{offset}
							pageSize={PAGE_SIZE}
							loading={loadingBestiary}
							inspectedMonsterId={inspectedMonster?.id ?? null}
							onSearchChange={(val) => {
								searchQuery = val;
								scheduleBestiaryLoad();
							}}
							onSourceChange={(val) => {
								selectedSourceId = val;
								offset = 0;
								void loadBestiary();
							}}
							onFilterChange={(key, val) => {
								if (key === 'cr') crFilter = val;
								else if (key === 'monster_type') typeFilter = val;
								else if (key === 'size') sizeFilter = val;
								else if (key === 'level') levelFilter = val;
								offset = 0;
								void loadBestiary();
							}}
							onSortChange={(field) => {
								sortBy = field;
								offset = 0;
								void loadBestiary();
							}}
							onToggleSortOrder={() => {
								sortOrder = sortOrder === 'asc' ? 'desc' : 'asc';
								offset = 0;
								void loadBestiary();
							}}
							onPageChange={(nextOffset) => {
								offset = nextOffset;
								void loadBestiary();
							}}
							onResetFilters={() => {
								searchQuery = '';
								crFilter = '';
								typeFilter = '';
								sizeFilter = '';
								levelFilter = '';
								selectedSourceId = '';
								offset = 0;
								void loadBestiary();
							}}
							onAddMonster={handleAddMonster}
							onInspectMonster={handleInspectMonster}
						/>
					</div>
				</div>
			{:else}
				<EncounterTracker
					{encounterName}
					{stateData}
					monsterLookup={monsterCache}
					{savingState}
					onPrevTurn={() => {
						const next = advanceTurn(stateData, -1);
						stateData = { ...stateData, ...next };
					}}
					onNextTurn={() => {
						const next = advanceTurn(stateData, 1);
						stateData = { ...stateData, ...next };
					}}
					onRollAllInitiatives={() => {
						stateData = {
							...stateData,
							combatants: rollAllInitiatives(stateData.combatants),
							active_turn_index: 0
						};
					}}
					onRebuildFromRoster={(rollInit) => {
						if (encounterId) {
							void startEncounterStateApi(encounterId, {
								include_campaign_characters: true,
								roll_initiative: rollInit
							}).then((res) => {
								stateData = res;
							});
						} else {
							populateLocalTracker(rollInit);
						}
					}}
					onUpdateCombatant={handleUpdateCombatant}
					onRemoveCombatant={handleRemoveCombatant}
					onAddCustomCombatant={handleAddCustomCombatant}
					onSortByInitiative={() => {
						stateData = {
							...stateData,
							combatants: sortCombatantsByInitiative(stateData.combatants)
						};
					}}
					onSaveState={() => {
						if (encounterId) {
							void persistStateIfSaved();
						} else {
							void handleSaveEncounter();
						}
					}}
					onInspectMonster={handleInspectMonster}
				/>
			{/if}
		</div>

		<!-- Right Column: Sticky Monster Statblock Reader (Desktop) -->
		{#if inspectedMonster}
			<aside
				aria-label="Inspected Creature Statblock"
				class="sticky top-20 hidden min-w-0 lg:block"
			>
				<Card.Root class="overflow-hidden p-5">
					<CompendiumDetail
						type="monsters"
						entry={inspectedMonster}
						onNavigate={(targetType: ElementType, name: string) => {
							void goto(
								resolve(
									`/compendium?type=${encodeURIComponent(targetType)}&item=${encodeURIComponent(name)}`
								)
							);
						}}
						onClose={() => {
							inspectedMonster = null;
						}}
					/>
				</Card.Root>
			</aside>
		{/if}
	</div>
</main>

<!-- Mobile Slide-Over Roster Sheet (< xl) -->
<Sheet.Root bind:open={mobileRosterOpen}>
	<Sheet.Content side="right" class="w-full overflow-y-auto p-6 sm:max-w-xl">
		<Sheet.Header class="sr-only">
			<Sheet.Title>{encounterName} Roster</Sheet.Title>
			<Sheet.Description>Manage encounter monsters, title, and notes.</Sheet.Description>
		</Sheet.Header>
		<EncounterRosterPanel
			{encounterId}
			{encounterName}
			{encounterSummary}
			{roster}
			{savedEncounters}
			{difficulty}
			saving={savingEncounter}
			onNameChange={(v) => (encounterName = v)}
			onSummaryChange={(v) => (encounterSummary = v)}
			onUpdateMonsterCount={handleUpdateMonsterCount}
			onUpdateMonsterCustomName={handleUpdateMonsterCustomName}
			onInspectMonster={(m) => {
				mobileRosterOpen = false;
				handleInspectMonster(m);
			}}
			onSaveEncounter={() => void handleSaveEncounter()}
			onNewEncounter={handleNewEncounter}
			onDeleteEncounter={() => void handleDeleteEncounter()}
			onLoadEncounter={(id) => void handleLoadEncounter(id)}
			onLaunchTracker={() => {
				mobileRosterOpen = false;
				void handleLaunchTracker();
			}}
		/>
	</Sheet.Content>
</Sheet.Root>

<!-- Mobile Slide-Over Statblock Sheet -->
<Sheet.Root bind:open={mobileSheetOpen}>
	<Sheet.Content side="right" class="w-full overflow-hidden p-6 sm:max-w-xl">
		<Sheet.Header class="sr-only">
			<Sheet.Title>{inspectedMonster?.name ?? 'Monster Statblock'}</Sheet.Title>
			<Sheet.Description>
				Full statblock for {inspectedMonster?.name ?? 'the selected creature'}.
			</Sheet.Description>
		</Sheet.Header>
		{#if inspectedMonster}
			<CompendiumDetail
				type="monsters"
				entry={inspectedMonster}
				class="h-[calc(100dvh-3rem)] max-h-none"
				onNavigate={(targetType: ElementType, name: string) => {
					mobileSheetOpen = false;
					void goto(
						resolve(
							`/compendium?type=${encodeURIComponent(targetType)}&item=${encodeURIComponent(name)}`
						)
					);
				}}
			/>
		{/if}
	</Sheet.Content>
</Sheet.Root>
