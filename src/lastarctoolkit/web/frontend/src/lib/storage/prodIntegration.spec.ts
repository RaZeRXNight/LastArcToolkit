import { describe, expect, it } from 'vitest';
import {
	calculateCharacterSheet,
	extractBuildDataFromRecord,
	getShieldBlockSummary,
	getWeaponAttackSummary,
	hasBuilderPayload,
	hydrateEquipmentFromCatalog
} from '#lib/characters/calculator.js';
import type { CharacterFullRecord, EquipageOption } from '#lib/characters/types.js';
import {
	CharacterVaultStore,
	isEnvelopeVisibleForUser,
	type CloudSyncTransport
} from './characterVault.svelte.js';
import {
	createLocalStorageAdapter,
	createMemoryVaultAdapter,
	createResilientVaultAdapter
} from './vaultDb.js';

function createMockStorage(): Storage {
	const map = new Map<string, string>();
	return {
		get length() {
			return map.size;
		},
		clear() {
			map.clear();
		},
		getItem(key: string) {
			return map.has(key) ? (map.get(key) ?? null) : null;
		},
		key(index: number) {
			return [...map.keys()][index] ?? null;
		},
		removeItem(key: string) {
			map.delete(key);
		},
		setItem(key: string, value: string) {
			map.set(key, String(value));
		}
	};
}

interface MultiAccountCloudMock {
	transport: CloudSyncTransport;
	records: Map<string, CharacterFullRecord>;
	setActiveUser(userId: string | null): void;
	setOnline(online: boolean): void;
	simulateRemoteEdit(characterId: string, patch: Partial<CharacterFullRecord>): void;
}

function createMultiAccountCloudMock(
	initialCloud: CharacterFullRecord[] = []
): MultiAccountCloudMock {
	const records = new Map<string, CharacterFullRecord>(initialCloud.map((r) => [r.id, r]));
	let activeUserId: string | null = 'prod-user-a';
	let online = true;
	let idCounter = 1;

	const transport: CloudSyncTransport = {
		isAuthenticated: () => activeUserId !== null,
		getUserId: () => activeUserId,
		async fetchCloudCharacters() {
			if (!online) throw new TypeError('Failed to fetch');
			if (!activeUserId) return [];
			return [...records.values()].filter((r) => r.user_id === activeUserId);
		},
		async createCloudCharacter(payload) {
			if (!online) throw new TypeError('Failed to fetch');
			const id = `cloud-new-${idCounter++}`;
			const now = new Date().toISOString();
			const rec: CharacterFullRecord = {
				id,
				user_id: activeUserId ?? 'local',
				name: payload.name,
				level: payload.level,
				race_id: payload.race_id ?? null,
				race_name: null,
				class_id: payload.class_id ?? null,
				class_name: null,
				max_hp: payload.max_hp ?? null,
				max_mp: payload.max_mp ?? null,
				init_bonus: payload.init_bonus ?? null,
				data: payload.data ?? {},
				campaigns: [],
				can_edit: true,
				created_at: now,
				updated_at: now
			};
			records.set(id, rec);
			return rec;
		},
		async updateCloudCharacter(characterId, payload) {
			if (!online) throw new TypeError('Failed to fetch');
			const prev = records.get(characterId);
			if (!prev) throw new Error('Character not found');
			const updated: CharacterFullRecord = {
				...prev,
				...payload,
				name: payload.name ?? prev.name,
				level: payload.level ?? prev.level,
				max_hp: payload.max_hp !== undefined ? payload.max_hp : prev.max_hp,
				max_mp: payload.max_mp !== undefined ? payload.max_mp : prev.max_mp,
				init_bonus: payload.init_bonus !== undefined ? payload.init_bonus : prev.init_bonus,
				data: payload.data ?? prev.data,
				updated_at: new Date(Date.now() + 5000).toISOString()
			};
			records.set(characterId, updated);
			return updated;
		},
		async deleteCloudCharacter(characterId) {
			if (!online) throw new TypeError('Failed to fetch');
			records.delete(characterId);
		},
		async assignToCampaign() {
			if (!online) throw new TypeError('Failed to fetch');
		}
	};

	return {
		transport,
		records,
		setActiveUser(userId: string | null) {
			activeUserId = userId;
		},
		setOnline(val: boolean) {
			online = val;
		},
		simulateRemoteEdit(characterId: string, patch: Partial<CharacterFullRecord>) {
			const prev = records.get(characterId);
			if (!prev) throw new Error(`Missing cloud character ${characterId}`);
			records.set(characterId, {
				...prev,
				...patch,
				updated_at: new Date(Date.now() + 60_000).toISOString()
			});
		}
	};
}

/** Realistic `main` (v1.0.0) builder character record: no `enabled_source_ids`, no `xp_current`, legacy equipment items */
function makeMainBuilderRecord(overrides: Partial<CharacterFullRecord> = {}): CharacterFullRecord {
	const t = '2026-11-01T12:00:00.000Z';
	return {
		id: 'main-uuid-builder-1',
		user_id: 'prod-user-a',
		name: 'Alden (Prod)',
		level: 4,
		race_id: 1,
		race_name: 'Hume',
		class_id: 2,
		class_name: 'Warrior',
		max_hp: 42,
		max_mp: 4,
		init_bonus: 'd8',
		data: {
			attribute_method: 'manual',
			base_attributes: { str: 16, vit: 12, agi: 10, int: 10, mnd: 10, chr: 8 },
			trained_skills: ['1-Handed', 'Athletics'],
			character_technicks: ['Shield Proficiency'],
			equipment: [
				{
					name: 'Greatsword',
					category: 'Swords',
					quantity: 1,
					equipped: true
				},
				{
					name: 'War-Door',
					category: 'Shields',
					quantity: 1,
					equipped: true
				}
			],
			play_state: { hp_current: 31, mp_current: 2, break_gauge: 1 }
		},
		campaigns: [{ campaign_id: 'camp-main-1', name: 'Main Campaign', active: true }],
		can_edit: true,
		created_at: t,
		updated_at: t,
		...overrides
	};
}

/** Realistic `main` (v1.0.0) quick-create character record: custom HP/MP/Init, no builder keys */
function makeMainQuickCreateRecord(
	overrides: Partial<CharacterFullRecord> = {}
): CharacterFullRecord {
	const t = '2026-11-02T12:00:00.000Z';
	return {
		id: 'main-uuid-quick-1',
		user_id: 'prod-user-a',
		name: 'Quick Ally (Prod)',
		level: 3,
		race_id: null,
		race_name: null,
		class_id: null,
		class_name: null,
		max_hp: 45,
		max_mp: 18,
		init_bonus: 'd6',
		data: {
			play_state: { hp_current: 38, mp_current: 12 }
		},
		campaigns: [{ campaign_id: 'camp-main-1', name: 'Main Campaign', active: true }],
		can_edit: true,
		created_at: t,
		updated_at: t,
		...overrides
	};
}

describe('Main (v1.0.0) Prod -> Local-First Integration', () => {
	it('seamlessly migrates an existing main cloud user into an empty browser vault without duplicates or conflicts', async () => {
		const cloud = createMultiAccountCloudMock([
			makeMainBuilderRecord(),
			makeMainQuickCreateRecord()
		]);
		const vault = new CharacterVaultStore(createMemoryVaultAdapter(), cloud.transport);

		const firstSync = await vault.syncWithCloud({ pushLocalOnly: false });
		expect(firstSync.pulled).toBe(2);
		expect(firstSync.pushed).toBe(0);
		expect(firstSync.conflicts).toHaveLength(0);
		expect(vault.localCount).toBe(2);
		expect(vault.backedUpCount).toBe(2);

		// Repeated sync is a clean no-op with zero duplicate entries
		const secondSync = await vault.syncWithCloud({ pushLocalOnly: false });
		expect(secondSync.pulled).toBe(0);
		expect(secondSync.pushed).toBe(0);
		expect(vault.localCount).toBe(2);
	});

	it('preserves main Quick-Create custom HP/MP/Init and avoids injecting builder keys during local-first edits and cloud sync', async () => {
		const quickRecord = makeMainQuickCreateRecord();
		const cloud = createMultiAccountCloudMock([quickRecord]);
		const vault = new CharacterVaultStore(createMemoryVaultAdapter(), cloud.transport);

		await vault.syncWithCloud({ pushLocalOnly: false });
		const env = vault.getByCloudId(quickRecord.id)!;
		expect(env).not.toBeNull();

		const build = extractBuildDataFromRecord(env.record);
		expect(build.is_quick_create).toBe(true);
		build.play_state = { ...build.play_state, hp_current: 22, mp_current: 9 };
		const sheet = calculateCharacterSheet(build);
		expect(sheet.stats.max_hp).toBe(45);
		expect(sheet.stats.max_mp).toBe(18);
		expect(sheet.stats.init_die).toBe('d6');

		const saved = await vault.saveBuildLocally({
			localId: env.localId,
			cloudId: env.cloudId,
			build,
			sheet,
			existingRecord: env.record
		});
		expect(saved.record.max_hp).toBe(45);
		expect(saved.record.max_mp).toBe(18);
		expect(saved.record.init_bonus).toBe('d6');
		expect(hasBuilderPayload(saved.record.data)).toBe(false);
		expect((saved.record.data.play_state as Record<string, unknown>).hp_current).toBe(22);

		await vault.backupCharacterToCloud(saved.localId);
		const cloudAfter = cloud.records.get(quickRecord.id)!;
		expect(cloudAfter.max_hp).toBe(45);
		expect(cloudAfter.max_mp).toBe(18);
		expect(cloudAfter.init_bonus).toBe('d6');
		expect(hasBuilderPayload(cloudAfter.data)).toBe(false);
	});

	it('isolates cloud-linked envelopes when switching between two accounts on a shared browser', async () => {
		const userAChar = makeMainBuilderRecord({ id: 'cloud-user-a-1', user_id: 'prod-user-a' });
		const userBChar = makeMainBuilderRecord({
			id: 'cloud-user-b-1',
			user_id: 'prod-user-b',
			name: 'Lyra (User B)'
		});
		const cloud = createMultiAccountCloudMock([userAChar, userBChar]);
		const vault = new CharacterVaultStore(createMemoryVaultAdapter(), cloud.transport);

		// User A signs in and syncs
		cloud.setActiveUser('prod-user-a');
		await vault.syncWithCloud({ pushLocalOnly: false });
		expect(vault.getByCloudId('cloud-user-a-1')?.syncStatus).toBe('synced');

		// User A signs out and User B signs in on the same browser
		cloud.setActiveUser('prod-user-b');
		const syncB = await vault.syncWithCloud({ pushLocalOnly: true });
		expect(syncB.pulled).toBe(1);
		expect(syncB.pushed).toBe(0);

		// User A's cloud character MUST NOT be detached into local_only or uploaded to User B
		const envA = vault.getByCloudId('cloud-user-a-1')!;
		expect(envA.cloudId).toBe('cloud-user-a-1');
		expect(envA.syncStatus).toBe('synced');
		expect(envA.record.user_id).toBe('prod-user-a');
		expect(cloud.records.size).toBe(2);

		// Roster visibility filter hides User A's cloud hero from User B, while keeping User B's hero visible
		const visibleForB = vault.envelopes.filter((env) =>
			isEnvelopeVisibleForUser(env, 'prod-user-b')
		);
		expect(visibleForB.map((e) => e.record.name)).toEqual(['Lyra (User B)']);
		expect(vault.visibleEnvelopes.map((e) => e.record.name)).toEqual(['Lyra (User B)']);
		expect(vault.localCount).toBe(1);
		expect(vault.backedUpCount).toBe(1);

		// Signing out by default retains the last signed-in user's (User B's) cached offline copy
		// while keeping User A's cloud hero strictly hidden
		cloud.setActiveUser(null);
		expect(vault.visibleEnvelopes.map((e) => e.record.name)).toEqual(['Lyra (User B)']);
		expect(vault.localCount).toBe(1);
		expect(vault.backedUpCount).toBe(1);

		// Clearing offline cloud copies (or enabling clear-on-sign-out on shared devices) hides all cloud copies
		const cleared = await vault.clearCachedCloudCopies();
		expect(cleared).toBe(1);
		expect(vault.visibleEnvelopes).toHaveLength(0);
		expect(vault.localCount).toBe(0);
		expect(vault.backedUpCount).toBe(0);
		expect(vault.buildVaultBackupBundle().characters).toHaveLength(0);
		vault.detachBrowserSync();
	});

	it('handles offline edits on a main cloud hero, mirror recovery, and clean cloud push on reconnect', async () => {
		const prodHero = makeMainBuilderRecord();
		const cloud = createMultiAccountCloudMock([prodHero]);
		const storage = createMockStorage();
		const primary = createMemoryVaultAdapter();
		const mirror = createLocalStorageAdapter(storage, { compact: true });
		const resilient = createResilientVaultAdapter({
			primary,
			mirror,
			memory: createMemoryVaultAdapter()
		});

		const vault = new CharacterVaultStore(resilient, cloud.transport);
		await vault.syncWithCloud({ pushLocalOnly: false });

		// Go offline and adjust HP locally
		cloud.setOnline(false);
		const env = vault.getByCloudId(prodHero.id)!;
		const build = extractBuildDataFromRecord(env.record);
		build.play_state = { ...build.play_state, hp_current: 14 };
		const sheet = calculateCharacterSheet(build);
		await vault.saveBuildLocally({
			localId: env.localId,
			cloudId: env.cloudId,
			build,
			sheet,
			existingRecord: env.record
		});

		// Simulate IndexedDB wipe / browser reload recovering from compact localStorage mirror
		await primary.clearCharacters();
		const reloadedVault = new CharacterVaultStore(
			createResilientVaultAdapter({
				primary: createMemoryVaultAdapter(),
				mirror: createLocalStorageAdapter(storage, { compact: true }),
				memory: createMemoryVaultAdapter()
			}),
			cloud.transport
		);
		await reloadedVault.init();
		const recovered = reloadedVault.getByCloudId(prodHero.id)!;
		expect(recovered.syncStatus).toBe('local_modified');
		expect((recovered.record.data.play_state as Record<string, unknown>).hp_current).toBe(14);

		// Reconnect and sync -> pushes back to original main UUID with zero duplicates
		cloud.setOnline(true);
		const syncRes = await reloadedVault.syncWithCloud({ pushLocalOnly: false });
		expect(syncRes.pushed).toBe(1);
		expect(syncRes.conflicts).toHaveLength(0);
		expect(cloud.records.size).toBe(1);
		expect(
			(cloud.records.get(prodHero.id)!.data.play_state as Record<string, unknown>).hp_current
		).toBe(14);
	});

	it('auto-pulls newer multi-device cloud edits when synced and preserves logged-out local-only heroes upon login', async () => {
		const prodHero = makeMainBuilderRecord();
		const cloud = createMultiAccountCloudMock([prodHero]);
		const vault = new CharacterVaultStore(createMemoryVaultAdapter(), cloud.transport);

		// User creates a local-only hero while logged out
		cloud.setActiveUser(null);
		const localHero = await vault.saveQuickLocalCharacter({
			name: 'Offline Scout',
			level: 2,
			max_hp: 26,
			max_mp: 6,
			init_bonus: 'd6'
		});
		expect(localHero.syncStatus).toBe('local_only');

		// User signs into their existing main account
		cloud.setActiveUser('prod-user-a');
		const firstSync = await vault.syncWithCloud({ pushLocalOnly: false });
		expect(firstSync.pulled).toBe(1);
		expect(firstSync.pushed).toBe(0);
		expect(vault.localCount).toBe(2);
		// Local-only hero remains local_only until explicitly backed up
		expect(vault.getByLocalId(localHero.localId)?.syncStatus).toBe('local_only');
		expect(cloud.records.size).toBe(1);

		// Another device updates the cloud hero -> sync refreshes the synced local copy automatically
		cloud.simulateRemoteEdit(prodHero.id, { level: 5, name: 'Alden (Level 5)' });
		const refreshSync = await vault.syncWithCloud({ pushLocalOnly: false });
		expect(refreshSync.pulled).toBe(1);
		expect(vault.getByCloudId(prodHero.id)?.record.name).toBe('Alden (Level 5)');
		expect(vault.getByCloudId(prodHero.id)?.record.level).toBe(5);
	});

	it('hydrates legacy main equipment items against the rulebook catalog for shield block and oversized 15+ Str rules', () => {
		const prodHero = makeMainBuilderRecord();
		const build = extractBuildDataFromRecord(prodHero);

		const catalog: EquipageOption[] = [
			{
				id: 101,
				source_id: 'book-1',
				name: 'Greatsword',
				category: 'Swords',
				size: 'Large',
				damage: '2d6',
				damage_type: 'Slashing',
				cost: '1,200',
				cost_value: 1200
			},
			{
				id: 102,
				source_id: 'book-1',
				name: 'War-Door',
				category: 'Shields',
				size: 'Large',
				attack_bonus: '+2',
				cost: '7,300',
				cost_value: 7300
			}
		];

		const hydrated = hydrateEquipmentFromCatalog(build.equipment, catalog);
		const sheet = calculateCharacterSheet({ ...build, equipment: hydrated });

		// STR 16 character wields both Large Greatsword (1H) and Large War-Door (1H) -> 0 free hands
		expect(sheet.equipment.free_hands).toBe(0);

		const gsAtk = getWeaponAttackSummary(sheet.equipment.equipped_weapons[0], sheet);
		expect(gsAtk.hands_required).toBe(1);
		expect(gsAtk.can_use_one_handed_with_str).toBe(true);
		expect(gsAtk.allowed_skills).toEqual(['1-Handed', '2-Handed']);

		const shdBlock = getShieldBlockSummary(sheet.equipment.equipped_shield!, sheet);
		expect(shdBlock.size_class).toBe('heavy');
		expect(shdBlock.shield_attack_bonus).toBe(2);
		expect(shdBlock.hands_required).toBe(1);
		expect(shdBlock.can_use_one_handed_with_str).toBe(true);
	});
});
