import { describe, expect, it } from 'vitest';
import { calculateCharacterSheet, createDefaultBuildData } from '#lib/characters/calculator.js';
import type { CharacterFullRecord } from '#lib/characters/types.js';
import {
	createSingleCharacterExport,
	createVaultBackupBundle,
	mergeImportedCharacters,
	parseBackupPayload
} from './backup.js';
import { CharacterVaultStore, type CloudSyncTransport } from './characterVault.svelte.js';
import { createMemoryVaultAdapter } from './vaultDb.js';

function createMockCloudTransport(initialCloud: CharacterFullRecord[] = []) {
	const records = new Map<string, CharacterFullRecord>(initialCloud.map((r) => [r.id, r]));
	let authenticated = true;
	let idCounter = 1;

	const transport: CloudSyncTransport = {
		isAuthenticated: () => authenticated,
		getUserId: () => (authenticated ? 'user-1' : null),
		async fetchCloudCharacters() {
			return [...records.values()];
		},
		async createCloudCharacter(payload) {
			const id = `cloud-${idCounter++}`;
			const now = new Date().toISOString();
			const rec: CharacterFullRecord = {
				id,
				user_id: 'user-1',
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
			authenticated = val;
		}
	};
}

describe('Offline-First Character Vault & Backups', () => {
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
});
