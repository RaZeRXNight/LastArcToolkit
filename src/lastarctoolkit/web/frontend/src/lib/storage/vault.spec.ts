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
	createLocalStorageAdapter,
	createMemoryVaultAdapter,
	createResilientVaultAdapter,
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

		// Signed-out guest sees ONLY unowned local-only characters
		expect(isEnvelopeVisibleForUser(guestLocal, null)).toBe(true);
		expect(isEnvelopeVisibleForUser(cloudNoOwner, null)).toBe(false);
		expect(isEnvelopeVisibleForUser(userACloud, null)).toBe(false);
		expect(isEnvelopeVisibleForUser(userALocal, null)).toBe(false);
		expect(isEnvelopeVisibleForUser(userBCloud, null)).toBe(false);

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

		// 3. Sign out -> Guest must NOT see Alice's cloud OR account-owned local heroes
		mockCloud.setActiveUser(null);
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
});
