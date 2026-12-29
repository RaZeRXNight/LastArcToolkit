import { afterEach, describe, expect, it, vi } from 'vitest';
import { authState } from '#lib/auth/client.svelte.js';
import { calculateCharacterSheet, createDefaultBuildData } from '#lib/characters/calculator.js';
import type { CharacterFullRecord } from '#lib/characters/types.js';
import {
	createSingleCharacterExport,
	createVaultBackupBundle,
	mergeImportedCharacters,
	parseBackupPayload
} from './backup.js';
import {
	CharacterVaultStore,
	isEnvelopeVisibleForUser,
	type CloudSyncTransport
} from './characterVault.svelte.js';
import type { LocalCharacterEnvelope, VaultStorageAdapter } from './types.js';
import {
	createIndexedDbAdapter,
	createLocalStorageAdapter,
	createMemoryVaultAdapter,
	createResilientVaultAdapter,
	LS_CHARACTERS_KEY,
	LS_META_KEY,
	stripComputedForMirror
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

function createMockCloudTransport(initialCloud: CharacterFullRecord[] = []) {
	const records = new Map<string, CharacterFullRecord>(initialCloud.map((r) => [r.id, r]));
	let activeUserId: string | null = 'user-1';
	let idCounter = 1;

	const transport: CloudSyncTransport = {
		isAuthenticated: () => activeUserId !== null,
		getUserId: () => activeUserId,
		async fetchCloudCharacters() {
			if (!activeUserId) return [];
			return [...records.values()].filter((r) => r.user_id === activeUserId);
		},
		async createCloudCharacter(payload) {
			const id = `cloud-${idCounter++}`;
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
			const prev = records.get(characterId);
			if (!prev) throw new Error('Character not found');
			const updated: CharacterFullRecord = {
				...prev,
				...payload,
				name: payload.name ?? prev.name,
				level: payload.level ?? prev.level,
				data: payload.data ?? prev.data,
				updated_at: new Date(Date.now() + 5000).toISOString()
			};
			records.set(characterId, updated);
			return updated;
		},
		async deleteCloudCharacter(characterId) {
			records.delete(characterId);
		},
		async assignToCampaign() {
			// no-op for unit test
		}
	};

	return {
		transport,
		records,
		setAuthenticated(val: boolean) {
			activeUserId = val ? 'user-1' : null;
		},
		setActiveUser(userId: string | null) {
			activeUserId = userId;
		}
	};
}

describe('Offline-First Character Vault & Backups', () => {
	afterEach(() => {
		vi.restoreAllMocks();
	});
	it('saves and reloads builds locally with zero login', async () => {
		const adapter = createMemoryVaultAdapter();
		const mockCloud = createMockCloudTransport();
		mockCloud.setAuthenticated(false);

		const vault = new CharacterVaultStore(adapter, mockCloud.transport);
		await vault.init();

		const build = createDefaultBuildData();
		build.name = 'Vladmir';
		build.enabled_source_ids = ['book-core', 'book-atlas'];
		const sheet = calculateCharacterSheet(build);

		const saved = await vault.saveBuildLocally({ build, sheet });
		expect(saved.syncStatus).toBe('local_only');
		expect(saved.cloudId).toBeNull();
		expect(saved.record.name).toBe('Vladmir');
		expect((saved.record.data as Record<string, unknown>).enabled_source_ids).toEqual([
			'book-core',
			'book-atlas'
		]);

		// Reload into a fresh store instance backed by the same adapter
		const reloaded = new CharacterVaultStore(adapter, mockCloud.transport);
		await reloaded.init();
		expect(reloaded.envelopes).toHaveLength(1);
		expect(reloaded.getByAnyId(saved.localId)?.record.name).toBe('Vladmir');
	});

	it('persists enabled_source_ids updates for quick-create characters (subset, empty, and all)', async () => {
		const adapter = createMemoryVaultAdapter();
		const mockCloud = createMockCloudTransport();
		mockCloud.setAuthenticated(false);

		const vault = new CharacterVaultStore(adapter, mockCloud.transport);
		await vault.init();

		const build = createDefaultBuildData();
		build.name = 'Quick Hero';
		build.is_quick_create = true;
		build.enabled_source_ids = ['book-core'];

		const first = await vault.saveBuildLocally({
			build,
			sheet: calculateCharacterSheet(build)
		});
		expect((first.record.data as Record<string, unknown>).enabled_source_ids).toEqual([
			'book-core'
		]);

		// Restrict to zero sources
		build.enabled_source_ids = [];
		const emptySources = await vault.saveBuildLocally({
			localId: first.localId,
			build,
			sheet: calculateCharacterSheet(build),
			existingRecord: first.record
		});
		expect((emptySources.record.data as Record<string, unknown>).enabled_source_ids).toEqual([]);

		// Re-enable all sources (null)
		build.enabled_source_ids = null;
		const allSources = await vault.saveBuildLocally({
			localId: first.localId,
			build,
			sheet: calculateCharacterSheet(build),
			existingRecord: emptySources.record
		});
		expect((allSources.record.data as Record<string, unknown>).enabled_source_ids).toBeNull();
	});

	it('round-trips full .lastarc.json vault backup and single character export with merge deduplication', async () => {
		const adapter = createMemoryVaultAdapter();
		const mockCloud = createMockCloudTransport();
		mockCloud.setAuthenticated(false);

		const vault = new CharacterVaultStore(adapter, mockCloud.transport);
		const build = createDefaultBuildData();
		build.name = 'Ser Vaelen';
		const env = await vault.saveBuildLocally({
			build,
			sheet: calculateCharacterSheet(build)
		});

		const bundleJson = JSON.stringify(
			createVaultBackupBundle(vault.envelopes, {
				remember: true,
				sourceIds: ['book-1']
			})
		);
		const parsedVault = parseBackupPayload(bundleJson);
		expect(parsedVault.kind).toBe('vault');
		expect(parsedVault.characters).toHaveLength(1);
		expect(parsedVault.sourcesPreference?.sourceIds).toEqual(['book-1']);

		const singleJson = JSON.stringify(createSingleCharacterExport(env));
		const parsedSingle = parseBackupPayload(singleJson);
		expect(parsedSingle.kind).toBe('character');
		expect(parsedSingle.characters[0].record.name).toBe('Ser Vaelen');

		const merged = mergeImportedCharacters(vault.envelopes, parsedSingle.characters, 'merge');
		expect(merged.merged).toHaveLength(1);
		expect(merged.addedCount).toBe(0);
		expect(merged.updatedCount).toBe(1);
	});

	it('backs up local characters to cloud, pulls remote characters, and detects/resolves conflicts', async () => {
		const remoteOnly: CharacterFullRecord = {
			id: 'cloud-remote-1',
			user_id: 'user-1',
			name: 'Lyra Vane',
			level: 4,
			race_id: null,
			race_name: 'Half-Elven',
			class_id: null,
			class_name: 'Mage',
			max_hp: 26,
			max_mp: 38,
			init_bonus: 'd10',
			data: {},
			campaigns: [],
			can_edit: true,
			created_at: '2026-12-20T00:00:00.000Z',
			updated_at: '2026-12-20T00:00:00.000Z'
		};

		const adapter = createMemoryVaultAdapter();
		const mockCloud = createMockCloudTransport([remoteOnly]);
		const vault = new CharacterVaultStore(adapter, mockCloud.transport);

		const build = createDefaultBuildData();
		build.name = 'Kress';
		const localEnv = await vault.saveBuildLocally({
			build,
			sheet: calculateCharacterSheet(build)
		});

		// Sync pulls remoteOnly and pushes Kress
		const res = await vault.syncWithCloud({ pushLocalOnly: true });
		expect(res.pulled).toBe(1);
		expect(res.pushed).toBe(1);
		expect(res.conflicts).toHaveLength(0);
		expect(vault.envelopes).toHaveLength(2);
		const syncedKress = vault.getByLocalId(localEnv.localId)!;
		expect(syncedKress.cloudId).toBeTruthy();
		expect(syncedKress.syncStatus).toBe('synced');

		// Simulate conflict: modify Kress locally AND advance remote timestamp
		build.name = 'Kress (Local Edit)';
		await vault.saveBuildLocally({
			localId: syncedKress.localId,
			cloudId: syncedKress.cloudId,
			build,
			sheet: calculateCharacterSheet(build)
		});
		const remoteKress = mockCloud.records.get(syncedKress.cloudId!)!;
		mockCloud.records.set(syncedKress.cloudId!, {
			...remoteKress,
			name: 'Kress (Cloud Edit)',
			updated_at: new Date(Date.now() + 60_000).toISOString()
		});

		const sync2 = await vault.syncWithCloud();
		expect(sync2.conflicts).toHaveLength(1);
		expect(vault.getByLocalId(syncedKress.localId)?.syncStatus).toBe('cloud_conflict');

		// Resolve conflict via keep_both
		await vault.resolveConflict(syncedKress.localId, 'keep_both');
		expect(vault.conflicts).toHaveLength(0);
		expect(vault.envelopes).toHaveLength(3);
		expect(vault.envelopes.some((e) => e.record.name === 'Kress (Cloud Edit)')).toBe(true);
		expect(vault.envelopes.some((e) => e.record.name.includes('Local Copy'))).toBe(true);
	});

	it('recovers characters from the compact localStorage mirror when primary IndexedDB is wiped or fails transiently', async () => {
		const primaryStore = createMemoryVaultAdapter();
		let failPrimary = false;
		const flakyPrimary: VaultStorageAdapter = {
			getBackend: () => 'indexeddb',
			listCharacters: async () => {
				if (failPrimary) throw new Error('Transient IDB error');
				return primaryStore.listCharacters();
			},
			getCharacter: async (id) => {
				if (failPrimary) throw new Error('Transient IDB error');
				return primaryStore.getCharacter(id);
			},
			putCharacter: async (env) => {
				if (failPrimary) throw new Error('Transient IDB error');
				return primaryStore.putCharacter(env);
			},
			putCharacters: async (envs) => {
				if (failPrimary) throw new Error('Transient IDB error');
				return primaryStore.putCharacters(envs);
			},
			deleteCharacter: async (id) => {
				if (failPrimary) throw new Error('Transient IDB error');
				return primaryStore.deleteCharacter(id);
			},
			clearCharacters: async () => {
				if (failPrimary) throw new Error('Transient IDB error');
				return primaryStore.clearCharacters();
			},
			getMeta: async () => {
				if (failPrimary) throw new Error('Transient IDB error');
				return primaryStore.getMeta();
			},
			setMeta: async (patch) => {
				if (failPrimary) throw new Error('Transient IDB error');
				return primaryStore.setMeta(patch);
			}
		};

		const mockStorage = createMockStorage();
		const mirror = createLocalStorageAdapter(mockStorage, { compact: true });
		const resilient = createResilientVaultAdapter({
			primary: flakyPrimary,
			mirror,
			memory: createMemoryVaultAdapter()
		});

		const mockCloud = createMockCloudTransport();
		mockCloud.setAuthenticated(false);
		const vault = new CharacterVaultStore(resilient, mockCloud.transport);

		// 1. Save while IndexedDB is failing -> persists to compact localStorage mirror
		failPrimary = true;
		const build = createDefaultBuildData();
		build.name = 'Delita';
		const saved = await vault.saveBuildLocally({ build, sheet: calculateCharacterSheet(build) });
		expect(vault.storageBackend).toBe('localstorage');
		expect(stripComputedForMirror(saved).record.computed).toBeUndefined();

		// 2. Simulate page refresh when IndexedDB is healthy again (but empty):
		//    resilient adapter recovers Delita from mirror and backfills primary IndexedDB!
		failPrimary = false;
		const reloadedVault = new CharacterVaultStore(
			createResilientVaultAdapter({
				primary: flakyPrimary,
				mirror: createLocalStorageAdapter(mockStorage, { compact: true }),
				memory: createMemoryVaultAdapter()
			}),
			mockCloud.transport
		);
		await reloadedVault.init();
		expect(reloadedVault.storageBackend).toBe('indexeddb');
		expect(reloadedVault.envelopes).toHaveLength(1);
		expect(reloadedVault.envelopes[0].record.name).toBe('Delita');
		expect(await primaryStore.listCharacters()).toHaveLength(1);

		// 3. Simulate IndexedDB eviction while mirror remains intact -> still recovers on refresh
		await primaryStore.clearCharacters();
		expect(await primaryStore.listCharacters()).toHaveLength(0);
		await reloadedVault.init(true);
		expect(reloadedVault.envelopes).toHaveLength(1);
		expect(reloadedVault.envelopes[0].record.name).toBe('Delita');

		// 4. Explicit deletion removes from BOTH primary and mirror so it never resurrects
		await reloadedVault.deleteLocalCharacter(saved.localId);
		expect(await primaryStore.listCharacters()).toHaveLength(0);
		expect(await mirror.listCharacters()).toHaveLength(0);
		await reloadedVault.init(true);
		expect(reloadedVault.envelopes).toHaveLength(0);
	});

	it('retries vault init cleanly after a transient read failure instead of locking at empty', async () => {
		const backing = createMemoryVaultAdapter();
		const build = createDefaultBuildData();
		build.name = 'Agrias';
		const mockCloud = createMockCloudTransport();
		mockCloud.setAuthenticated(false);

		const seedVault = new CharacterVaultStore(backing, mockCloud.transport);
		await seedVault.saveBuildLocally({ build, sheet: calculateCharacterSheet(build) });

		let failNextRead = true;
		const flakyAdapter: VaultStorageAdapter = {
			...backing,
			async listCharacters() {
				if (failNextRead) {
					failNextRead = false;
					throw new Error('Temporary lock');
				}
				return backing.listCharacters();
			}
		};

		const store = new CharacterVaultStore(flakyAdapter, mockCloud.transport);
		await store.init();
		expect(store.initialized).toBe(false);
		expect(store.lastError).toContain('Temporary lock');

		// Next init call retries and succeeds!
		await store.init();
		expect(store.initialized).toBe(true);
		expect(store.lastError).toBeNull();
		expect(store.envelopes).toHaveLength(1);
		expect(store.envelopes[0].record.name).toBe('Agrias');
	});

	it('strictly isolates account-owned and cloud-linked envelopes from guests and other accounts', () => {
		const makeEnv = (
			overrides: Partial<LocalCharacterEnvelope> & { user_id: string; name: string }
		): LocalCharacterEnvelope => {
			const now = '2026-12-20T00:00:00.000Z';
			const localId = overrides.localId ?? `local-${overrides.name}`;
			const cloudId = overrides.cloudId ?? null;
			return {
				localId,
				cloudId,
				schemaVersion: 1,
				syncStatus: cloudId ? 'synced' : 'local_only',
				localUpdatedAt: now,
				cloudUpdatedAt: cloudId ? now : null,
				record: {
					id: cloudId ?? localId,
					user_id: overrides.user_id,
					name: overrides.name,
					level: 1,
					race_id: null,
					race_name: null,
					class_id: null,
					class_name: null,
					max_hp: 20,
					max_mp: 6,
					init_bonus: 'd8',
					data: {},
					campaigns: [],
					can_edit: true,
					created_at: now,
					updated_at: now
				}
			};
		};

		const guestLocal = makeEnv({ user_id: 'local', cloudId: null, name: 'Guest' });
		const cloudNoOwner = makeEnv({ user_id: 'local', cloudId: 'c-orphan', name: 'OrphanCloud' });
		const userACloud = makeEnv({ user_id: 'user-a', cloudId: 'c-a', name: 'UserACloud' });
		const userALocal = makeEnv({ user_id: 'user-a', cloudId: null, name: 'UserALocal' });
		const userBCloud = makeEnv({ user_id: 'user-b', cloudId: 'c-b', name: 'UserBCloud' });

		// Signed-out guest with no lastAuthenticatedUserId sees ONLY unowned local-only characters
		expect(isEnvelopeVisibleForUser(guestLocal, null)).toBe(true);
		expect(isEnvelopeVisibleForUser(cloudNoOwner, null)).toBe(false);
		expect(isEnvelopeVisibleForUser(userACloud, null)).toBe(false);
		expect(isEnvelopeVisibleForUser(userALocal, null)).toBe(false);
		expect(isEnvelopeVisibleForUser(userBCloud, null)).toBe(false);

		// Signed-out / offline user with lastAuthenticatedUserId = 'user-a' retains access to User A's
		// cached cloud/local copies and legacy cloud copies, while User B remains strictly hidden
		expect(isEnvelopeVisibleForUser(guestLocal, null, 'user-a')).toBe(true);
		expect(isEnvelopeVisibleForUser(cloudNoOwner, null, 'user-a')).toBe(true);
		expect(isEnvelopeVisibleForUser(userACloud, null, 'user-a')).toBe(true);
		expect(isEnvelopeVisibleForUser(userALocal, null, 'user-a')).toBe(true);
		expect(isEnvelopeVisibleForUser(userBCloud, null, 'user-a')).toBe(false);

		// User A sees own cloud/local heroes plus unowned guest local heroes, never User B
		expect(isEnvelopeVisibleForUser(guestLocal, 'user-a')).toBe(true);
		expect(isEnvelopeVisibleForUser(userACloud, 'user-a')).toBe(true);
		expect(isEnvelopeVisibleForUser(userALocal, 'user-a')).toBe(true);
		expect(isEnvelopeVisibleForUser(userBCloud, 'user-a')).toBe(false);

		// User B sees User B + guest local heroes, never User A's cloud or account-owned local heroes
		expect(isEnvelopeVisibleForUser(guestLocal, 'user-b')).toBe(true);
		expect(isEnvelopeVisibleForUser(userBCloud, 'user-b')).toBe(true);
		expect(isEnvelopeVisibleForUser(userACloud, 'user-b')).toBe(false);
		expect(isEnvelopeVisibleForUser(userALocal, 'user-b')).toBe(false);
	});

	it('scopes visibleEnvelopes, counts, exports, and replace imports per user while preserving foreign envelopes', async () => {
		const adapter = createMemoryVaultAdapter();
		const userACloudRec: CharacterFullRecord = {
			id: 'cloud-a-1',
			user_id: 'user-a',
			name: 'Alice Cloud Hero',
			level: 5,
			race_id: null,
			race_name: null,
			class_id: null,
			class_name: null,
			max_hp: 40,
			max_mp: 12,
			init_bonus: 'd8',
			data: {},
			campaigns: [],
			can_edit: true,
			created_at: '2026-12-20T00:00:00.000Z',
			updated_at: '2026-12-20T00:00:00.000Z'
		};
		const userBCloudRec: CharacterFullRecord = {
			...userACloudRec,
			id: 'cloud-b-1',
			user_id: 'user-b',
			name: 'Bob Cloud Hero'
		};

		const mockCloud = createMockCloudTransport([userACloudRec, userBCloudRec]);
		const vault = new CharacterVaultStore(adapter, mockCloud.transport);

		// 1. Guest creates a legitimate offline local-only hero
		mockCloud.setActiveUser(null);
		const guestHero = await vault.saveQuickLocalCharacter({
			name: 'Shared Guest Hero',
			level: 1,
			max_hp: 20,
			max_mp: 6,
			init_bonus: 'd8'
		});
		expect(vault.localCount).toBe(1);
		expect(vault.backedUpCount).toBe(0);
		expect(vault.unsyncedCount).toBe(1);

		// 2. User A signs in, syncs cloud hero, and creates an account-owned local-only hero
		mockCloud.setActiveUser('user-a');
		await vault.syncWithCloud({ pushLocalOnly: false });
		const userALocalHero = await vault.saveQuickLocalCharacter({
			name: 'Alice Draft Local',
			level: 2,
			max_hp: 24,
			max_mp: 8,
			init_bonus: 'd6'
		});
		expect(vault.visibleEnvelopes.map((e) => e.record.name).sort()).toEqual([
			'Alice Cloud Hero',
			'Alice Draft Local',
			'Shared Guest Hero'
		]);
		expect(vault.localCount).toBe(3);
		expect(vault.backedUpCount).toBe(1);
		expect(vault.unsyncedCount).toBe(2);

		// 3. Sign out -> by default, Alice's cached heroes remain accessible offline while signed out
		mockCloud.setActiveUser(null);
		expect(vault.visibleEnvelopes.map((e) => e.record.name).sort()).toEqual([
			'Alice Cloud Hero',
			'Alice Draft Local',
			'Shared Guest Hero'
		]);
		expect(vault.localCount).toBe(3);
		expect(vault.backedUpCount).toBe(1);
		expect(vault.unsyncedCount).toBe(2);

		// When Alice clears cached offline cloud copies on a shared browser, only unowned guest heroes remain visible
		// (we test non-destructive clearing on a separate check below; here verify clearCachedCloudCopies hides Alice's cloud session)
		const preClearMeta = vault.meta.lastAuthenticatedUserId;
		expect(preClearMeta).toBe('user-a');
		await adapter.setMeta({ lastAuthenticatedUserId: null });
		await vault.init(true);
		expect(vault.visibleEnvelopes.map((e) => e.record.name)).toEqual(['Shared Guest Hero']);
		expect(vault.localCount).toBe(1);
		expect(vault.backedUpCount).toBe(0);
		expect(vault.unsyncedCount).toBe(1);
		const guestBundle = vault.buildVaultBackupBundle();
		expect(guestBundle.characters.map((e) => e.record.name)).toEqual(['Shared Guest Hero']);
		const guestExport = await vault.exportVaultBackupFile();
		expect(guestExport.count).toBe(1);
		await expect(vault.exportSingleCharacterFile(userALocalHero.localId)).rejects.toThrow(
			/not found/i
		);

		// 4. User B signs in and syncs (even with pushLocalOnly: true)
		mockCloud.setActiveUser('user-b');
		const syncB = await vault.syncWithCloud({ pushLocalOnly: true });
		// Should pull Bob's cloud hero and push ONLY unowned guest hero (never Alice's local hero)
		expect(syncB.pulled).toBe(1);
		expect(syncB.pushed).toBe(1);
		expect([...mockCloud.records.values()].some((r) => r.name === 'Alice Draft Local')).toBe(false);

		// User B's export only contains User B's visible characters (never Alice's)
		const bobBundle = vault.buildVaultBackupBundle();
		expect(bobBundle.characters.map((e) => e.record.name).sort()).toEqual([
			'Bob Cloud Hero',
			'Shared Guest Hero'
		]);
		expect(vault.localCount).toBe(2);
		expect(vault.backedUpCount).toBe(2);
		expect(vault.unsyncedCount).toBe(0);

		// 5. User B runs a 'replace' backup import -> replaces ONLY User B's visible heroes, preserving Alice's!
		const replacementBuild = createDefaultBuildData();
		replacementBuild.name = 'Bob Restored Hero';
		const replacementBackup = JSON.stringify({
			format: 'lastarc-character',
			schemaVersion: 1,
			exportedAt: '2026-12-21T00:00:00.000Z',
			localId: 'bob-restored-1',
			cloudId: null,
			character: {
				id: 'bob-restored-1',
				user_id: 'user-b',
				name: 'Bob Restored Hero',
				level: 3,
				data: {}
			}
		});
		const importRes = await vault.importBackupJson(replacementBackup, 'replace');
		expect(importRes.addedCount).toBe(1);
		expect(vault.visibleEnvelopes.map((e) => e.record.name)).toEqual(['Bob Restored Hero']);
		expect(vault.localCount).toBe(1);

		// Verify Alice's heroes are STILL intact in persistent storage and visible when Alice signs back in!
		const storedAfterReplace = await adapter.listCharacters();
		expect(storedAfterReplace.some((e) => e.cloudId === 'cloud-a-1')).toBe(true);
		expect(storedAfterReplace.some((e) => e.localId === userALocalHero.localId)).toBe(true);
		expect(storedAfterReplace.some((e) => e.localId === guestHero.localId)).toBe(false);

		mockCloud.setActiveUser('user-a');
		expect(vault.visibleEnvelopes.map((e) => e.record.name).sort()).toEqual([
			'Alice Cloud Hero',
			'Alice Draft Local'
		]);

		vault.detachBrowserSync();
	});

	it('clears sync conflicts and stale errors when auth state clears on sign-out', async () => {
		const remoteRec: CharacterFullRecord = {
			id: 'cloud-conflict-1',
			user_id: 'user-1',
			name: 'Ramza',
			level: 4,
			race_id: null,
			race_name: null,
			class_id: null,
			class_name: null,
			max_hp: 34,
			max_mp: 10,
			init_bonus: 'd8',
			data: {},
			campaigns: [],
			can_edit: true,
			created_at: '2026-12-20T00:00:00.000Z',
			updated_at: '2026-12-20T00:00:00.000Z'
		};

		const adapter = createMemoryVaultAdapter();
		const mockCloud = createMockCloudTransport([remoteRec]);
		const vault = new CharacterVaultStore(adapter, mockCloud.transport);

		await vault.syncWithCloud({ pushLocalOnly: false });
		const syncedEnv = vault.getByCloudId('cloud-conflict-1')!;
		const build = createDefaultBuildData();
		build.name = 'Ramza (Local Conflict)';
		await vault.saveBuildLocally({
			localId: syncedEnv.localId,
			cloudId: syncedEnv.cloudId,
			build,
			sheet: calculateCharacterSheet(build)
		});
		mockCloud.records.set('cloud-conflict-1', {
			...remoteRec,
			name: 'Ramza (Cloud Conflict)',
			updated_at: new Date(Date.now() + 60_000).toISOString()
		});

		const syncRes = await vault.syncWithCloud();
		expect(syncRes.conflicts).toHaveLength(1);
		expect(vault.conflicts).toHaveLength(1);
		vault.lastError = 'Previous sync error';

		// Simulate real authState.signOut() -> fires onAuthStateCleared
		vi.stubGlobal(
			'fetch',
			vi.fn(async () => new Response(JSON.stringify({ ok: true }), { status: 200 }))
		);
		await authState.signOut();

		expect(vault.conflicts).toHaveLength(0);
		expect(vault.lastError).toBeNull();

		vault.detachBrowserSync();
	});

	it('serializes concurrent syncWithCloud() calls so local-only characters are never duplicated', async () => {
		const adapter = createMemoryVaultAdapter();
		const mockCloud = createMockCloudTransport();
		let createCount = 0;
		let releaseCreate!: () => void;
		const createGate = new Promise<void>((resolve) => {
			releaseCreate = resolve;
		});

		const baseCreate = mockCloud.transport.createCloudCharacter;
		mockCloud.transport.createCloudCharacter = async (payload) => {
			createCount += 1;
			await createGate;
			return baseCreate(payload);
		};

		const vault = new CharacterVaultStore(adapter, mockCloud.transport);
		await vault.saveQuickLocalCharacter({
			name: 'Cid',
			level: 5,
			max_hp: 44,
			max_mp: 12,
			init_bonus: 'd6'
		});

		const p1 = vault.syncWithCloud({ pushLocalOnly: true });
		const p2 = vault.syncWithCloud({ pushLocalOnly: true });

		// Allow the single cloud create to finish
		releaseCreate();
		const [r1, r2] = await Promise.all([p1, p2]);

		expect(createCount).toBe(1);
		expect(r1.pushed).toBe(1);
		expect(r2.pushed).toBe(1);
		expect(vault.envelopes).toHaveLength(1);
		expect(mockCloud.records.size).toBe(1);
		vault.detachBrowserSync();
	});

	it('preserves newer in-flight local edits when backupCharacterToCloud() resolves with stale pre-flight response', async () => {
		const adapter = createMemoryVaultAdapter();
		const mockCloud = createMockCloudTransport();
		let releaseCreate!: () => void;
		const createGate = new Promise<void>((resolve) => {
			releaseCreate = resolve;
		});

		const baseCreate = mockCloud.transport.createCloudCharacter;
		mockCloud.transport.createCloudCharacter = async (payload) => {
			await createGate;
			return baseCreate(payload);
		};

		const vault = new CharacterVaultStore(adapter, mockCloud.transport);
		const build = createDefaultBuildData();
		build.name = 'Name Before Push';
		const initial = await vault.saveBuildLocally({
			build,
			sheet: calculateCharacterSheet(build)
		});

		const pushPromise = vault.backupCharacterToCloud(initial.localId);

		// User edits character while the cloud push is still in-flight
		build.name = 'Name Edited In-Flight';
		await vault.saveBuildLocally({
			localId: initial.localId,
			build,
			sheet: calculateCharacterSheet(build)
		});

		releaseCreate();
		const afterPush = await pushPromise;

		expect(afterPush.record.name).toBe('Name Edited In-Flight');
		expect(afterPush.cloudId).toBeTruthy();
		expect(afterPush.cloudUpdatedAt).toBeTruthy();
		expect(afterPush.syncStatus).toBe('local_modified');
		expect(vault.getByLocalId(initial.localId)?.record.name).toBe('Name Edited In-Flight');
		expect((await adapter.getCharacter(initial.localId))?.record.name).toBe(
			'Name Edited In-Flight'
		);
		vault.detachBrowserSync();
	});

	it('detects 1-second SQLite remote timestamp bumps without false positives on normalized equal timestamps', async () => {
		const baseTime = '2026-12-20T10:00:00.000Z';
		const oneSecLater = '2026-12-20T10:00:01.000Z';
		const remoteRec: CharacterFullRecord = {
			id: 'cloud-ts-1',
			user_id: 'user-1',
			name: 'Mustadio',
			level: 3,
			race_id: null,
			race_name: null,
			class_id: null,
			class_name: null,
			max_hp: 28,
			max_mp: 6,
			init_bonus: 'd6',
			data: {},
			campaigns: [],
			can_edit: true,
			created_at: baseTime,
			updated_at: baseTime
		};

		const adapter = createMemoryVaultAdapter();
		const mockCloud = createMockCloudTransport([remoteRec]);
		const vault = new CharacterVaultStore(adapter, mockCloud.transport);

		await vault.syncWithCloud({ pushLocalOnly: false });
		expect(vault.getByCloudId('cloud-ts-1')?.record.name).toBe('Mustadio');

		// Same instant represented with +00:00 offset -> must NOT trigger a pull
		mockCloud.records.set('cloud-ts-1', {
			...remoteRec,
			updated_at: '2026-12-20T10:00:00+00:00'
		});
		const sameInstantSync = await vault.syncWithCloud({ pushLocalOnly: false });
		expect(sameInstantSync.pulled).toBe(0);

		// Remote edit exactly 1000ms later (SQLite 1-second resolution) -> MUST pull
		mockCloud.records.set('cloud-ts-1', {
			...remoteRec,
			name: 'Mustadio (1s Edit)',
			updated_at: oneSecLater
		});
		const nextSync = await vault.syncWithCloud({ pushLocalOnly: false });
		expect(nextSync.pulled).toBe(1);
		expect(vault.getByCloudId('cloud-ts-1')?.record.name).toBe('Mustadio (1s Edit)');
		vault.detachBrowserSync();
	});

	it('guards init(force) with a monotonic sequence so a slow older init never overwrites fresher state', async () => {
		const staleEnv: LocalCharacterEnvelope = {
			localId: 'hero-1',
			cloudId: null,
			schemaVersion: 1,
			syncStatus: 'local_only',
			localUpdatedAt: '2026-12-20T00:00:00.000Z',
			cloudUpdatedAt: null,
			record: {
				id: 'hero-1',
				user_id: 'local',
				name: 'Stale Snapshot',
				level: 1,
				race_id: null,
				race_name: null,
				class_id: null,
				class_name: null,
				max_hp: 20,
				max_mp: 6,
				init_bonus: 'd8',
				data: {},
				campaigns: [],
				can_edit: true,
				created_at: '2026-12-20T00:00:00.000Z',
				updated_at: '2026-12-20T00:00:00.000Z'
			}
		};
		const freshEnv: LocalCharacterEnvelope = {
			...staleEnv,
			localUpdatedAt: '2026-12-21T00:00:00.000Z',
			record: { ...staleEnv.record, name: 'Fresh Snapshot' }
		};

		let callNum = 0;
		let resolveSlowRead!: (rows: LocalCharacterEnvelope[]) => void;
		const base = createMemoryVaultAdapter([freshEnv]);
		const racingAdapter: VaultStorageAdapter = {
			...base,
			listCharacters() {
				callNum += 1;
				if (callNum === 1) {
					return new Promise<LocalCharacterEnvelope[]>((resolve) => {
						resolveSlowRead = resolve;
					});
				}
				return Promise.resolve([freshEnv]);
			}
		};

		const mockCloud = createMockCloudTransport();
		mockCloud.setAuthenticated(false);
		const vault = new CharacterVaultStore(racingAdapter, mockCloud.transport);

		const slowInit = vault.init(true);
		const fastInit = vault.init(true);
		await fastInit;
		expect(vault.envelopes[0].record.name).toBe('Fresh Snapshot');

		// Slow older init resolves late and MUST be ignored
		resolveSlowRead([staleEnv]);
		await slowInit;
		expect(vault.envelopes[0].record.name).toBe('Fresh Snapshot');
		vault.detachBrowserSync();
	});

	it('broadcasts cross-tab change notifications after syncWithCloud() and resolveConflict()', async () => {
		const postedMessages: unknown[] = [];
		class MockBroadcastChannel {
			onmessage: ((ev: MessageEvent) => void) | null = null;
			postMessage(msg: unknown) {
				postedMessages.push(msg);
			}
			close() {
				// no-op
			}
		}

		vi.stubGlobal('window', {
			addEventListener: vi.fn(),
			removeEventListener: vi.fn()
		});
		vi.stubGlobal('BroadcastChannel', MockBroadcastChannel);

		try {
			const remoteRec: CharacterFullRecord = {
				id: 'cloud-bc-1',
				user_id: 'user-1',
				name: 'Orlandeau',
				level: 7,
				race_id: null,
				race_name: null,
				class_id: null,
				class_name: null,
				max_hp: 60,
				max_mp: 14,
				init_bonus: 'd6',
				data: {},
				campaigns: [],
				can_edit: true,
				created_at: '2026-12-20T00:00:00.000Z',
				updated_at: '2026-12-20T00:00:00.000Z'
			};
			const adapter = createMemoryVaultAdapter();
			const mockCloud = createMockCloudTransport([remoteRec]);
			const vault = new CharacterVaultStore(adapter, mockCloud.transport);
			vault.attachBrowserSync();

			await vault.syncWithCloud({ pushLocalOnly: false });
			const countAfterPull = postedMessages.length;
			expect(countAfterPull).toBeGreaterThan(0);

			// Create conflict and resolve via use_cloud -> must broadcast
			const env = vault.getByCloudId('cloud-bc-1')!;
			const build = createDefaultBuildData();
			build.name = 'Orlandeau (Local)';
			await vault.saveBuildLocally({
				localId: env.localId,
				cloudId: env.cloudId,
				build,
				sheet: calculateCharacterSheet(build)
			});
			mockCloud.records.set('cloud-bc-1', {
				...remoteRec,
				name: 'Orlandeau (Remote)',
				updated_at: '2026-12-20T00:05:00.000Z'
			});

			const beforeConflictSync = postedMessages.length;
			await vault.syncWithCloud({ pushLocalOnly: false });
			expect(postedMessages.length).toBeGreaterThan(beforeConflictSync);

			const beforeResolve = postedMessages.length;
			await vault.resolveConflict(env.localId, 'use_cloud');
			expect(postedMessages.length).toBeGreaterThan(beforeResolve);
			expect(vault.getByLocalId(env.localId)?.record.name).toBe('Orlandeau (Remote)');

			vault.detachBrowserSync();
		} finally {
			vi.unstubAllGlobals();
		}
	});

	it('uses atomic replaceCharacters() for mirror sync so QuotaExceededError never wipes localStorage', async () => {
		const backingMap = new Map<string, string>();
		let failNextCharactersWrite = false;
		const setItemCalls: string[] = [];

		const quotaStorage: Storage = {
			get length() {
				return backingMap.size;
			},
			clear() {
				backingMap.clear();
			},
			getItem(key: string) {
				return backingMap.has(key) ? (backingMap.get(key) ?? null) : null;
			},
			key(index: number) {
				return [...backingMap.keys()][index] ?? null;
			},
			removeItem(key: string) {
				backingMap.delete(key);
			},
			setItem(key: string, value: string) {
				if (key === LS_CHARACTERS_KEY) {
					setItemCalls.push(value);
					if (failNextCharactersWrite) {
						throw new DOMException('Quota exceeded', 'QuotaExceededError');
					}
				}
				backingMap.set(key, String(value));
			}
		};

		const existingEnv: LocalCharacterEnvelope = {
			localId: 'mirror-hero-1',
			cloudId: null,
			schemaVersion: 1,
			syncStatus: 'local_only',
			localUpdatedAt: '2026-12-20T00:00:00.000Z',
			cloudUpdatedAt: null,
			record: {
				id: 'mirror-hero-1',
				user_id: 'local',
				name: 'Existing Mirror Hero',
				level: 2,
				race_id: null,
				race_name: null,
				class_id: null,
				class_name: null,
				max_hp: 24,
				max_mp: 8,
				init_bonus: 'd8',
				data: {},
				campaigns: [],
				can_edit: true,
				created_at: '2026-12-20T00:00:00.000Z',
				updated_at: '2026-12-20T00:00:00.000Z'
			}
		};
		const newerPrimaryEnv: LocalCharacterEnvelope = {
			...existingEnv,
			localUpdatedAt: '2026-12-21T00:00:00.000Z',
			record: { ...existingEnv.record, name: 'Newer Primary Hero' }
		};

		const primary = createMemoryVaultAdapter([newerPrimaryEnv]);
		const mirror = createLocalStorageAdapter(quotaStorage, { compact: true });
		await mirror.putCharacter(existingEnv);
		setItemCalls.length = 0;

		const resilient = createResilientVaultAdapter({
			primary,
			mirror,
			memory: createMemoryVaultAdapter()
		});

		failNextCharactersWrite = true;
		const listed = await resilient.listCharacters();
		expect(listed).toHaveLength(1);
		expect(listed[0].record.name).toBe('Newer Primary Hero');

		// Single atomic setItem attempt (never an empty '[]' clearCharacters wipe)
		expect(setItemCalls).toHaveLength(1);
		expect(setItemCalls[0]).not.toBe('[]');
		// Mirror still retains the prior valid entry intact instead of being wiped
		const rawMirror = backingMap.get(LS_CHARACTERS_KEY);
		expect(rawMirror).toContain('Existing Mirror Hero');
	});

	it('tolerates malformed localStorage entries without throwing in readAll(), sortEnvelopes(), or mergePrimaryAndMirror()', async () => {
		const storage = createMockStorage();
		storage.setItem(
			LS_CHARACTERS_KEY,
			JSON.stringify([
				{},
				null,
				42,
				[],
				{ localId: 'missing-record' },
				{ localId: 'array-record', record: [] },
				{
					localId: 'valid-1',
					cloudId: null,
					schemaVersion: 1,
					syncStatus: 'local_only',
					localUpdatedAt: '2026-12-20T00:00:00.000Z',
					cloudUpdatedAt: null,
					record: {
						id: 'valid-1',
						user_id: 'local',
						name: 'Valid Survivor',
						level: 1,
						race_id: null,
						race_name: null,
						class_id: null,
						class_name: null,
						max_hp: 20,
						max_mp: 6,
						init_bonus: 'd8',
						data: {},
						campaigns: [],
						can_edit: true,
						created_at: '2026-12-20T00:00:00.000Z',
						updated_at: '2026-12-20T00:00:00.000Z'
					}
				}
			])
		);
		storage.setItem(LS_META_KEY, JSON.stringify(['not-an-object']));

		const mirror = createLocalStorageAdapter(storage, { compact: true });
		const rows = await mirror.listCharacters();
		expect(rows).toHaveLength(1);
		expect(rows[0].localId).toBe('valid-1');
		expect((await mirror.getMeta()).autoCloudBackup).toBe(true);

		// Also verify resilient adapter merges safely even if a primary adapter returns malformed rows
		const corruptPrimary = {
			...createMemoryVaultAdapter(),
			listCharacters: async () => [
				{} as LocalCharacterEnvelope,
				null as unknown as LocalCharacterEnvelope
			]
		};
		const resilient = createResilientVaultAdapter({
			primary: corruptPrimary,
			mirror,
			memory: createMemoryVaultAdapter()
		});
		const merged = await resilient.listCharacters();
		expect(merged).toHaveLength(1);
		expect(merged[0].record.name).toBe('Valid Survivor');
	});

	it('preserves pending memory fallback records when both primary and mirror fail writes and primary recovers empty', async () => {
		const primaryBacking = createMemoryVaultAdapter();
		let failPrimaryWrites = true;
		const flakyPrimary: VaultStorageAdapter = {
			...primaryBacking,
			async listCharacters() {
				return primaryBacking.listCharacters();
			},
			async putCharacter(env) {
				if (failPrimaryWrites) throw new Error('IDB write offline');
				return primaryBacking.putCharacter(env);
			},
			async putCharacters(envs) {
				if (failPrimaryWrites) throw new Error('IDB batch write offline');
				return primaryBacking.putCharacters(envs);
			}
		};

		let failMirrorWrites = true;
		const mirrorBacking = createMemoryVaultAdapter();
		const flakyMirror: VaultStorageAdapter = {
			...mirrorBacking,
			async putCharacter(env) {
				if (failMirrorWrites) throw new Error('QuotaExceededError');
				return mirrorBacking.putCharacter(env);
			},
			async putCharacters(envs) {
				if (failMirrorWrites) throw new Error('QuotaExceededError');
				return mirrorBacking.putCharacters(envs);
			},
			async replaceCharacters(envs) {
				if (failMirrorWrites) throw new Error('QuotaExceededError');
				return mirrorBacking.replaceCharacters!(envs);
			}
		};

		const resilient = createResilientVaultAdapter({
			primary: flakyPrimary,
			mirror: flakyMirror,
			memory: createMemoryVaultAdapter()
		});

		const env: LocalCharacterEnvelope = {
			localId: 'mem-saved-1',
			cloudId: null,
			schemaVersion: 1,
			syncStatus: 'local_only',
			localUpdatedAt: '2026-12-22T00:00:00.000Z',
			cloudUpdatedAt: null,
			record: {
				id: 'mem-saved-1',
				user_id: 'local',
				name: 'Memory Rescued Hero',
				level: 3,
				race_id: null,
				race_name: null,
				class_id: null,
				class_name: null,
				max_hp: 30,
				max_mp: 10,
				init_bonus: 'd8',
				data: {},
				campaigns: [],
				can_edit: true,
				created_at: '2026-12-22T00:00:00.000Z',
				updated_at: '2026-12-22T00:00:00.000Z'
			}
		};

		// Both primary and mirror writes fail -> falls back to memory
		await resilient.putCharacter(env);
		expect(resilient.getBackend?.()).toBe('memory');

		// Primary recovers for reads (still empty!) and writes are still failing:
		// listCharacters() must NOT silently drop the memory record
		const whileWritesFail = await resilient.listCharacters();
		expect(whileWritesFail).toHaveLength(1);
		expect(whileWritesFail[0].record.name).toBe('Memory Rescued Hero');

		// Now primary writes recover too -> listCharacters() backfills primary cleanly
		failPrimaryWrites = false;
		failMirrorWrites = false;
		const recovered = await resilient.listCharacters();
		expect(recovered).toHaveLength(1);
		expect(recovered[0].record.name).toBe('Memory Rescued Hero');
		expect(await primaryBacking.listCharacters()).toHaveLength(1);
	});

	it('runs IndexedDB setMeta() in a single readwrite transaction and retries only connection-closing errors', async () => {
		const metaStoreData = new Map<string, unknown>([
			[
				'vault_meta',
				{
					key: 'vault_meta',
					value: {
						lastFileBackupAt: '2026-12-19T00:00:00.000Z',
						lastCloudSyncAt: null,
						autoCloudBackup: true
					}
				}
			]
		]);

		let openCount = 0;
		let closeCount = 0;
		let txCount = 0;
		let nextTxError: Error | null = null;

		const createMockDb = (): IDBDatabase => {
			const db = {
				objectStoreNames: { contains: () => true },
				onversionchange: null,
				onclose: null,
				close: vi.fn(() => {
					closeCount += 1;
				}),
				transaction: vi.fn((storeName: string, _mode: IDBTransactionMode) => {
					txCount += 1;
					if (nextTxError) {
						const err = nextTxError;
						nextTxError = null;
						throw err;
					}
					const tx: {
						objectStore: (name: string) => unknown;
						oncomplete: (() => void) | null;
						onerror: (() => void) | null;
						onabort: (() => void) | null;
						error: Error | null;
					} = {
						oncomplete: null,
						onerror: null,
						onabort: null,
						error: null,
						objectStore: () => ({
							get(key: string) {
								const req: {
									result?: unknown;
									onsuccess: (() => void) | null;
									onerror: (() => void) | null;
									error: Error | null;
								} = {
									onsuccess: null,
									onerror: null,
									error: null
								};
								queueMicrotask(() => {
									req.result = storeName === 'meta' ? metaStoreData.get(key) : undefined;
									req.onsuccess?.();
									// If no put follows (readonly get), complete tx
									if (_mode === 'readonly') {
										tx.oncomplete?.();
									}
								});
								return req;
							},
							put(val: { key: string; value: unknown }) {
								const req: {
									result?: unknown;
									onsuccess: (() => void) | null;
									onerror: (() => void) | null;
									error: Error | null;
								} = {
									onsuccess: null,
									onerror: null,
									error: null
								};
								queueMicrotask(() => {
									if (storeName === 'meta') {
										metaStoreData.set(val.key, val);
									}
									req.onsuccess?.();
									tx.oncomplete?.();
								});
								return req;
							},
							getAll() {
								const req: {
									result?: unknown;
									onsuccess: (() => void) | null;
									onerror: (() => void) | null;
									error: Error | null;
								} = {
									onsuccess: null,
									onerror: null,
									error: null
								};
								queueMicrotask(() => {
									req.result = [];
									req.onsuccess?.();
									tx.oncomplete?.();
								});
								return req;
							}
						})
					};
					return tx;
				})
			};
			return db as unknown as IDBDatabase;
		};

		vi.stubGlobal('indexedDB', {
			open: vi.fn(() => {
				openCount += 1;
				const req: {
					result?: IDBDatabase;
					onupgradeneeded: (() => void) | null;
					onblocked: (() => void) | null;
					onsuccess: (() => void) | null;
					onerror: (() => void) | null;
					error: Error | null;
				} = {
					onupgradeneeded: null,
					onblocked: null,
					onsuccess: null,
					onerror: null,
					error: null
				};
				queueMicrotask(() => {
					req.result = createMockDb();
					req.onsuccess?.();
				});
				return req;
			})
		});

		try {
			const idb = createIndexedDbAdapter();

			// 1. Atomic single-transaction setMeta preserves existing fields in 1 transaction
			txCount = 0;
			const updatedMeta = await idb.setMeta({ lastCloudSyncAt: '2026-12-22T00:00:00.000Z' });
			expect(txCount).toBe(1);
			expect(updatedMeta.lastFileBackupAt).toBe('2026-12-19T00:00:00.000Z');
			expect(updatedMeta.lastCloudSyncAt).toBe('2026-12-22T00:00:00.000Z');

			// 2. Connection-closing error closes stale handle and retries once with a fresh open
			const opensBeforeRetry = openCount;
			const closesBeforeRetry = closeCount;
			nextTxError = new DOMException('The database connection is closing.', 'InvalidStateError');
			expect(await idb.listCharacters()).toEqual([]);
			expect(closeCount).toBe(closesBeforeRetry + 1);
			expect(openCount).toBe(opensBeforeRetry + 1);

			// 3. Non-connection error (QuotaExceededError) does NOT retry or close the connection
			const opensBeforeQuota = openCount;
			const closesBeforeQuota = closeCount;
			nextTxError = new DOMException('Quota exceeded', 'QuotaExceededError');
			await expect(idb.listCharacters()).rejects.toMatchObject({ name: 'QuotaExceededError' });
			expect(closeCount).toBe(closesBeforeQuota);
			expect(openCount).toBe(opensBeforeQuota);
		} finally {
			vi.unstubAllGlobals();
		}
	});

	it('validates backup imports: strips computed, deduplicates replace localId, preserves cloudUpdatedAt, and rejects array payloads', async () => {
		// 1. Strips malformed computed: {} so client calculator recomputes safely
		const malformedComputed = JSON.stringify({
			format: 'lastarc-character',
			schemaVersion: 1,
			exportedAt: '2026-12-20T00:00:00.000Z',
			localId: 'imp-1',
			cloudId: 'cloud-imp-1',
			cloudUpdatedAt: '2026-12-20T12:00:00.000Z',
			character: {
				id: 'cloud-imp-1',
				user_id: 'user-1',
				name: 'Alma',
				level: 3,
				data: {},
				computed: {}
			}
		});
		const parsedChar = parseBackupPayload(malformedComputed);
		expect(parsedChar.characters[0].record.computed).toBeUndefined();
		expect(parsedChar.characters[0].cloudUpdatedAt).toBe('2026-12-20T12:00:00.000Z');

		// 2. Single-character export includes cloudUpdatedAt and avoids false cloud conflict on re-import
		const cloudTime = '2026-12-20T12:00:00.000Z';
		const remoteRec: CharacterFullRecord = {
			id: 'cloud-exp-1',
			user_id: 'user-1',
			name: 'Beowulf',
			level: 5,
			race_id: null,
			race_name: null,
			class_id: null,
			class_name: null,
			max_hp: 42,
			max_mp: 14,
			init_bonus: 'd8',
			data: {},
			campaigns: [],
			can_edit: true,
			created_at: cloudTime,
			updated_at: cloudTime
		};
		const mockCloud = createMockCloudTransport([remoteRec]);
		const vault = new CharacterVaultStore(createMemoryVaultAdapter(), mockCloud.transport);
		await vault.syncWithCloud({ pushLocalOnly: false });
		const exported = createSingleCharacterExport(vault.getByCloudId('cloud-exp-1')!);
		expect(exported.cloudUpdatedAt).toBe(cloudTime);

		// Re-import into a fresh vault and sync against unchanged cloud -> zero false conflicts
		const vault2 = new CharacterVaultStore(createMemoryVaultAdapter(), mockCloud.transport);
		await vault2.importBackupJson(JSON.stringify(exported), 'merge');
		const syncRes = await vault2.syncWithCloud({ pushLocalOnly: false });
		expect(syncRes.conflicts).toHaveLength(0);
		vault.detachBrowserSync();
		vault2.detachBrowserSync();

		// 3. Replace mode deduplicates duplicate localId keeping the latest localUpdatedAt
		const olderDup: LocalCharacterEnvelope = {
			...parsedChar.characters[0],
			localId: 'dup-1',
			localUpdatedAt: '2026-12-20T00:00:00.000Z',
			record: { ...parsedChar.characters[0].record, name: 'Older Dup' }
		};
		const newerDup: LocalCharacterEnvelope = {
			...parsedChar.characters[0],
			localId: 'dup-1',
			localUpdatedAt: '2026-12-21T00:00:00.000Z',
			record: { ...parsedChar.characters[0].record, name: 'Newer Dup' }
		};
		const replaced = mergeImportedCharacters([], [olderDup, newerDup], 'replace');
		expect(replaced.merged).toHaveLength(1);
		expect(replaced.addedCount).toBe(1);
		expect(replaced.merged[0].record.name).toBe('Newer Dup');

		// 4. Rejects array items inside characters and array sourcesPreference
		const arrayPayload = JSON.stringify({
			format: 'lastarc-vault-backup',
			schemaVersion: 1,
			exportedAt: '2026-12-20T00:00:00.000Z',
			characters: [[]],
			sourcesPreference: []
		});
		const parsedArrays = parseBackupPayload(arrayPayload);
		expect(parsedArrays.characters).toHaveLength(0);
		expect(parsedArrays.sourcesPreference).toBeUndefined();

		// Fallback raw payload with array data must be rejected
		expect(() => parseBackupPayload(JSON.stringify({ data: [] }))).toThrow(/does not contain/i);
	});

	it('eagerly mirrors legacy cloud characters into local vault on authentication and respects clearCloudCopiesOnSignOut', async () => {
		const legacyCloudHero: CharacterFullRecord = {
			id: 'legacy-cloud-1',
			user_id: 'legacy-user',
			name: 'Legacy Cloud Knight',
			level: 6,
			race_id: null,
			race_name: 'Hume',
			class_id: null,
			class_name: 'Knight',
			max_hp: 52,
			max_mp: 10,
			init_bonus: 'd8',
			data: {},
			campaigns: [],
			can_edit: true,
			created_at: '2026-10-01T00:00:00.000Z',
			updated_at: '2026-10-01T00:00:00.000Z'
		};

		const adapter = createMemoryVaultAdapter();
		const mockCloud = createMockCloudTransport([legacyCloudHero]);
		mockCloud.setActiveUser('legacy-user');
		const vault = new CharacterVaultStore(adapter, mockCloud.transport);

		// Eager mirror triggered on sign-in / authenticated session restore
		await vault.handleUserAuthenticated('legacy-user');
		expect(vault.meta.lastAuthenticatedUserId).toBe('legacy-user');
		expect(vault.visibleEnvelopes.map((e) => e.record.name)).toEqual(['Legacy Cloud Knight']);

		// Sign out with default setting (clearCloudCopiesOnSignOut = false) -> hero stays accessible offline
		mockCloud.setActiveUser(null);
		await vault.handleUserSignedOut('legacy-user');
		expect(vault.visibleEnvelopes.map((e) => e.record.name)).toEqual(['Legacy Cloud Knight']);
		expect(vault.cachedCloudCopyCount).toBe(1);

		// Create a local-only hero while signed out
		await vault.saveQuickLocalCharacter({
			name: 'Local Only Squire',
			level: 1,
			max_hp: 20,
			max_mp: 4,
			init_bonus: 'd8'
		});

		// Enable opt-in clearCloudCopiesOnSignOut and sign out again -> synced cloud copy is purged,
		// lastAuthenticatedUserId resets to null, while local-only hero remains intact
		await vault.setClearCloudCopiesOnSignOut(true);
		mockCloud.setActiveUser('legacy-user');
		await vault.handleUserAuthenticated('legacy-user');
		expect(vault.visibleEnvelopes).toHaveLength(2);

		mockCloud.setActiveUser(null);
		await vault.handleUserSignedOut('legacy-user');
		expect(vault.meta.lastAuthenticatedUserId).toBeNull();
		expect(vault.visibleEnvelopes.map((e) => e.record.name)).toEqual(['Local Only Squire']);
		expect((await adapter.listCharacters()).map((e) => e.record.name)).toEqual([
			'Local Only Squire'
		]);

		vault.detachBrowserSync();
	});

	it('deletes duplicate characters cleanly while signed out without silent no-ops or removing siblings', async () => {
		const adapter = createMemoryVaultAdapter();
		const mockCloud = createMockCloudTransport();
		mockCloud.setAuthenticated(false);
		const vault = new CharacterVaultStore(adapter, mockCloud.transport);

		// Create two duplicate characters with identical names while signed out
		const dupA = await vault.saveQuickLocalCharacter({
			name: 'Ramza',
			level: 3,
			max_hp: 30,
			max_mp: 8,
			init_bonus: 'd8'
		});
		const dupB = await vault.saveQuickLocalCharacter({
			name: 'Ramza',
			level: 3,
			max_hp: 30,
			max_mp: 8,
			init_bonus: 'd8'
		});
		expect(dupA.localId).not.toBe(dupB.localId);
		expect(vault.visibleEnvelopes).toHaveLength(2);

		// Deleting a non-existent ID returns false instead of silently succeeding
		expect(await vault.deleteLocalCharacter('non-existent-id')).toBe(false);
		expect(vault.visibleEnvelopes).toHaveLength(2);

		// Delete duplicate A by exact localId -> only A is removed, B remains
		expect(await vault.deleteLocalCharacter(dupA.localId)).toBe(true);
		expect(vault.visibleEnvelopes).toHaveLength(1);
		expect(vault.visibleEnvelopes[0].localId).toBe(dupB.localId);

		// Delete remaining duplicate B -> vault is now empty even after reload
		expect(await vault.deleteLocalCharacter(dupB.localId)).toBe(true);
		expect(vault.visibleEnvelopes).toHaveLength(0);
		await vault.init(true);
		expect(vault.visibleEnvelopes).toHaveLength(0);

		// Also verify deleting a cached cloud copy while signed out removes only the local copy
		const cloudHero: CharacterFullRecord = {
			id: 'cloud-dup-1',
			user_id: 'user-1',
			name: 'Agrias',
			level: 4,
			race_id: null,
			race_name: null,
			class_id: null,
			class_name: null,
			max_hp: 38,
			max_mp: 10,
			init_bonus: 'd8',
			data: {},
			campaigns: [],
			can_edit: true,
			created_at: '2026-12-20T00:00:00.000Z',
			updated_at: '2026-12-20T00:00:00.000Z'
		};
		mockCloud.records.set(cloudHero.id, cloudHero);
		mockCloud.setActiveUser('user-1');
		await vault.syncWithCloud({ pushLocalOnly: false });
		const cachedAgrias = vault.getByCloudId('cloud-dup-1')!;
		expect(cachedAgrias).not.toBeNull();

		// Sign out and delete the cached offline copy -> removed locally, untouched in cloud
		mockCloud.setActiveUser(null);
		expect(await vault.deleteLocalCharacter(cachedAgrias.localId)).toBe(true);
		expect(vault.visibleEnvelopes).toHaveLength(0);
		expect(mockCloud.records.has('cloud-dup-1')).toBe(true);

		vault.detachBrowserSync();
	});

	it('prevents deleted characters from resurrecting via tombstones when either primary or mirror fails during delete', async () => {
		const storage = createMockStorage();
		const primaryBacking = createMemoryVaultAdapter();
		let failPrimaryDelete = false;
		let failMirrorDelete = false;

		const flakyPrimary: VaultStorageAdapter = {
			...primaryBacking,
			async deleteCharacter(localId) {
				if (failPrimaryDelete) throw new Error('IDB delete blocked');
				return primaryBacking.deleteCharacter(localId);
			}
		};

		const baseMirror = createLocalStorageAdapter(storage, { compact: true });
		const flakyMirror: VaultStorageAdapter = {
			...baseMirror,
			async deleteCharacter(localId) {
				if (failMirrorDelete) throw new DOMException('Quota exceeded', 'QuotaExceededError');
				return baseMirror.deleteCharacter(localId);
			}
		};

		const resilient = createResilientVaultAdapter({
			primary: flakyPrimary,
			mirror: flakyMirror,
			memory: createMemoryVaultAdapter()
		});

		const makeEnv = (id: string, name: string): LocalCharacterEnvelope => ({
			localId: id,
			cloudId: null,
			schemaVersion: 1,
			syncStatus: 'local_only',
			localUpdatedAt: '2026-12-22T00:00:00.000Z',
			cloudUpdatedAt: null,
			record: {
				id,
				user_id: 'local',
				name,
				level: 2,
				race_id: null,
				race_name: null,
				class_id: null,
				class_name: null,
				max_hp: 24,
				max_mp: 6,
				init_bonus: 'd8',
				data: {},
				campaigns: [],
				can_edit: true,
				created_at: '2026-12-22T00:00:00.000Z',
				updated_at: '2026-12-22T00:00:00.000Z'
			}
		});

		// Case 1: Primary delete fails while mirror succeeds -> character must NOT resurrect
		const env1 = makeEnv('tomb-1', 'Ghost Primary');
		await resilient.putCharacter(env1);
		failPrimaryDelete = true;
		await resilient.deleteCharacter('tomb-1');
		expect(await primaryBacking.listCharacters()).toHaveLength(1);
		expect(await baseMirror.listCharacters()).toHaveLength(0);

		// Reading while primary still fails delete keeps tomb-1 hidden
		expect(await resilient.listCharacters()).toHaveLength(0);

		// Once primary recovers, listCharacters() actively purges tomb-1 from primary
		failPrimaryDelete = false;
		expect(await resilient.listCharacters()).toHaveLength(0);
		expect(await primaryBacking.listCharacters()).toHaveLength(0);

		// Case 2: Mirror delete fails while primary succeeds -> character must NOT resurrect
		const env2 = makeEnv('tomb-2', 'Ghost Mirror');
		await resilient.putCharacter(env2);
		failMirrorDelete = true;
		await resilient.deleteCharacter('tomb-2');
		expect(await primaryBacking.listCharacters()).toHaveLength(0);
		expect(await baseMirror.listCharacters()).toHaveLength(1);

		// Reading must NOT resurrect tomb-2 from mirror and purges mirror via atomic sync
		failMirrorDelete = false;
		expect(await resilient.listCharacters()).toHaveLength(0);
		expect(await baseMirror.listCharacters()).toHaveLength(0);

		// Case 3: Explicitly re-putting a previously deleted localId clears its tombstone
		await resilient.putCharacter(env1);
		const afterReimport = await resilient.listCharacters();
		expect(afterReimport).toHaveLength(1);
		expect(afterReimport[0].localId).toBe('tomb-1');
	});

	it('deduplicates duplicate localId rows in raw localStorage JSON', async () => {
		const storage = createMockStorage();
		const dupRow = {
			localId: 'dup-local-1',
			cloudId: null,
			schemaVersion: 1,
			syncStatus: 'local_only',
			localUpdatedAt: '2026-12-20T00:00:00.000Z',
			cloudUpdatedAt: null,
			record: {
				id: 'dup-local-1',
				user_id: 'local',
				name: 'Older Copy',
				level: 1,
				race_id: null,
				race_name: null,
				class_id: null,
				class_name: null,
				max_hp: 20,
				max_mp: 6,
				init_bonus: 'd8',
				data: {},
				campaigns: [],
				can_edit: true,
				created_at: '2026-12-20T00:00:00.000Z',
				updated_at: '2026-12-20T00:00:00.000Z'
			}
		};
		storage.setItem(
			LS_CHARACTERS_KEY,
			JSON.stringify([
				dupRow,
				{
					...dupRow,
					localUpdatedAt: '2026-12-22T00:00:00.000Z',
					record: { ...dupRow.record, name: 'Newer Copy' }
				}
			])
		);

		const mirror = createLocalStorageAdapter(storage, { compact: true });
		const rows = await mirror.listCharacters();
		expect(rows).toHaveLength(1);
		expect(rows[0].record.name).toBe('Newer Copy');
	});
});
