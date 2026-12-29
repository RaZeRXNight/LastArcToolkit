<script lang="ts">
	import { isOfflineError, serverStatus } from '#lib/api/status.svelte.js';
	import { authState } from '#lib/auth/client.svelte.js';
	import {
		fetchCampaigns,
		fetchUserCharacters,
		type CampaignRecord,
		type CharacterRecord
	} from '#lib/campaigns/types.js';
	import CompendiumEntrySheet from '#lib/characters/CompendiumEntrySheet.svelte';
	import type { MonsterEntry } from '#lib/compendium/types.js';
	import * as Alert from '#lib/components/ui/alert/index.js';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import * as Card from '#lib/components/ui/card/index.js';
	import * as Sheet from '#lib/components/ui/sheet/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import * as Tabs from '#lib/components/ui/tabs/index.js';
	import ConfirmActionDialog from '#lib/shared/ConfirmActionDialog.svelte';
	import { characterVault } from '#lib/storage/characterVault.svelte.js';
	import { afterNavigate, goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import {
		CloudOffIcon,
		HardDriveIcon,
		Login01Icon,
		PlayIcon,
		RefreshIcon,
		Sword01Icon
	} from '@hugeicons/core-free-icons';
	import { HugeiconsIcon } from '@hugeicons/svelte';
	import { onMount } from 'svelte';
	import { toast } from 'svelte-sonner';
	import EncounterBestiaryBrowser from './EncounterBestiaryBrowser.svelte';
	import EncounterDifficultyBanner from './EncounterDifficultyBanner.svelte';
	import EncounterRosterPanel from './EncounterRosterPanel.svelte';
	import EncounterTracker from './EncounterTracker.svelte';
	import {
		advanceTurn,
		buildCombatantsFromRoster,
		buildPartyCharacters,
		calculateEncounterApi,
		calculateEncounterLocally,
		createEmptyDifficulty,
		createEncounterApi,
		deleteEncounterApi,
		fetchBooks,
		fetchBuilderMonsters,
		fetchEncounterById,
		fetchEncounters,
		resolveTrackerLaunchStrategy,
		rollAllInitiatives,
		shouldAbortAfterAsyncTrackerStep,
		sortCombatantsByInitiative,
		startEncounterStateApi,
		syncCombatantsWithPartyAndRoster,
		updateEncounterApi,
		updateEncounterStateApi,
		type PartyCharacterCombatInput
	} from './calculator.js';
	import { MAX_MONSTER_COUNT, PAGE_SIZE } from '#lib/constants.js';
	import type {
		BookSource,
		BuilderMonsterEntry,
		CombatantInstance,
		EncounterDifficulty,
		EncounterMonsterItem,
		EncounterRecord,
		EncounterStateData
	} from './types.js';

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

	// Bestiary Catalog & Party Sources State
	let monsters = $state.raw<BuilderMonsterEntry[]>([]);
	let monsterCache = $state.raw<Record<number, BuilderMonsterEntry>>({});
	let books = $state.raw<BookSource[]>([]);
	let campaigns = $state.raw<CampaignRecord[]>([]);
	let userCharacters = $state.raw<CharacterRecord[]>([]);
	let savedEncounters = $state.raw<EncounterRecord[]>([]);

	// Combat Tracker State (seeded with default Standalone Party characters)
	let stateData = $state<EncounterStateData>({
		status: 'building',
		round_number: 1,
		active_turn_index: 0,
		combatants: buildCombatantsFromRoster(
			[],
			buildPartyCharacters({ playerCount: 4, playerLevels: [1, 1, 1, 1], partyLevel: 1 })
		),
		log: []
	});

	type PendingEncounterConfirm =
		| { kind: 'delete_encounter'; id: string; name: string; foeCount: number }
		| {
				kind: 'remove_roster_monster';
				monsterId: number;
				name: string;
				count: number;
				customName: string | null;
		  }
		| {
				kind: 'remove_combatant';
				instanceId: string;
				name: string;
				type: CombatantInstance['type'];
		  }
		| {
				kind: 'reset_tracker_roster';
				rollInit: boolean;
				combatantCount: number;
				roundNumber: number;
		  };

	let confirmDialogOpen = $state(false);
	let pendingConfirm = $state.raw<PendingEncounterConfirm | null>(null);

	let confirmDialogConfig = $derived.by(() => {
		if (!pendingConfirm) {
			return {
				title: '',
				description: '',
				details: [] as string[],
				confirmLabel: 'Confirm',
				confirmingLabel: 'Working...',
				iconKind: 'delete' as 'delete' | 'reset'
			};
		}
		if (pendingConfirm.kind === 'delete_encounter') {
			return {
				title: `Delete "${pendingConfirm.name}"?`,
				description: `Permanently delete the saved encounter "${pendingConfirm.name}" and its saved combat state? This action cannot be undone.`,
				details:
					pendingConfirm.foeCount > 0
						? [
								`Currently includes ${pendingConfirm.foeCount} ${pendingConfirm.foeCount === 1 ? 'adversary' : 'adversaries'} in the roster.`
							]
						: [],
				confirmLabel: 'Delete Encounter',
				confirmingLabel: 'Deleting...',
				iconKind: 'delete' as const
			};
		}
		if (pendingConfirm.kind === 'remove_roster_monster') {
			const details: string[] = [];
			if (pendingConfirm.customName) {
				details.push(`Custom label: "${pendingConfirm.customName}"`);
			}
			details.push('Matching adversaries will also be synced in the combat tracker.');
			return {
				title: `Remove "${pendingConfirm.name}"?`,
				description: `Remove ${pendingConfirm.count > 1 ? `${pendingConfirm.count} × ` : ''}${pendingConfirm.name} from this encounter roster?`,
				details,
				confirmLabel: 'Remove Monster',
				confirmingLabel: 'Removing...',
				iconKind: 'delete' as const
			};
		}
		if (pendingConfirm.kind === 'remove_combatant') {
			return {
				title: `Remove "${pendingConfirm.name}"?`,
				description: `Remove ${pendingConfirm.name} from the active combat tracker?`,
				details: [
					'Their tracked HP, MP, initiative, and active conditions in this encounter will be cleared.'
				],
				confirmLabel: 'Remove Combatant',
				confirmingLabel: 'Removing...',
				iconKind: 'delete' as const
			};
		}
		return {
			title: 'Reset combat tracker from roster?',
			description:
				'Rebuild all combatants from the current encounter roster and roll fresh initiatives?',
			details: [
				`Current tracker has ${pendingConfirm.combatantCount} ${pendingConfirm.combatantCount === 1 ? 'combatant' : 'combatants'} on Round ${pendingConfirm.roundNumber}.`,
				'Tracked HP/MP changes, conditions, defeated states, and custom combatants will be overwritten.'
			],
			confirmLabel: 'Reset Tracker',
			confirmingLabel: 'Resetting...',
			iconKind: 'reset' as const
		};
	});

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
	let bestiaryOffline = $state(false);
	let savingEncounter = $state(false);
	let savingState = $state(false);

	// Mobile Roster Drawer & Monster Inspect Sheet
	let mobileRosterOpen = $state(false);
	let inspectMonsterSheetOpen = $state(false);
	let inspectMonsterEntry = $state.raw<MonsterEntry | null>(null);

	let inspectMonsterSourceName = $derived.by(() => {
		if (!inspectMonsterEntry?.source_id) return null;
		return books.find((b) => b.uuid === inspectMonsterEntry?.source_id)?.name ?? null;
	});

	function handleInspectMonster(monster: BuilderMonsterEntry) {
		inspectMonsterEntry = monster;
		inspectMonsterSheetOpen = true;
	}

	let difficulty = $state.raw<EncounterDifficulty>(createEmptyDifficulty(4, [1, 1, 1, 1]));
	let calcController: AbortController | null = null;
	let abortController: AbortController | null = null;
	let loadEncounterController: AbortController | null = null;
	let workspaceController: AbortController | null = null;
	let debounceTimer: ReturnType<typeof setTimeout> | null = null;
	let loadEncounterRevision = 0;
	let encounterSelectionRevision = 0;
	let stateRevision = 0;
	let localStateEditRevision = 0;
	let isMounted = true;

	interface EncounterRequestSnapshot {
		name: string;
		summary: string;
		playerCount: number;
		playerLevels: number[];
		selectedCampaignId: string | null;
		roster: {
			monster_id: number;
			count: number;
			custom_name: string | null;
			notes: string | null;
		}[];
	}

	function captureEncounterRequestSnapshot(): EncounterRequestSnapshot {
		return {
			name: encounterName,
			summary: encounterSummary,
			playerCount,
			playerLevels: [...playerLevels],
			selectedCampaignId,
			roster: roster.map((r) => ({
				monster_id: r.monster_id,
				count: r.count,
				custom_name: r.custom_name ?? null,
				notes: r.notes ?? null
			}))
		};
	}

	function isRosterUnchanged(snapshot: EncounterRequestSnapshot): boolean {
		if (roster.length !== snapshot.roster.length) return false;
		return roster.every((item, idx) => {
			const snap = snapshot.roster[idx];
			return (
				item.monster_id === snap.monster_id &&
				item.count === snap.count &&
				(item.custom_name ?? null) === snap.custom_name &&
				(item.notes ?? null) === snap.notes
			);
		});
	}

	function isPartyUnchanged(snapshot: EncounterRequestSnapshot): boolean {
		return (
			playerCount === snapshot.playerCount &&
			playerLevels.length === snapshot.playerLevels.length &&
			playerLevels.every((lvl, idx) => lvl === snapshot.playerLevels[idx])
		);
	}

	function getActiveUserId(): string | null {
		return authState.user?.id ?? null;
	}

	function isSameAccount(expectedUserId: string | null): boolean {
		return getActiveUserId() === expectedUserId;
	}

	function invalidatePendingEncounterLoads() {
		loadEncounterRevision += 1;
		loadEncounterController?.abort();
		loadEncounterController = null;
	}

	let activeCampaign = $derived(
		campaigns.find((c) => c.campaign_id === selectedCampaignId) ?? null
	);

	function getPartyCharacters(): PartyCharacterCombatInput[] {
		const campaignCharacters: PartyCharacterCombatInput[] =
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

		const localVaultCharacters: PartyCharacterCombatInput[] = characterVault.visibleEnvelopes.map(
			(env) => ({
				id: env.cloudId ?? env.localId,
				name: env.record.name,
				level: env.record.level,
				max_hp: env.record.max_hp ?? env.record.computed?.stats.max_hp ?? null,
				max_mp: env.record.max_mp ?? env.record.computed?.stats.max_mp ?? null,
				init_bonus: env.record.init_bonus ?? env.record.computed?.stats.init_die ?? null,
				agi: env.record.computed?.attributes.agi ?? null
			})
		);

		const ownCharacters: PartyCharacterCombatInput[] = activeCampaign
			? []
			: userCharacters.length > 0
				? userCharacters.map((c) => ({
						id: c.id,
						name: c.name,
						level: c.level,
						max_hp: c.max_hp,
						max_mp: c.max_mp,
						init_bonus: c.init_bonus
					}))
				: localVaultCharacters;

		return buildPartyCharacters({
			playerCount,
			playerLevels,
			partyLevel,
			campaignCharacters,
			userCharacters: ownCharacters
		});
	}

	function syncTrackerCombatants(
		options: { rollInitiative?: boolean; preserveExisting?: boolean; isLocalEdit?: boolean } = {}
	) {
		const nextCombatants = syncCombatantsWithPartyAndRoster(
			stateData.combatants,
			roster,
			getPartyCharacters(),
			{
				rollInitiative: options.rollInitiative ?? false,
				preserveExisting: options.preserveExisting ?? true
			}
		);
		const clampedTurn = Math.max(
			0,
			Math.min(stateData.active_turn_index, Math.max(0, nextCombatants.length - 1))
		);
		stateRevision += 1;
		if (options.isLocalEdit !== false) {
			localStateEditRevision += 1;
		}
		stateData = {
			...stateData,
			combatants: nextCombatants,
			active_turn_index: clampedTurn
		};
	}

	async function refreshDifficulty() {
		calcController?.abort();
		if (roster.length === 0) {
			difficulty = createEmptyDifficulty(playerCount, playerLevels);
			return;
		}
		const expectedUserId = getActiveUserId();
		const controller = new AbortController();
		calcController = controller;
		try {
			const result = await calculateEncounterApi(
				{
					player_count: playerCount,
					player_levels: playerLevels,
					monsters: roster
				},
				controller.signal
			);
			if (
				controller.signal.aborted ||
				calcController !== controller ||
				!isSameAccount(expectedUserId)
			) {
				return;
			}
			difficulty = result;
		} catch (err) {
			if (err instanceof DOMException && err.name === 'AbortError') return;
			if (calcController !== controller || !isSameAccount(expectedUserId)) return;
			// Fall back to deterministic local Last Arc APL + CR/3 calculation when offline or unauthenticated
			difficulty = calculateEncounterLocally({
				player_count: playerCount,
				player_levels: playerLevels,
				monsters: roster
			});
			if (!isOfflineError(err) && !serverStatus.offline && authState.isAuthenticated) {
				toast.error(
					err instanceof Error ? err.message : 'Failed to calculate encounter difficulty.'
				);
			}
		}
	}

	function syncUrl() {
		if (!isMounted || typeof window === 'undefined') return;
		if (window.location.pathname !== resolve('/encounters')) return;
		const url = new URL(window.location.href);
		if (encounterId) url.searchParams.set('id', encounterId);
		else url.searchParams.delete('id');

		if (selectedCampaignId) url.searchParams.set('campaign_id', selectedCampaignId);
		else url.searchParams.delete('campaign_id');

		if (activeTab === 'tracker') url.searchParams.set('mode', 'tracker');
		else url.searchParams.delete('mode');

		const qs = url.searchParams.toString();
		const target = resolve(qs ? `/encounters?${qs}` : '/encounters');
		if (target !== `${window.location.pathname}${window.location.search}`) {
			void goto(target, { replace: true, reset: false });
		}
	}

	async function loadBestiary() {
		abortController?.abort();
		const expectedUserId = getActiveUserId();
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
			if (
				controller.signal.aborted ||
				abortController !== controller ||
				!isSameAccount(expectedUserId)
			) {
				return;
			}
			monsters = res.results;
			bestiaryOffline = false;
			const nextCache = { ...monsterCache };
			for (const m of res.results) {
				nextCache[m.id] = m;
			}
			monsterCache = nextCache;
		} catch (err) {
			if (err instanceof DOMException && err.name === 'AbortError') return;
			if (abortController !== controller || !isSameAccount(expectedUserId)) return;
			if (isOfflineError(err) || serverStatus.offline) {
				bestiaryOffline = true;
				monsters = [];
			} else {
				toast.error(err instanceof Error ? err.message : 'Failed to load bestiary.');
			}
		} finally {
			if (abortController === controller && isSameAccount(expectedUserId)) {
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
		const expectedUserId = getActiveUserId();
		const signal = workspaceController?.signal;
		try {
			const list = await fetchEncounters(selectedCampaignId, signal);
			if (signal?.aborted || !isSameAccount(expectedUserId)) return;
			savedEncounters = list;
		} catch (err) {
			if (err instanceof DOMException && err.name === 'AbortError') return;
		}
	}

	function applyEncounterRecord(
		record: EncounterRecord,
		options: {
			preserveLocalState?: boolean;
			requestSnapshot?: EncounterRequestSnapshot;
		} = {}
	) {
		const snap = options.requestSnapshot;
		const nameUnchanged = !snap || encounterName === snap.name;
		const summaryUnchanged = !snap || encounterSummary === snap.summary;
		const partyUnchanged = !snap || isPartyUnchanged(snap);
		const campaignUnchanged = !snap || selectedCampaignId === snap.selectedCampaignId;
		const rosterUnchanged = !snap || isRosterUnchanged(snap);

		encounterId = record.id;
		if (nameUnchanged) {
			encounterName = record.name;
		}
		if (summaryUnchanged) {
			encounterSummary = record.summary ?? '';
		}
		if (partyUnchanged) {
			playerCount = Math.max(1, record.player_count || 4);
			const lvls =
				record.player_levels && record.player_levels.length > 0
					? [...record.player_levels]
					: Array.from({ length: playerCount }, () => 1);
			playerLevels = lvls;
			partyLevel = lvls[0] ?? 1;
			customLevelsMode = lvls.some((l) => l !== lvls[0]);
		}

		if (
			campaignUnchanged &&
			record.campaign_ids &&
			record.campaign_ids.length > 0 &&
			!selectedCampaignId
		) {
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
				count: Math.min(MAX_MONSTER_COUNT, Math.max(1, item.count)),
				custom_name: item.custom_name ?? null,
				notes: item.notes ?? null,
				monster: item.monster ?? nextCache[item.monster_id]
			});
		}
		monsterCache = nextCache;
		if (rosterUnchanged) {
			roster = nextRoster;
		} else {
			roster = roster.map((r) => ({
				...r,
				monster: r.monster ?? nextCache[r.monster_id]
			}));
		}
		if (rosterUnchanged && partyUnchanged) {
			if (record.difficulty) {
				difficulty = record.difficulty;
			} else {
				void refreshDifficulty();
			}
		}

		const incomingRev = record.state?.revision ?? 0;
		if (incomingRev > stateRevision) {
			stateRevision = incomingRev;
		}

		if (!options.preserveLocalState && rosterUnchanged && partyUnchanged) {
			if (record.state) {
				const incomingCombatants = [...(record.state.combatants ?? [])];
				const hasCharacters = incomingCombatants.some((c) => c.type === 'character');
				const resolvedCombatants = hasCharacters
					? incomingCombatants
					: syncCombatantsWithPartyAndRoster(incomingCombatants, roster, getPartyCharacters(), {
							rollInitiative: false,
							preserveExisting: true
						});
				stateRevision = snap
					? Math.max(stateRevision, incomingRev)
					: Math.max(stateRevision, incomingRev) + 1;
				stateData = {
					...record.state,
					combatants: resolvedCombatants,
					log: [...(record.state.log ?? [])]
				};
			} else {
				syncTrackerCombatants({ preserveExisting: true, isLocalEdit: false });
			}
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
		} else if (userCharacters.length > 0) {
			playerCount = Math.max(playerCount, userCharacters.length);
			playerLevels = Array.from(
				{ length: playerCount },
				(_, idx) => userCharacters[idx]?.level ?? partyLevel
			);
			partyLevel = playerLevels[0] ?? 1;
			customLevelsMode = playerLevels.some((l) => l !== playerLevels[0]);
		}
		offset = 0;
		syncTrackerCombatants({ preserveExisting: true });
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
		syncTrackerCombatants({ preserveExisting: true });
		void refreshDifficulty();
	}

	function handleChangeUniformLevel(nextLevel: number) {
		const level = Math.max(1, Math.min(25, nextLevel));
		partyLevel = level;
		playerLevels = Array.from({ length: playerCount }, () => level);
		syncTrackerCombatants({ preserveExisting: true });
		void refreshDifficulty();
	}

	function handleChangeIndividualLevel(index: number, nextLevel: number) {
		const level = Math.max(1, Math.min(25, nextLevel));
		const next = [...playerLevels];
		next[index] = level;
		playerLevels = next;
		partyLevel = Math.round(next.reduce((a, b) => a + b, 0) / next.length);
		syncTrackerCombatants({ preserveExisting: true });
		void refreshDifficulty();
	}

	function handleAddMonster(monster: BuilderMonsterEntry) {
		monsterCache = { ...monsterCache, [monster.id]: monster };
		const existingIdx = roster.findIndex((r) => r.monster_id === monster.id);
		if (existingIdx >= 0) {
			if (roster[existingIdx].count >= MAX_MONSTER_COUNT) return;
			roster[existingIdx].count = Math.min(MAX_MONSTER_COUNT, roster[existingIdx].count + 1);
		} else {
			roster.push({
				monster_id: monster.id,
				count: 1,
				custom_name: null,
				notes: null,
				monster
			});
		}
		syncTrackerCombatants({ preserveExisting: true });
		void refreshDifficulty();
	}

	function handleUpdateMonsterCount(monsterId: number, nextCount: number) {
		const normalizedCount = Math.min(MAX_MONSTER_COUNT, Math.trunc(nextCount));
		if (normalizedCount <= 0) {
			const item = roster.find((r) => r.monster_id === monsterId);
			if (!item) return;
			pendingConfirm = {
				kind: 'remove_roster_monster',
				monsterId,
				name: item.monster?.name ?? `Monster #${item.monster_id}`,
				count: item.count,
				customName: item.custom_name?.trim() || null
			};
			confirmDialogOpen = true;
			return;
		}
		const item = roster.find((r) => r.monster_id === monsterId);
		if (item) item.count = normalizedCount;
		syncTrackerCombatants({ preserveExisting: true });
		void refreshDifficulty();
	}

	function confirmRemoveRosterMonster(monsterId: number) {
		roster = roster.filter((r) => r.monster_id !== monsterId);
		syncTrackerCombatants({ preserveExisting: true });
		void refreshDifficulty();
	}

	function handleUpdateMonsterCustomName(monsterId: number, customName: string) {
		const item = roster.find((r) => r.monster_id === monsterId);
		if (item) {
			item.custom_name = customName;
			syncTrackerCombatants({ preserveExisting: true });
		}
	}

	async function handleSaveEncounter(): Promise<EncounterRecord | null> {
		if (serverStatus.offline) {
			toast.error('Cannot save encounters while the server is offline.');
			return null;
		}
		if (!authState.isAuthenticated) {
			authState.openSheet('sign-in');
			return null;
		}
		invalidatePendingEncounterLoads();
		const expectedUserId = getActiveUserId();
		const signal = workspaceController?.signal;
		const startSelectionRev = encounterSelectionRevision;
		const startEncounterId = encounterId;
		const requestSnapshot = captureEncounterRequestSnapshot();
		stateRevision += 1;
		const startStateRevision = stateRevision;
		const startLocalEditRev = localStateEditRevision;
		savingEncounter = true;

		try {
			const monsterPayload = roster.map((r) => ({
				monster_id: r.monster_id,
				count: Math.min(MAX_MONSTER_COUNT, Math.max(1, r.count)),
				custom_name: r.custom_name?.trim() || null,
				notes: r.notes?.trim() || null
			}));

			if (startEncounterId) {
				const targetId = startEncounterId;
				const saved = await updateEncounterApi(
					targetId,
					{
						name: encounterName.trim() || 'Untitled Encounter',
						summary: encounterSummary,
						player_count: playerCount,
						player_levels: playerLevels,
						monsters: monsterPayload,
						state: {
							...stateData,
							revision: startStateRevision
						}
					},
					signal
				);
				if (
					signal?.aborted ||
					!isSameAccount(expectedUserId) ||
					encounterSelectionRevision !== startSelectionRev ||
					encounterId !== targetId
				) {
					return null;
				}
				applyEncounterRecord(saved, {
					preserveLocalState: localStateEditRevision !== startLocalEditRev,
					requestSnapshot
				});
				await refreshSavedEncounters();
				if (
					signal?.aborted ||
					!isSameAccount(expectedUserId) ||
					encounterSelectionRevision !== startSelectionRev ||
					encounterId !== targetId
				) {
					return null;
				}
				toast.success('Encounter saved.');
				return saved;
			} else {
				const localStateSnapshot: EncounterStateData = {
					...stateData,
					revision: startStateRevision,
					combatants: stateData.combatants.map((c) => ({
						...c,
						conditions: [...c.conditions]
					})),
					log: [...stateData.log]
				};
				const created = await createEncounterApi(
					{
						name: encounterName.trim() || 'Untitled Encounter',
						summary: encounterSummary,
						player_count: playerCount,
						player_levels: playerLevels,
						campaign_id: selectedCampaignId,
						monsters: monsterPayload
					},
					signal
				);
				if (
					signal?.aborted ||
					!isSameAccount(expectedUserId) ||
					encounterSelectionRevision !== startSelectionRev ||
					encounterId !== startEncounterId
				) {
					return null;
				}

				// Retain created encounter ID immediately so retries update the same encounter
				encounterId = created.id;
				syncUrl();

				try {
					const persistedState = await updateEncounterStateApi(
						created.id,
						localStateSnapshot,
						signal
					);
					if (
						signal?.aborted ||
						!isSameAccount(expectedUserId) ||
						encounterSelectionRevision !== startSelectionRev ||
						encounterId !== created.id
					) {
						return null;
					}
					const mergedRecord: EncounterRecord = {
						...created,
						state: persistedState
					};
					applyEncounterRecord(mergedRecord, {
						preserveLocalState: localStateEditRevision !== startLocalEditRev,
						requestSnapshot
					});
					await refreshSavedEncounters();
					if (
						signal?.aborted ||
						!isSameAccount(expectedUserId) ||
						encounterSelectionRevision !== startSelectionRev ||
						encounterId !== created.id
					) {
						return null;
					}
					toast.success('Encounter saved.');
					return mergedRecord;
				} catch (stateErr) {
					if (stateErr instanceof DOMException && stateErr.name === 'AbortError') return null;
					if (
						signal?.aborted ||
						!isSameAccount(expectedUserId) ||
						encounterSelectionRevision !== startSelectionRev ||
						encounterId !== created.id
					) {
						return null;
					}
					applyEncounterRecord(created, {
						preserveLocalState: true,
						requestSnapshot
					});
					if (localStateEditRevision === startLocalEditRev) {
						stateData = localStateSnapshot;
					}
					await refreshSavedEncounters();
					if (
						signal?.aborted ||
						!isSameAccount(expectedUserId) ||
						encounterSelectionRevision !== startSelectionRev ||
						encounterId !== created.id
					) {
						return null;
					}
					toast.error(
						stateErr instanceof Error
							? stateErr.message
							: 'Encounter created, but failed to save combat state.'
					);
					return null;
				}
			}
		} catch (err) {
			if (err instanceof DOMException && err.name === 'AbortError') return null;
			if (
				signal?.aborted ||
				!isSameAccount(expectedUserId) ||
				encounterSelectionRevision !== startSelectionRev
			) {
				return null;
			}
			toast.error(err instanceof Error ? err.message : 'Failed to save encounter.');
			return null;
		} finally {
			if (isSameAccount(expectedUserId)) {
				savingEncounter = false;
			}
		}
	}

	function handleNewEncounter() {
		invalidatePendingEncounterLoads();
		encounterSelectionRevision += 1;
		encounterId = null;
		encounterName = 'New Tactical Encounter';
		encounterSummary = '';
		roster = [];
		difficulty = createEmptyDifficulty(playerCount, playerLevels);
		stateRevision += 1;
		localStateEditRevision += 1;
		stateData = {
			status: 'building',
			round_number: 1,
			active_turn_index: 0,
			combatants: buildCombatantsFromRoster([], getPartyCharacters(), { rollInitiative: false }),
			log: []
		};
		activeTab = 'builder';
		syncUrl();
	}

	function requestDeleteEncounter() {
		if (!encounterId) return;
		const totalFoes = roster.reduce((acc, item) => acc + item.count, 0);
		pendingConfirm = {
			kind: 'delete_encounter',
			id: encounterId,
			name: encounterName.trim() || 'Saved Encounter',
			foeCount: totalFoes
		};
		confirmDialogOpen = true;
	}

	async function handleDeleteEncounter(targetId: string) {
		invalidatePendingEncounterLoads();
		encounterSelectionRevision += 1;
		const expectedUserId = getActiveUserId();
		const signal = workspaceController?.signal;
		try {
			await deleteEncounterApi(targetId, signal);
			if (signal?.aborted || !isSameAccount(expectedUserId)) return;
			if (encounterId === targetId) {
				handleNewEncounter();
			}
			await refreshSavedEncounters();
			if (signal?.aborted || !isSameAccount(expectedUserId)) return;
			toast.success('Encounter deleted.');
		} catch (err) {
			if (err instanceof DOMException && err.name === 'AbortError') return;
			if (!isSameAccount(expectedUserId)) return;
			toast.error(err instanceof Error ? err.message : 'Failed to delete encounter.');
		}
	}

	async function handleLoadEncounter(id: string) {
		invalidatePendingEncounterLoads();
		encounterSelectionRevision += 1;
		const rev = loadEncounterRevision;
		const expectedUserId = getActiveUserId();
		const controller = new AbortController();
		loadEncounterController = controller;
		try {
			const record = await fetchEncounterById(id, controller.signal);
			if (
				controller.signal.aborted ||
				rev !== loadEncounterRevision ||
				!isSameAccount(expectedUserId)
			) {
				return;
			}
			applyEncounterRecord(record);
		} catch (err) {
			if (err instanceof DOMException && err.name === 'AbortError') return;
			if (rev !== loadEncounterRevision || !isSameAccount(expectedUserId)) return;
			toast.error(err instanceof Error ? err.message : 'Failed to load encounter.');
		} finally {
			if (loadEncounterController === controller) {
				loadEncounterController = null;
			}
		}
	}

	function populateLocalTracker(rollInit: boolean) {
		const combatants = buildCombatantsFromRoster(roster, getPartyCharacters(), {
			rollInitiative: rollInit
		});
		stateRevision += 1;
		localStateEditRevision += 1;
		stateData = {
			...stateData,
			status: 'active',
			round_number: 1,
			active_turn_index: 0,
			combatants
		};
	}

	async function handleLaunchTracker() {
		const expectedUserId = getActiveUserId();
		const signal = workspaceController?.signal;
		const startSelectionRev = encounterSelectionRevision;
		const strategy = resolveTrackerLaunchStrategy({
			combatantCount: stateData.combatants.length,
			status: stateData.status,
			isAuthenticated: authState.isAuthenticated,
			isOffline: serverStatus.offline
		});

		if (strategy === 'local_only') {
			populateLocalTracker(true);
		} else if (strategy === 'save_and_start_cloud') {
			const startLocalEditRev = localStateEditRevision;
			const saved = await handleSaveEncounter();
			if (
				shouldAbortAfterAsyncTrackerStep({
					aborted: Boolean(signal?.aborted),
					sameAccount: isSameAccount(expectedUserId),
					selectionChanged: encounterSelectionRevision !== startSelectionRev,
					localEditChanged: localStateEditRevision !== startLocalEditRev
				})
			) {
				return;
			}
			if (saved && saved.id) {
				const targetEncounterId = saved.id;
				stateRevision += 1;
				const startRev = stateRevision;
				const startStartLocalEditRev = localStateEditRevision;
				try {
					const startedState = await startEncounterStateApi(
						targetEncounterId,
						{
							include_campaign_characters: true,
							roll_initiative: true,
							revision: startRev
						},
						signal
					);
					if (
						shouldAbortAfterAsyncTrackerStep({
							aborted: Boolean(signal?.aborted),
							sameAccount: isSameAccount(expectedUserId),
							selectionChanged: encounterSelectionRevision !== startSelectionRev,
							localEditChanged: localStateEditRevision !== startStartLocalEditRev,
							encounterIdMismatch: encounterId !== targetEncounterId
						})
					) {
						return;
					}
					const hasChars = startedState.combatants.some((c) => c.type === 'character');
					stateRevision = Math.max(stateRevision, startedState.revision ?? 0) + 1;
					stateData = hasChars
						? startedState
						: {
								...startedState,
								combatants: syncCombatantsWithPartyAndRoster(
									startedState.combatants,
									roster,
									getPartyCharacters(),
									{ rollInitiative: true, preserveExisting: false }
								)
							};
				} catch (err) {
					if (err instanceof DOMException && err.name === 'AbortError') return;
					if (
						shouldAbortAfterAsyncTrackerStep({
							aborted: Boolean(signal?.aborted),
							sameAccount: isSameAccount(expectedUserId),
							selectionChanged: encounterSelectionRevision !== startSelectionRev,
							localEditChanged: localStateEditRevision !== startStartLocalEditRev,
							encounterIdMismatch: encounterId !== targetEncounterId
						})
					) {
						return;
					}
					populateLocalTracker(true);
				}
			} else {
				populateLocalTracker(true);
			}
		}
		if (
			signal?.aborted ||
			!isSameAccount(expectedUserId) ||
			encounterSelectionRevision !== startSelectionRev
		) {
			return;
		}
		activeTab = 'tracker';
		syncUrl();
	}

	async function persistStateIfSaved() {
		if (!encounterId) return;
		const targetEncounterId = encounterId;
		const startSelectionRev = encounterSelectionRevision;
		stateRevision += 1;
		const startStateRevision = stateRevision;
		const startLocalEditRev = localStateEditRevision;
		const expectedUserId = getActiveUserId();
		const signal = workspaceController?.signal;
		savingState = true;
		try {
			const updated = await updateEncounterStateApi(
				targetEncounterId,
				{
					...stateData,
					revision: startStateRevision
				},
				signal
			);
			if (
				signal?.aborted ||
				!isSameAccount(expectedUserId) ||
				encounterSelectionRevision !== startSelectionRev ||
				encounterId !== targetEncounterId
			) {
				return;
			}
			if (localStateEditRevision === startLocalEditRev) {
				stateRevision = Math.max(stateRevision, updated.revision ?? startStateRevision);
				stateData = updated;
			}
			toast.success('Combat state saved.');
		} catch (err) {
			if (err instanceof DOMException && err.name === 'AbortError') return;
			if (
				signal?.aborted ||
				!isSameAccount(expectedUserId) ||
				encounterSelectionRevision !== startSelectionRev ||
				encounterId !== targetEncounterId
			) {
				return;
			}
			toast.error(err instanceof Error ? err.message : 'Failed to save combat state.');
		} finally {
			if (isSameAccount(expectedUserId)) {
				savingState = false;
			}
		}
	}

	function handleUpdateCombatant(
		instanceId: string,
		updater: (c: CombatantInstance) => CombatantInstance
	) {
		stateRevision += 1;
		localStateEditRevision += 1;
		stateData = {
			...stateData,
			combatants: stateData.combatants.map((c) => (c.instance_id === instanceId ? updater(c) : c))
		};
	}

	function requestRemoveCombatant(instanceId: string) {
		const target = stateData.combatants.find((c) => c.instance_id === instanceId);
		if (!target) return;
		pendingConfirm = {
			kind: 'remove_combatant',
			instanceId,
			name: target.name,
			type: target.type
		};
		confirmDialogOpen = true;
	}

	function handleRemoveCombatant(instanceId: string) {
		const activeId = stateData.combatants[stateData.active_turn_index]?.instance_id;
		const next = stateData.combatants.filter((c) => c.instance_id !== instanceId);
		const preservedIdx =
			activeId && activeId !== instanceId ? next.findIndex((c) => c.instance_id === activeId) : -1;
		const clampedTurn =
			preservedIdx >= 0
				? preservedIdx
				: Math.max(0, Math.min(stateData.active_turn_index, Math.max(0, next.length - 1)));
		stateRevision += 1;
		localStateEditRevision += 1;
		stateData = {
			...stateData,
			combatants: next,
			active_turn_index: clampedTurn
		};
	}

	function requestRebuildFromRoster(rollInit: boolean) {
		if (stateData.combatants.length === 0) {
			executeRebuildFromRoster(rollInit);
			return;
		}
		pendingConfirm = {
			kind: 'reset_tracker_roster',
			rollInit,
			combatantCount: stateData.combatants.length,
			roundNumber: stateData.round_number
		};
		confirmDialogOpen = true;
	}

	function executeRebuildFromRoster(rollInit: boolean) {
		populateLocalTracker(rollInit);
		if (encounterId) {
			const targetEncounterId = encounterId;
			const expectedUserId = getActiveUserId();
			const startSelectionRev = encounterSelectionRevision;
			const startRev = stateRevision;
			const startLocalEditRev = localStateEditRevision;
			const signal = workspaceController?.signal;
			void startEncounterStateApi(
				targetEncounterId,
				{
					include_campaign_characters: true,
					roll_initiative: rollInit,
					revision: startRev
				},
				signal
			)
				.then((res) => {
					if (
						signal?.aborted ||
						!isSameAccount(expectedUserId) ||
						encounterSelectionRevision !== startSelectionRev ||
						encounterId !== targetEncounterId ||
						localStateEditRevision !== startLocalEditRev
					) {
						return;
					}
					stateRevision = Math.max(stateRevision, res.revision ?? 0) + 1;
					stateData = {
						...res,
						combatants: syncCombatantsWithPartyAndRoster(
							res.combatants,
							roster,
							getPartyCharacters(),
							{ rollInitiative: rollInit, preserveExisting: false }
						)
					};
				})
				.catch((err) => {
					if (err instanceof DOMException && err.name === 'AbortError') return;
					if (
						signal?.aborted ||
						!isSameAccount(expectedUserId) ||
						encounterSelectionRevision !== startSelectionRev ||
						encounterId !== targetEncounterId ||
						localStateEditRevision !== startLocalEditRev
					) {
						return;
					}
					toast.error(err instanceof Error ? err.message : 'Failed to reset encounter state.');
				});
		}
	}

	async function handleConfirmEncounterAction() {
		const action = pendingConfirm;
		if (!action) return;
		if (action.kind === 'delete_encounter') {
			await handleDeleteEncounter(action.id);
		} else if (action.kind === 'remove_roster_monster') {
			confirmRemoveRosterMonster(action.monsterId);
		} else if (action.kind === 'remove_combatant') {
			handleRemoveCombatant(action.instanceId);
		} else if (action.kind === 'reset_tracker_roster') {
			executeRebuildFromRoster(action.rollInit);
		}
		confirmDialogOpen = false;
		pendingConfirm = null;
	}

	function handleAddCustomCombatant(custom: {
		name: string;
		type: 'monster' | 'character' | 'custom';
		initiative: number;
		hp_max: number;
		mp_max: number;
	}) {
		const activeId = stateData.combatants[stateData.active_turn_index]?.instance_id;
		const instance: CombatantInstance = {
			instance_id: `custom-${Date.now()}-${Math.floor(Math.random() * 1000)}`,
			type: custom.type,
			name: custom.name,
			initiative: custom.initiative,
			init_die: 'd8',
			init_modifier: 0,
			agi: 0,
			hp_current: custom.hp_max,
			hp_max: custom.hp_max,
			mp_current: custom.mp_max,
			mp_max: custom.mp_max,
			conditions: [],
			notes: '',
			is_defeated: false
		};
		const sorted = sortCombatantsByInitiative([...stateData.combatants, instance]);
		const nextTurnIdx = activeId
			? Math.max(
					0,
					sorted.findIndex((c) => c.instance_id === activeId)
				)
			: stateData.active_turn_index;
		stateRevision += 1;
		localStateEditRevision += 1;
		stateData = {
			...stateData,
			status: 'active',
			combatants: sorted,
			active_turn_index: nextTurnIdx
		};
	}

	async function initFromUrl() {
		if (typeof window === 'undefined') return;
		const expectedUserId = getActiveUserId();
		workspaceController?.abort();
		const controller = new AbortController();
		workspaceController = controller;

		const params = new URLSearchParams(window.location.search);
		const urlEncounterId = params.get('id');
		const urlCampaignId = params.get('campaign_id');
		const urlMode = params.get('mode');

		if (urlMode === 'tracker') {
			activeTab = 'tracker';
		}

		try {
			await characterVault.init();
			if (
				controller.signal.aborted ||
				workspaceController !== controller ||
				!isSameAccount(expectedUserId)
			) {
				return;
			}

			let booksErrorMessage: string | null = null;
			const booksPromise = fetchBooks(controller.signal).catch((err): BookSource[] => {
				if (err instanceof DOMException && err.name === 'AbortError') {
					throw err;
				}
				if (!isOfflineError(err) && !serverStatus.offline) {
					booksErrorMessage = err instanceof Error ? err.message : 'Failed to load source books.';
				}
				return [];
			});

			const [loadedBooks, loadedCampaigns, loadedUserCharacters] = await Promise.all([
				booksPromise,
				expectedUserId
					? fetchCampaigns(true, controller.signal).catch(() => [] as CampaignRecord[])
					: Promise.resolve([] as CampaignRecord[]),
				expectedUserId
					? fetchUserCharacters(controller.signal).catch(() => [] as CharacterRecord[])
					: Promise.resolve([] as CharacterRecord[])
			]);
			if (
				controller.signal.aborted ||
				workspaceController !== controller ||
				!isSameAccount(expectedUserId)
			) {
				return;
			}
			books = loadedBooks;
			if (booksErrorMessage) {
				selectedSourceId = '';
				toast.error(booksErrorMessage);
			}
			campaigns = loadedCampaigns;
			userCharacters = loadedUserCharacters;

			const fallbackPartyLevels =
				loadedUserCharacters.length > 0
					? loadedUserCharacters.map((c) => c.level)
					: characterVault.visibleEnvelopes.map((e) => e.record.level);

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
			} else if (!urlEncounterId && fallbackPartyLevels.length > 0) {
				playerCount = Math.max(playerCount, fallbackPartyLevels.length);
				playerLevels = Array.from(
					{ length: playerCount },
					(_, idx) => fallbackPartyLevels[idx] ?? partyLevel
				);
				partyLevel = playerLevels[0] ?? 1;
				customLevelsMode = playerLevels.some((l) => l !== playerLevels[0]);
			}

			if (!urlEncounterId) {
				syncTrackerCombatants({ preserveExisting: false, isLocalEdit: false });
				void refreshDifficulty();
			}

			await Promise.all([
				loadBestiary(),
				expectedUserId ? refreshSavedEncounters() : Promise.resolve(),
				expectedUserId && urlEncounterId ? handleLoadEncounter(urlEncounterId) : Promise.resolve()
			]);
		} catch (err) {
			if (err instanceof DOMException && err.name === 'AbortError') return;
			if (
				controller.signal.aborted ||
				workspaceController !== controller ||
				!isSameAccount(expectedUserId)
			) {
				return;
			}
			if (!isOfflineError(err) && !serverStatus.offline) {
				toast.error(err instanceof Error ? err.message : 'Failed to initialize encounter builder.');
			}
		}
	}

	afterNavigate(() => {
		if (!authState.isAuthenticated) return;
		const params = new URLSearchParams(window.location.search);
		const idParam = params.get('id');
		if (idParam && idParam !== encounterId) {
			void handleLoadEncounter(idParam);
		}
	});

	let lastAuthKey: string | null = null;

	function resetWorkspaceState() {
		invalidatePendingEncounterLoads();
		encounterSelectionRevision += 1;
		workspaceController?.abort();
		workspaceController = null;
		abortController?.abort();
		abortController = null;
		calcController?.abort();
		calcController = null;
		if (debounceTimer) {
			clearTimeout(debounceTimer);
			debounceTimer = null;
		}
		activeTab = 'builder';
		encounterId = null;
		encounterName = 'New Tactical Encounter';
		encounterSummary = '';
		selectedCampaignId = null;
		playerCount = 4;
		partyLevel = 1;
		playerLevels = [1, 1, 1, 1];
		customLevelsMode = false;
		roster = [];
		monsters = [];
		monsterCache = {};
		books = [];
		campaigns = [];
		userCharacters = [];
		savedEncounters = [];
		difficulty = createEmptyDifficulty(4, [1, 1, 1, 1]);
		stateRevision += 1;
		localStateEditRevision += 1;
		stateData = {
			status: 'building',
			round_number: 1,
			active_turn_index: 0,
			combatants: buildCombatantsFromRoster(
				[],
				buildPartyCharacters({ playerCount: 4, playerLevels: [1, 1, 1, 1], partyLevel: 1 })
			),
			log: []
		};
		savingEncounter = false;
		savingState = false;
		mobileRosterOpen = false;
		inspectMonsterSheetOpen = false;
		inspectMonsterEntry = null;
		loadingBestiary = false;
		bestiaryOffline = false;
	}

	$effect(() => {
		if (!authState.initialized) return;
		const authKey = authState.user?.id ?? '__local__';
		if (authKey !== lastAuthKey) {
			lastAuthKey = authKey;
			resetWorkspaceState();
			void initFromUrl();
		}
	});

	onMount(() => {
		isMounted = true;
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
		return () => {
			isMounted = false;
			invalidatePendingEncounterLoads();
			workspaceController?.abort();
			workspaceController = null;
			abortController?.abort();
			abortController = null;
			calcController?.abort();
			calcController = null;
			if (debounceTimer) {
				clearTimeout(debounceTimer);
				debounceTimer = null;
			}
			mediaQuery.removeEventListener('change', handleMediaChange);
		};
	});
</script>

<svelte:head>
	<title>{encounterName} — Last Arc Encounter Builder & Tracker</title>
</svelte:head>

<main class="mx-auto flex w-full max-w-7xl min-w-0 flex-col gap-5 px-4 py-6 sm:px-6">
	<!-- Page Header + Mode Switcher -->
	<div class="flex flex-wrap items-center justify-between gap-3">
		<div class="flex flex-col gap-0.5">
			<div class="flex flex-wrap items-center gap-2">
				<h1 class="text-xl font-bold tracking-tight sm:text-2xl">
					Encounter Architect & Combat Tracker
				</h1>
				<Badge variant="secondary">Last Arc Tactics</Badge>
			</div>
			<p class="text-xs text-muted-foreground sm:text-sm">
				Build balanced encounters using Last Arc APL &amp; CR/3 rules, then track initiative, HP,
				MP, and status conditions live.
			</p>
		</div>

		<Tabs.Root
			class="w-full sm:w-auto"
			value={activeTab}
			onValueChange={(val) => {
				if (val === 'builder' || val === 'tracker') {
					activeTab = val;
					syncUrl();
				}
			}}
		>
			<Tabs.List class="grid w-full grid-cols-2 sm:inline-flex sm:w-fit">
				<Tabs.Trigger value="builder" class="min-w-0 gap-1.5 px-2.5 sm:px-4">
					<HugeiconsIcon icon={Sword01Icon} strokeWidth={2} class="size-4 shrink-0" />
					<span class="truncate sm:hidden">Builder</span>
					<span class="hidden sm:inline">Encounter Builder</span>
				</Tabs.Trigger>
				<Tabs.Trigger value="tracker" class="min-w-0 gap-1.5 px-2.5 sm:px-4">
					<HugeiconsIcon icon={PlayIcon} strokeWidth={2} class="size-4 shrink-0" />
					<span class="truncate sm:hidden">Tracker</span>
					<span class="hidden sm:inline">Live Combat Tracker</span>
					{#if stateData.combatants.length > 0}
						<Badge variant="default" class="ms-1 shrink-0 px-1.5 py-0 text-[10px]">
							{stateData.combatants.length}
						</Badge>
					{/if}
				</Tabs.Trigger>
			</Tabs.List>
		</Tabs.Root>
	</div>

	<!-- Main Workspace -->
	{#if !authState.initialized}
		<Card.Root class="flex items-center justify-center py-16">
			<Spinner class="size-8 text-primary" />
		</Card.Root>
	{:else}
		{#if !authState.isAuthenticated}
			<Alert.Root>
				<HugeiconsIcon icon={serverStatus.offline ? CloudOffIcon : Login01Icon} strokeWidth={2} />
				<Alert.Title>
					{serverStatus.offline
						? 'Offline Local Mode — Encounter Architect & Combat Tracker'
						: 'Guest / Local Preview Mode'}
				</Alert.Title>
				<Alert.Description class="flex flex-wrap items-center justify-between gap-2">
					<span>
						{#if serverStatus.offline}
							Party combatants can use your locally stored characters ({characterVault.localCount} in
							browser vault) and local APL rules. Bestiary lookup and cloud encounter saving resume when
							the server reconnects.
						{:else}
							Browse the bestiary, balance encounters, and run the Live Combat Tracker with your
							local vault characters. Sign in to save encounters or link campaigns.
						{/if}
					</span>
					<div class="flex flex-wrap items-center gap-2">
						{#if serverStatus.offline}
							<Button variant="outline" size="xs" href={resolve('/characters')}>
								<HugeiconsIcon icon={HardDriveIcon} strokeWidth={2} data-icon="inline-start" />
								<span>Local Characters</span>
							</Button>
							<Button
								variant="outline"
								size="xs"
								disabled={serverStatus.checking}
								onclick={async () => {
									const online = await serverStatus.checkConnection();
									if (online) {
										await authState.refreshSession();
										await initFromUrl();
									}
								}}
							>
								<HugeiconsIcon icon={RefreshIcon} strokeWidth={2} data-icon="inline-start" />
								<span>Retry</span>
							</Button>
						{:else}
							<Button variant="default" size="xs" onclick={() => authState.openSheet('sign-in')}>
								<HugeiconsIcon icon={Login01Icon} strokeWidth={2} data-icon="inline-start" />
								<span>Sign In</span>
							</Button>
							<Button variant="outline" size="xs" onclick={() => authState.openSheet('sign-up')}>
								<span>Create Account</span>
							</Button>
						{/if}
					</div>
				</Alert.Description>
			</Alert.Root>
		{/if}

		<div class="flex min-w-0 flex-col gap-4">
			{#if activeTab === 'builder'}
				<!-- Party Configuration & Last Arc Difficulty Gauge -->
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
							syncTrackerCombatants({ preserveExisting: true });
							void refreshDifficulty();
						}
					}}
				/>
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
							onSaveEncounter={() => void handleSaveEncounter()}
							onNewEncounter={handleNewEncounter}
							onDeleteEncounter={requestDeleteEncounter}
							onLoadEncounter={(id) => void handleLoadEncounter(id)}
							onLaunchTracker={() => void handleLaunchTracker()}
							onInspectMonster={handleInspectMonster}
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
							offline={bestiaryOffline || serverStatus.offline}
							onRetry={() => void initFromUrl()}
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
							onToggleSortColumn={(field) => {
								if (sortBy === field) {
									sortOrder = sortOrder === 'asc' ? 'desc' : 'asc';
								} else {
									sortBy = field;
									sortOrder = 'asc';
								}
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
						stateRevision += 1;
						localStateEditRevision += 1;
						stateData = { ...stateData, ...next };
					}}
					onNextTurn={() => {
						const next = advanceTurn(stateData, 1);
						stateRevision += 1;
						localStateEditRevision += 1;
						stateData = { ...stateData, ...next };
					}}
					onRollAllInitiatives={() => {
						stateRevision += 1;
						localStateEditRevision += 1;
						stateData = {
							...stateData,
							combatants: rollAllInitiatives(stateData.combatants),
							active_turn_index: 0
						};
					}}
					onRebuildFromRoster={requestRebuildFromRoster}
					onUpdateCombatant={handleUpdateCombatant}
					onRemoveCombatant={requestRemoveCombatant}
					onAddCustomCombatant={handleAddCustomCombatant}
					onSortByInitiative={() => {
						stateRevision += 1;
						localStateEditRevision += 1;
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
				/>
			{/if}
		</div>
	{/if}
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
			onSaveEncounter={() => void handleSaveEncounter()}
			onNewEncounter={handleNewEncounter}
			onDeleteEncounter={requestDeleteEncounter}
			onLoadEncounter={(id) => void handleLoadEncounter(id)}
			onLaunchTracker={() => {
				mobileRosterOpen = false;
				void handleLaunchTracker();
			}}
			onInspectMonster={(monster) => {
				mobileRosterOpen = false;
				handleInspectMonster(monster);
			}}
		/>
	</Sheet.Content>
</Sheet.Root>

<CompendiumEntrySheet
	bind:open={inspectMonsterSheetOpen}
	type="monsters"
	entry={inspectMonsterEntry}
	sourceName={inspectMonsterSourceName}
/>

<ConfirmActionDialog
	bind:open={confirmDialogOpen}
	title={confirmDialogConfig.title}
	description={confirmDialogConfig.description}
	details={confirmDialogConfig.details}
	confirmLabel={confirmDialogConfig.confirmLabel}
	confirmingLabel={confirmDialogConfig.confirmingLabel}
	iconKind={confirmDialogConfig.iconKind}
	onConfirm={handleConfirmEncounterAction}
	onCancel={() => {
		pendingConfirm = null;
	}}
/>
