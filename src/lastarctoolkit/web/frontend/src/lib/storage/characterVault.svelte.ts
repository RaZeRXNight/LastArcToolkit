import {
	authState,
	onAuthStateAuthenticated,
	onAuthStateCleared,
	onAuthStateSignedOut
} from '#lib/auth/client.svelte.js';
import { upsertCampaignCharacterApi } from '#lib/campaigns/types.js';
import {
	calculateCharacterSheet,
	serializeBuildDataToPayload
} from '#lib/characters/calculator.js';
import {
	createCharacterFullApi,
	deleteCharacterFullApi,
	fetchCharacters,
	updateCharacterFullApi,
	type CharacterBuildData,
	type CharacterFullRecord,
	type ComputedCharacterSheet
} from '#lib/characters/types.js';
import { loadSavedSourcesPreference, saveSourcesPreference } from '#lib/compendium/url-state.js';
import {
	createSingleCharacterExport,
	createVaultBackupBundle,
	generateLocalId,
	mergeImportedCharacters,
	nextMonotonicIsoString,
	normalizeIsoTimestamp,
	nowIsoString,
	parseBackupPayload,
	slugifyFilename,
	triggerJsonDownload
} from './backup.js';
import {
	DEFAULT_VAULT_META,
	VAULT_SCHEMA_VERSION,
	type LocalCharacterEnvelope,
	type SyncConflict,
	type VaultBackupBundle,
	type VaultMeta,
	type VaultStorageAdapter,
	type VaultStorageBackend
} from './types.js';
import { getBrowserVaultAdapter, LS_CHARACTERS_KEY } from './vaultDb.js';

const VAULT_BROADCAST_CHANNEL = 'lastarc-vault-sync';

export interface CloudSyncTransport {
	isAuthenticated(): boolean;
	getUserId(): string | null;
	fetchCloudCharacters(): Promise<CharacterFullRecord[]>;
	createCloudCharacter(
		payload: Parameters<typeof createCharacterFullApi>[0]
	): Promise<CharacterFullRecord>;
	updateCloudCharacter(
		characterId: string,
		payload: Parameters<typeof updateCharacterFullApi>[1]
	): Promise<CharacterFullRecord>;
	deleteCloudCharacter(characterId: string): Promise<void>;
	assignToCampaign(campaignId: string, characterId: string): Promise<void>;
}

const defaultCloudTransport: CloudSyncTransport = {
	isAuthenticated: () => authState.isAuthenticated,
	getUserId: () => authState.user?.id ?? null,
	fetchCloudCharacters: () => fetchCharacters(),
	createCloudCharacter: (payload) => createCharacterFullApi(payload),
	updateCloudCharacter: (characterId, payload) => updateCharacterFullApi(characterId, payload),
	deleteCloudCharacter: (characterId) => deleteCharacterFullApi(characterId),
	assignToCampaign: async (campaignId, characterId) => {
		await upsertCampaignCharacterApi(campaignId, characterId, true);
	}
};

function sortEnvelopes(list: LocalCharacterEnvelope[]): LocalCharacterEnvelope[] {
	const byId: Record<string, LocalCharacterEnvelope> = Object.create(null);
	for (const env of list) {
		const existing = byId[env.localId];
		if (!existing) {
			byId[env.localId] = env;
		} else {
			const existingTime = Date.parse(existing.localUpdatedAt ?? '') || 0;
			const nextTime = Date.parse(env.localUpdatedAt ?? '') || 0;
			if (nextTime >= existingTime) {
				byId[env.localId] = env;
			}
		}
	}
	return Object.values(byId).sort((a, b) => {
		const aTime = Date.parse(a.localUpdatedAt ?? '') || 0;
		const bTime = Date.parse(b.localUpdatedAt ?? '') || 0;
		if (bTime !== aTime) return bTime - aTime;
		const aName = typeof a.record?.name === 'string' ? a.record.name : '';
		const bName = typeof b.record?.name === 'string' ? b.record.name : '';
		return aName.localeCompare(bName);
	});
}

function buildLocalRecordFromPayload(params: {
	localId: string;
	cloudId: string | null;
	build: CharacterBuildData;
	sheet: ComputedCharacterSheet;
	existingRecord?: CharacterFullRecord | null;
	nowIso: string;
	userId: string | null;
}): CharacterFullRecord {
	const existing = params.existingRecord;
	if (params.build.is_quick_create) {
		const preservedData: Record<string, unknown> = {
			...(existing?.data ?? {}),
			equipment: params.sheet.equipment.items,
			bio: params.sheet.bio,
			...(params.build.enabled_source_ids !== undefined
				? { enabled_source_ids: params.build.enabled_source_ids }
				: {}),
			play_state: params.sheet.play_state
		};
		return {
			id: params.cloudId ?? params.localId,
			user_id: existing?.user_id ?? params.userId ?? 'local',
			name: params.build.name.trim() || existing?.name || 'Unnamed Adventurer',
			level: params.build.level || existing?.level || params.sheet.level,
			race_id: existing?.race_id ?? params.build.race_id ?? null,
			race_name: existing?.race_name ?? params.build.race_name ?? null,
			class_id: existing?.class_id ?? params.build.class_id ?? null,
			class_name: existing?.class_name ?? params.build.class_name ?? null,
			max_hp: existing?.max_hp ?? params.build.custom_max_hp ?? params.sheet.stats.max_hp,
			max_mp: existing?.max_mp ?? params.build.custom_max_mp ?? params.sheet.stats.max_mp,
			init_bonus:
				existing?.init_bonus ?? params.build.custom_init_bonus ?? params.sheet.stats.init_die,
			data: preservedData,
			computed: params.sheet,
			campaigns: existing?.campaigns ?? [],
			can_edit: true,
			created_at: existing?.created_at ?? params.nowIso,
			updated_at: params.nowIso
		};
	}

	const payload = serializeBuildDataToPayload(params.build, params.sheet);
	return {
		id: params.cloudId ?? params.localId,
		user_id: existing?.user_id ?? params.userId ?? 'local',
		name: payload.name,
		level: payload.level,
		race_id: payload.race_id,
		race_name: params.build.race_name ?? params.sheet.race_name ?? existing?.race_name ?? null,
		class_id: payload.class_id,
		class_name:
			params.sheet.class_summary ??
			params.build.class_name ??
			params.sheet.class_name ??
			existing?.class_name ??
			null,
		max_hp: payload.max_hp,
		max_mp: payload.max_mp,
		init_bonus: payload.init_bonus,
		data: payload.data,
		computed: params.sheet,
		campaigns: existing?.campaigns ?? [],
		can_edit: true,
		created_at: existing?.created_at ?? params.nowIso,
		updated_at: params.nowIso
	};
}

export function isEnvelopeVisibleForUser(
	env: LocalCharacterEnvelope,
	activeUserId: string | null,
	lastAuthenticatedUserId: string | null = null
): boolean {
	const rawOwnerId = env.record.user_id?.trim() ?? '';
	const ownerUserId = rawOwnerId && rawOwnerId !== 'local' ? rawOwnerId : null;

	if (!activeUserId) {
		if (ownerUserId === null && env.cloudId === null) {
			return true;
		}
		if (lastAuthenticatedUserId) {
			if (ownerUserId === lastAuthenticatedUserId) {
				return true;
			}
			if (ownerUserId === null && env.cloudId !== null) {
				return true;
			}
		}
		return false;
	}
	if (ownerUserId === null) {
		return true;
	}
	return ownerUserId === activeUserId;
}

export class CharacterVaultStore {
	envelopes = $state.raw<LocalCharacterEnvelope[]>([]);
	meta = $state.raw<VaultMeta>({ ...DEFAULT_VAULT_META });
	initialized = $state(false);
	syncing = $state(false);
	conflicts = $state.raw<SyncConflict[]>([]);
	lastError = $state<string | null>(null);
	storageBackend = $state<VaultStorageBackend>('indexeddb');

	private adapter: VaultStorageAdapter;
	private cloud: CloudSyncTransport;
	private initPromise: Promise<void> | null = null;
	private initSeq = 0;
	private syncPromise: Promise<{
		pulled: number;
		pushed: number;
		conflicts: SyncConflict[];
	}> | null = null;
	private syncPushLocalOnly = false;
	private readonly instanceId = generateLocalId();
	private broadcastChannel: BroadcastChannel | null = null;
	private storageListener: ((e: StorageEvent) => void) | null = null;
	private unsubscribeAuthCleared: (() => void) | null = null;
	private unsubscribeAuthAuthenticated: (() => void) | null = null;
	private unsubscribeAuthSignedOut: (() => void) | null = null;

	constructor(adapter?: VaultStorageAdapter, cloud?: CloudSyncTransport) {
		this.adapter = adapter ?? getBrowserVaultAdapter();
		this.cloud = cloud ?? defaultCloudTransport;
		this.syncBackendState();
		this.attachAuthListeners();
	}

	visibleEnvelopes = $derived(
		this.envelopes.filter((e) =>
			isEnvelopeVisibleForUser(e, this.cloud.getUserId(), this.meta.lastAuthenticatedUserId)
		)
	);
	localCount = $derived(this.visibleEnvelopes.length);
	backedUpCount = $derived(this.visibleEnvelopes.filter((e) => e.cloudId !== null).length);
	cachedCloudCopyCount = $derived(this.visibleEnvelopes.filter((e) => e.cloudId !== null).length);
	unsyncedCount = $derived(
		this.visibleEnvelopes.filter(
			(e) => e.syncStatus === 'local_modified' || e.syncStatus === 'local_only'
		).length
	);

	isVisibleEnvelope(env: LocalCharacterEnvelope): boolean {
		return isEnvelopeVisibleForUser(env, this.cloud.getUserId(), this.meta.lastAuthenticatedUserId);
	}

	clearAuthScopedState(): void {
		this.conflicts = [];
		this.lastError = null;
	}

	private attachAuthListeners(): void {
		if (!this.unsubscribeAuthCleared) {
			this.unsubscribeAuthCleared = onAuthStateCleared(() => {
				this.clearAuthScopedState();
			});
		}
		if (this.cloud === defaultCloudTransport) {
			if (!this.unsubscribeAuthAuthenticated) {
				this.unsubscribeAuthAuthenticated = onAuthStateAuthenticated((user) => {
					void this.handleUserAuthenticated(user.id);
				});
			}
			if (!this.unsubscribeAuthSignedOut) {
				this.unsubscribeAuthSignedOut = onAuthStateSignedOut((prevUserId) => {
					void this.handleUserSignedOut(prevUserId);
				});
			}
		}
	}

	async handleUserAuthenticated(userId: string): Promise<void> {
		const cleanUserId = userId.trim();
		if (!cleanUserId) return;
		await this.init();
		if (this.meta.lastAuthenticatedUserId !== cleanUserId) {
			this.meta = await this.adapter.setMeta({ lastAuthenticatedUserId: cleanUserId });
		}
		if (this.cloud.isAuthenticated() && this.cloud.getUserId() === cleanUserId) {
			await this.syncWithCloud({ pushLocalOnly: false }).catch(() => {
				// Best-effort eager mirror of cloud characters into local vault
			});
		}
	}

	async handleUserSignedOut(prevUserId: string): Promise<void> {
		await this.init();
		if (this.meta.clearCloudCopiesOnSignOut) {
			await this.clearCachedCloudCopies({ userId: prevUserId, includeLocalModified: false });
		}
	}

	private async recordAuthenticatedUserIfNeeded(explicitUserId?: string | null): Promise<void> {
		const userId = explicitUserId ?? this.cloud.getUserId();
		if (userId && this.meta.lastAuthenticatedUserId !== userId) {
			this.meta = await this.adapter.setMeta({ lastAuthenticatedUserId: userId });
		}
	}

	private syncBackendState(): void {
		const backend = this.adapter.getBackend?.();
		if (backend) {
			this.storageBackend = backend;
		}
	}

	private notifyCrossTabChange(): void {
		if (!this.broadcastChannel) return;
		try {
			this.broadcastChannel.postMessage({
				type: 'vault-changed',
				senderId: this.instanceId
			});
		} catch {
			// Best-effort cross-tab broadcast
		}
	}

	attachBrowserSync(): void {
		this.attachAuthListeners();
		if (typeof window === 'undefined') return;
		if (!this.broadcastChannel && typeof BroadcastChannel !== 'undefined') {
			try {
				const ch = new BroadcastChannel(VAULT_BROADCAST_CHANNEL);
				ch.onmessage = (event: MessageEvent) => {
					const data = event.data as { type?: string; senderId?: string } | null;
					if (data?.type === 'vault-changed' && data.senderId !== this.instanceId) {
						void this.init(true);
					}
				};
				this.broadcastChannel = ch;
			} catch {
				// Ignore BroadcastChannel restriction in locked-down contexts
			}
		}
		if (!this.storageListener) {
			const listener = (event: StorageEvent) => {
				if (event.key === LS_CHARACTERS_KEY || event.key === null) {
					void this.init(true);
				}
			};
			window.addEventListener('storage', listener);
			this.storageListener = listener;
		}
	}

	detachBrowserSync(): void {
		if (this.broadcastChannel) {
			try {
				this.broadcastChannel.close();
			} catch {
				// Ignore close errors
			}
			this.broadcastChannel = null;
		}
		if (this.storageListener && typeof window !== 'undefined') {
			window.removeEventListener('storage', this.storageListener);
			this.storageListener = null;
		}
		if (this.unsubscribeAuthCleared) {
			this.unsubscribeAuthCleared();
			this.unsubscribeAuthCleared = null;
		}
		if (this.unsubscribeAuthAuthenticated) {
			this.unsubscribeAuthAuthenticated();
			this.unsubscribeAuthAuthenticated = null;
		}
		if (this.unsubscribeAuthSignedOut) {
			this.unsubscribeAuthSignedOut();
			this.unsubscribeAuthSignedOut = null;
		}
	}

	async init(force = false): Promise<void> {
		if (this.initialized && !force) return;
		if (this.initPromise && !force) return this.initPromise;

		const seq = ++this.initSeq;
		const run = (async () => {
			try {
				const [chars, loadedMeta] = await Promise.all([
					this.adapter.listCharacters(),
					this.adapter.getMeta()
				]);
				if (seq !== this.initSeq) return;
				this.envelopes = sortEnvelopes(chars);
				this.meta = { ...DEFAULT_VAULT_META, ...loadedMeta };
				this.lastError = null;
				this.initialized = true;
				this.syncBackendState();
			} catch (err) {
				if (seq !== this.initSeq) return;
				this.lastError = err instanceof Error ? err.message : 'Failed to initialize browser vault.';
				this.syncBackendState();
			}
		})();

		this.initPromise = run;
		void run.finally(() => {
			if (this.initPromise === run) {
				this.initPromise = null;
			}
		});
		return run;
	}

	getByLocalId(localId: string): LocalCharacterEnvelope | null {
		return this.envelopes.find((e) => e.localId === localId) ?? null;
	}

	getByCloudId(cloudId: string): LocalCharacterEnvelope | null {
		return this.envelopes.find((e) => e.cloudId === cloudId) ?? null;
	}

	getByAnyId(id: string): LocalCharacterEnvelope | null {
		return this.envelopes.find((e) => e.localId === id || e.cloudId === id) ?? null;
	}

	private upsertStateEnvelope(envelope: LocalCharacterEnvelope): void {
		this.initSeq += 1;
		const idx = this.envelopes.findIndex((e) => e.localId === envelope.localId);
		if (idx >= 0) {
			const next = [...this.envelopes];
			next[idx] = envelope;
			this.envelopes = sortEnvelopes(next);
		} else {
			this.envelopes = sortEnvelopes([envelope, ...this.envelopes]);
		}
	}

	async saveBuildLocally(params: {
		localId?: string | null;
		cloudId?: string | null;
		build: CharacterBuildData;
		sheet: ComputedCharacterSheet;
		existingRecord?: CharacterFullRecord | null;
	}): Promise<LocalCharacterEnvelope> {
		await this.init();
		const existingEnv =
			(params.localId ? this.getByLocalId(params.localId) : null) ??
			(params.cloudId ? this.getByCloudId(params.cloudId) : null);

		const nowIso = nextMonotonicIsoString(existingEnv?.localUpdatedAt);

		const requestedLocalId = params.localId?.trim() || null;
		const localId = existingEnv?.localId ?? requestedLocalId ?? generateLocalId();
		const cloudId = params.cloudId !== undefined ? params.cloudId : (existingEnv?.cloudId ?? null);

		const record = buildLocalRecordFromPayload({
			localId,
			cloudId,
			build: params.build,
			sheet: params.sheet,
			existingRecord: params.existingRecord ?? existingEnv?.record ?? null,
			nowIso,
			userId: this.cloud.getUserId()
		});

		const envelope: LocalCharacterEnvelope = {
			localId,
			cloudId,
			schemaVersion: VAULT_SCHEMA_VERSION,
			syncStatus: cloudId ? 'local_modified' : 'local_only',
			localUpdatedAt: nowIso,
			cloudUpdatedAt: existingEnv?.cloudUpdatedAt ?? null,
			record
		};

		await this.adapter.putCharacter(envelope);
		await this.recordAuthenticatedUserIfNeeded();
		this.syncBackendState();
		this.upsertStateEnvelope(envelope);
		this.notifyCrossTabChange();
		return envelope;
	}

	async saveQuickLocalCharacter(input: {
		name: string;
		level: number;
		max_hp: number;
		max_mp: number;
		init_bonus: string;
	}): Promise<LocalCharacterEnvelope> {
		await this.init();
		const nowIso = nowIsoString();
		const localId = generateLocalId();
		const baseData: Record<string, unknown> = {
			play_state: {
				hp_current: input.max_hp,
				mp_current: input.max_mp,
				break_gauge: 0,
				hero_points_current: 1,
				second_wind_used: 0,
				gold_current: 0
			}
		};
		const computed = calculateCharacterSheet({
			name: input.name,
			level: input.level,
			is_quick_create: true,
			custom_max_hp: input.max_hp,
			custom_max_mp: input.max_mp,
			custom_init_bonus: input.init_bonus,
			play_state: baseData.play_state as CharacterBuildData['play_state']
		});
		const record: CharacterFullRecord = {
			id: localId,
			user_id: this.cloud.getUserId() ?? 'local',
			name: input.name.trim(),
			level: input.level,
			race_id: null,
			race_name: null,
			class_id: null,
			class_name: null,
			max_hp: input.max_hp,
			max_mp: input.max_mp,
			init_bonus: input.init_bonus || 'd8',
			data: baseData,
			computed,
			campaigns: [],
			can_edit: true,
			created_at: nowIso,
			updated_at: nowIso
		};
		const envelope: LocalCharacterEnvelope = {
			localId,
			cloudId: null,
			schemaVersion: VAULT_SCHEMA_VERSION,
			syncStatus: 'local_only',
			localUpdatedAt: nowIso,
			cloudUpdatedAt: null,
			record
		};
		await this.adapter.putCharacter(envelope);
		await this.recordAuthenticatedUserIfNeeded();
		this.syncBackendState();
		this.upsertStateEnvelope(envelope);
		this.notifyCrossTabChange();
		return envelope;
	}

	async cacheCloudCharacterLocally(
		cloudRecord: CharacterFullRecord
	): Promise<LocalCharacterEnvelope> {
		await this.init();
		const existing = this.getByCloudId(cloudRecord.id);
		const nowIso = cloudRecord.updated_at ?? nowIsoString();
		const envelope: LocalCharacterEnvelope = {
			localId: existing?.localId ?? generateLocalId(),
			cloudId: cloudRecord.id,
			schemaVersion: VAULT_SCHEMA_VERSION,
			syncStatus: 'synced',
			localUpdatedAt: nowIso,
			cloudUpdatedAt: cloudRecord.updated_at ?? nowIso,
			record: { ...cloudRecord, can_edit: cloudRecord.can_edit ?? true }
		};
		await this.adapter.putCharacter(envelope);
		await this.recordAuthenticatedUserIfNeeded(
			cloudRecord.user_id && cloudRecord.user_id !== 'local' ? cloudRecord.user_id : null
		);
		this.syncBackendState();
		this.upsertStateEnvelope(envelope);
		this.notifyCrossTabChange();
		return envelope;
	}

	async backupCharacterToCloud(
		localId: string,
		options?: { campaignId?: string | null }
	): Promise<LocalCharacterEnvelope> {
		await this.init();
		if (!this.cloud.isAuthenticated()) {
			throw new Error('Sign in to back up characters to your cloud account.');
		}
		const env = this.getByLocalId(localId);
		if (!env) {
			throw new Error('Character not found in browser vault.');
		}
		const preflightLocalUpdatedAt = env.localUpdatedAt;

		const rec = env.record;
		const payload = {
			name: rec.name,
			level: rec.level,
			race_id: rec.race_id,
			class_id: rec.class_id,
			max_hp: rec.max_hp,
			max_mp: rec.max_mp,
			init_bonus: rec.init_bonus,
			data: rec.data
		};

		let savedCloud: CharacterFullRecord;
		if (env.cloudId) {
			try {
				savedCloud = await this.cloud.updateCloudCharacter(env.cloudId, payload);
				if (options?.campaignId) {
					await this.cloud.assignToCampaign(options.campaignId, savedCloud.id);
				}
			} catch (err) {
				const msg = err instanceof Error ? err.message.toLowerCase() : '';
				if (msg.includes('not found') || msg.includes('404')) {
					savedCloud = await this.cloud.createCloudCharacter({
						...payload,
						campaign_id: options?.campaignId || null,
						active: true
					});
				} else {
					throw err;
				}
			}
		} else {
			savedCloud = await this.cloud.createCloudCharacter({
				...payload,
				campaign_id: options?.campaignId || null,
				active: true
			});
		}

		const syncedTime = savedCloud.updated_at ?? nowIsoString();
		const liveEnv = this.getByLocalId(localId);
		if (!liveEnv) {
			// Character was removed locally while the cloud push was in-flight; do not resurrect it
			this.meta = await this.adapter.setMeta({ lastCloudSyncAt: nowIsoString() });
			return {
				...env,
				cloudId: savedCloud.id,
				syncStatus: 'synced',
				localUpdatedAt: syncedTime,
				cloudUpdatedAt: syncedTime,
				record: { ...savedCloud, can_edit: true }
			};
		}

		const localEditedInFlight = liveEnv.localUpdatedAt !== preflightLocalUpdatedAt;
		const updatedEnv: LocalCharacterEnvelope = localEditedInFlight
			? {
					...liveEnv,
					cloudId: savedCloud.id,
					cloudUpdatedAt: syncedTime,
					syncStatus: 'local_modified',
					record: {
						...liveEnv.record,
						id: savedCloud.id,
						user_id: savedCloud.user_id ?? liveEnv.record.user_id,
						campaigns: savedCloud.campaigns ?? liveEnv.record.campaigns,
						can_edit: true
					}
				}
			: {
					...liveEnv,
					cloudId: savedCloud.id,
					syncStatus: 'synced',
					localUpdatedAt: syncedTime,
					cloudUpdatedAt: syncedTime,
					record: { ...savedCloud, can_edit: true }
				};

		await this.adapter.putCharacter(updatedEnv);
		this.syncBackendState();
		this.upsertStateEnvelope(updatedEnv);
		this.conflicts = this.conflicts.filter((c) => c.localId !== localId);
		const activeUserId = this.cloud.getUserId();
		this.meta = await this.adapter.setMeta({
			lastCloudSyncAt: nowIsoString(),
			...(activeUserId ? { lastAuthenticatedUserId: activeUserId } : {})
		});
		this.notifyCrossTabChange();
		return updatedEnv;
	}

	syncWithCloud(options?: { pushLocalOnly?: boolean }): Promise<{
		pulled: number;
		pushed: number;
		conflicts: SyncConflict[];
	}> {
		const wantPushLocalOnly = Boolean(options?.pushLocalOnly);
		if (this.syncPromise) {
			if (!wantPushLocalOnly || this.syncPushLocalOnly) {
				return this.syncPromise;
			}
			const prev = this.syncPromise;
			const followUp = prev
				.catch(() => undefined)
				.then(() => this.executeSyncWithCloud({ pushLocalOnly: true }));
			this.syncPushLocalOnly = true;
			this.syncPromise = followUp;
			void followUp.finally(() => {
				if (this.syncPromise === followUp) {
					this.syncPromise = null;
					this.syncPushLocalOnly = false;
				}
			});
			return followUp;
		}

		const run = this.executeSyncWithCloud({ pushLocalOnly: wantPushLocalOnly });
		this.syncPushLocalOnly = wantPushLocalOnly;
		this.syncPromise = run;
		void run.finally(() => {
			if (this.syncPromise === run) {
				this.syncPromise = null;
				this.syncPushLocalOnly = false;
			}
		});
		return run;
	}

	private async executeSyncWithCloud(options: { pushLocalOnly: boolean }): Promise<{
		pulled: number;
		pushed: number;
		conflicts: SyncConflict[];
	}> {
		await this.init();
		if (!this.cloud.isAuthenticated()) {
			return { pulled: 0, pushed: 0, conflicts: [] };
		}

		this.syncing = true;
		this.lastError = null;
		let pulled = 0;
		let pushed = 0;
		let mutatedStorage = false;
		const detectedConflicts: SyncConflict[] = [];

		try {
			const cloudChars = await this.cloud.fetchCloudCharacters();
			const userId = this.cloud.getUserId();
			// Only mirror characters owned by this user into their personal local vault
			const ownedCloud = cloudChars.filter(
				(c) => c.can_edit !== false && (!userId || c.user_id === userId)
			);
			const cloudById: Record<string, CharacterFullRecord> = {};
			for (const c of ownedCloud) {
				cloudById[c.id] = c;
			}

			// 1. Reconcile existing local envelopes with cloud copies
			for (const env of [...this.envelopes]) {
				// Never detach, overwrite, or cross-sync envelopes owned by another account
				if (!isEnvelopeVisibleForUser(env, userId)) {
					continue;
				}
				if (env.cloudId) {
					const remote = cloudById[env.cloudId];
					if (!remote) {
						// Cloud copy was deleted; keep local copy safely as local_only
						const detached: LocalCharacterEnvelope = {
							...env,
							cloudId: null,
							cloudUpdatedAt: null,
							syncStatus: 'local_only',
							record: { ...env.record, id: env.localId }
						};
						await this.adapter.putCharacter(detached);
						this.upsertStateEnvelope(detached);
						mutatedStorage = true;
						continue;
					}

					const remoteTime = Date.parse(remote.updated_at ?? '') || 0;
					const lastKnownCloudTime = Date.parse(env.cloudUpdatedAt ?? '') || 0;
					const normalizedRemoteAt = normalizeIsoTimestamp(remote.updated_at);
					const normalizedKnownAt = normalizeIsoTimestamp(env.cloudUpdatedAt);
					const remoteChanged =
						normalizedRemoteAt !== normalizedKnownAt && remoteTime >= lastKnownCloudTime;

					if (env.syncStatus === 'local_modified' || env.syncStatus === 'cloud_conflict') {
						if (remoteChanged) {
							const conflicted: LocalCharacterEnvelope = {
								...env,
								syncStatus: 'cloud_conflict'
							};
							await this.adapter.putCharacter(conflicted);
							this.upsertStateEnvelope(conflicted);
							mutatedStorage = true;
							detectedConflicts.push({
								localId: env.localId,
								cloudId: remote.id,
								local: conflicted,
								cloud: remote
							});
						} else {
							await this.backupCharacterToCloud(env.localId);
							pushed += 1;
							mutatedStorage = true;
						}
					} else if (remoteChanged) {
						const refreshed: LocalCharacterEnvelope = {
							...env,
							syncStatus: 'synced',
							localUpdatedAt: remote.updated_at ?? nowIsoString(),
							cloudUpdatedAt: remote.updated_at ?? nowIsoString(),
							record: { ...remote, can_edit: true }
						};
						await this.adapter.putCharacter(refreshed);
						this.upsertStateEnvelope(refreshed);
						pulled += 1;
						mutatedStorage = true;
					}
				} else if (options.pushLocalOnly) {
					await this.backupCharacterToCloud(env.localId);
					pushed += 1;
					mutatedStorage = true;
				}
			}

			// 2. Pull cloud characters that aren't in local vault yet
			const existingCloudIds = this.envelopes
				.map((e) => e.cloudId)
				.filter((id): id is string => Boolean(id));
			for (const remote of ownedCloud) {
				if (existingCloudIds.includes(remote.id)) continue;
				await this.cacheCloudCharacterLocally(remote);
				pulled += 1;
				mutatedStorage = true;
			}

			this.conflicts = detectedConflicts;
			this.meta = await this.adapter.setMeta({
				lastCloudSyncAt: nowIsoString(),
				...(userId ? { lastAuthenticatedUserId: userId } : {})
			});
			if (mutatedStorage) {
				this.syncBackendState();
				this.notifyCrossTabChange();
			}
			return { pulled, pushed, conflicts: detectedConflicts };
		} catch (err) {
			this.lastError = err instanceof Error ? err.message : 'Cloud backup sync failed.';
			throw err;
		} finally {
			this.syncing = false;
		}
	}

	async resolveConflict(
		localId: string,
		choice: 'keep_local' | 'use_cloud' | 'keep_both'
	): Promise<void> {
		const conflict = this.conflicts.find((c) => c.localId === localId);
		if (!conflict) return;

		if (choice === 'keep_local') {
			await this.backupCharacterToCloud(localId);
		} else if (choice === 'use_cloud') {
			const updated: LocalCharacterEnvelope = {
				...conflict.local,
				syncStatus: 'synced',
				localUpdatedAt: conflict.cloud.updated_at ?? nowIsoString(),
				cloudUpdatedAt: conflict.cloud.updated_at ?? nowIsoString(),
				record: { ...conflict.cloud, can_edit: true }
			};
			await this.adapter.putCharacter(updated);
			this.syncBackendState();
			this.upsertStateEnvelope(updated);
			this.notifyCrossTabChange();
		} else if (choice === 'keep_both') {
			// Save cloud version under the existing envelope, fork local version as a brand new local-only hero
			const nowIso = nowIsoString();
			const forkedLocalId = generateLocalId();
			const forked: LocalCharacterEnvelope = {
				...conflict.local,
				localId: forkedLocalId,
				cloudId: null,
				cloudUpdatedAt: null,
				syncStatus: 'local_only',
				localUpdatedAt: nowIso,
				record: {
					...conflict.local.record,
					id: forkedLocalId,
					name: `${conflict.local.record.name} (Local Copy)`,
					updated_at: nowIso
				}
			};
			const cloudSynced: LocalCharacterEnvelope = {
				...conflict.local,
				syncStatus: 'synced',
				localUpdatedAt: conflict.cloud.updated_at ?? nowIso,
				cloudUpdatedAt: conflict.cloud.updated_at ?? nowIso,
				record: { ...conflict.cloud, can_edit: true }
			};
			await this.adapter.putCharacters([cloudSynced, forked]);
			this.syncBackendState();
			this.upsertStateEnvelope(cloudSynced);
			this.upsertStateEnvelope(forked);
			this.notifyCrossTabChange();
		}

		this.conflicts = this.conflicts.filter((c) => c.localId !== localId);
	}

	async deleteLocalCharacter(
		idOrLocalId: string,
		options?: { alsoDeleteCloud?: boolean }
	): Promise<boolean> {
		await this.init();
		const targetKey = idOrLocalId.trim();
		if (!targetKey) return false;

		let env = this.getByLocalId(targetKey);
		if (!env) {
			const recordMatches = this.envelopes.filter(
				(e) => e.record.id === targetKey || e.cloudId === targetKey
			);
			if (recordMatches.length === 1) {
				env = recordMatches[0];
			}
		}
		if (!env) {
			env = await this.adapter.getCharacter(targetKey);
		}
		if (!env) return false;

		const resolvedLocalId = env.localId;

		if (options?.alsoDeleteCloud && env.cloudId && this.cloud.isAuthenticated()) {
			await this.cloud.deleteCloudCharacter(env.cloudId);
		}

		await this.adapter.deleteCharacter(resolvedLocalId);
		this.syncBackendState();
		this.initSeq += 1;
		this.envelopes = this.envelopes.filter((e) => e.localId !== resolvedLocalId);
		this.conflicts = this.conflicts.filter((c) => c.localId !== resolvedLocalId);
		this.notifyCrossTabChange();
		return true;
	}

	async setAutoCloudBackup(enabled: boolean): Promise<void> {
		await this.init();
		this.meta = await this.adapter.setMeta({ autoCloudBackup: enabled });
	}

	async setClearCloudCopiesOnSignOut(enabled: boolean): Promise<void> {
		await this.init();
		this.meta = await this.adapter.setMeta({ clearCloudCopiesOnSignOut: enabled });
	}

	async clearCachedCloudCopies(options?: {
		userId?: string | null;
		includeLocalModified?: boolean;
	}): Promise<number> {
		await this.init();
		const targetUserId =
			options?.userId ?? this.cloud.getUserId() ?? this.meta.lastAuthenticatedUserId;
		const includeLocalModified = options?.includeLocalModified ?? true;

		const toRemove = this.envelopes.filter((env) => {
			if (!env.cloudId) return false;
			if (!includeLocalModified && env.syncStatus !== 'synced') return false;
			const rawOwner = env.record.user_id?.trim() ?? '';
			const ownerId = rawOwner && rawOwner !== 'local' ? rawOwner : null;
			if (targetUserId) {
				return ownerId === targetUserId || ownerId === null;
			}
			return true;
		});

		const removedIds: Record<string, true> = Object.create(null);
		let removedCount = 0;
		for (const env of toRemove) {
			await this.adapter.deleteCharacter(env.localId);
			removedIds[env.localId] = true;
			removedCount += 1;
		}

		const activeUserId = this.cloud.getUserId();
		if (!activeUserId && this.meta.lastAuthenticatedUserId !== null) {
			this.meta = await this.adapter.setMeta({ lastAuthenticatedUserId: null });
		}

		if (removedCount > 0) {
			this.syncBackendState();
			this.initSeq += 1;
			this.envelopes = this.envelopes.filter((e) => !removedIds[e.localId]);
			this.conflicts = this.conflicts.filter((c) => !removedIds[c.localId]);
			this.notifyCrossTabChange();
		}

		return removedCount;
	}

	buildVaultBackupBundle(): VaultBackupBundle {
		return createVaultBackupBundle(this.visibleEnvelopes, loadSavedSourcesPreference());
	}

	async exportVaultBackupFile(): Promise<{ filename: string; count: number }> {
		await this.init();
		const bundle = this.buildVaultBackupBundle();
		const stamp = nowIsoString().slice(0, 10);
		const filename = `lastarc-vault-${stamp}.lastarc.json`;
		triggerJsonDownload(filename, bundle);
		this.meta = await this.adapter.setMeta({ lastFileBackupAt: nowIsoString() });
		return { filename, count: bundle.characters.length };
	}

	async exportSingleCharacterFile(localId: string): Promise<{ filename: string }> {
		await this.init();
		const env = this.getByLocalId(localId);
		if (!env || !this.isVisibleEnvelope(env)) {
			throw new Error('Character not found in browser vault.');
		}
		const payload = createSingleCharacterExport(env);
		const filename = `${slugifyFilename(env.record.name)}.lastarc-character.json`;
		triggerJsonDownload(filename, payload);
		return { filename };
	}

	async importBackupJson(
		rawText: string,
		mode: 'merge' | 'replace' = 'merge'
	): Promise<{ kind: 'vault' | 'character'; addedCount: number; updatedCount: number }> {
		await this.init();
		const parsed = parseBackupPayload(rawText);
		const activeUserId = this.cloud.getUserId();
		const lastAuthUserId = this.meta.lastAuthenticatedUserId;
		const visible = this.envelopes.filter((e) =>
			isEnvelopeVisibleForUser(e, activeUserId, lastAuthUserId)
		);
		const hidden = this.envelopes.filter(
			(e) => !isEnvelopeVisibleForUser(e, activeUserId, lastAuthUserId)
		);
		const hiddenLocalIds: Record<string, true> = Object.create(null);
		const hiddenCloudIds: Record<string, true> = Object.create(null);
		for (const env of hidden) {
			hiddenLocalIds[env.localId] = true;
			if (env.cloudId) {
				hiddenCloudIds[env.cloudId] = true;
			}
		}

		const sanitizedIncoming = parsed.characters.map((env) => {
			const collidesWithHidden =
				Boolean(hiddenLocalIds[env.localId]) ||
				(env.cloudId !== null && Boolean(hiddenCloudIds[env.cloudId]));
			const rawOwner = env.record.user_id?.trim() ?? '';
			const ownerId = rawOwner && rawOwner !== 'local' ? rawOwner : null;
			const foreignOwned = !activeUserId
				? ownerId !== null || env.cloudId !== null
				: ownerId !== null && ownerId !== activeUserId;

			if (!collidesWithHidden && !foreignOwned) {
				return env;
			}
			const nextLocalId = hiddenLocalIds[env.localId] ? generateLocalId() : env.localId;
			return {
				...env,
				localId: nextLocalId,
				cloudId: null,
				cloudUpdatedAt: null,
				syncStatus: 'local_only' as const,
				record: {
					...env.record,
					id: nextLocalId,
					user_id: activeUserId ?? 'local'
				}
			};
		});

		const { merged, addedCount, updatedCount } = mergeImportedCharacters(
			visible,
			sanitizedIncoming,
			mode
		);

		const mergedLocalIds: Record<string, true> = Object.create(null);
		for (const env of merged) {
			mergedLocalIds[env.localId] = true;
		}
		const removedVisibleIds =
			mode === 'replace' ? visible.map((e) => e.localId).filter((id) => !mergedLocalIds[id]) : [];

		for (const localId of removedVisibleIds) {
			await this.adapter.deleteCharacter(localId);
		}
		await this.adapter.putCharacters(merged);
		this.syncBackendState();
		this.initSeq += 1;
		this.envelopes = sortEnvelopes([...hidden, ...merged]);
		if (removedVisibleIds.length > 0) {
			const removedLookup: Record<string, true> = Object.create(null);
			for (const id of removedVisibleIds) {
				removedLookup[id] = true;
			}
			this.conflicts = this.conflicts.filter((c) => !removedLookup[c.localId]);
		}
		this.notifyCrossTabChange();

		if (parsed.sourcesPreference) {
			saveSourcesPreference(parsed.sourcesPreference);
		}

		return { kind: parsed.kind, addedCount, updatedCount };
	}
}

export const characterVault = new CharacterVaultStore();

if (typeof window !== 'undefined') {
	characterVault.attachBrowserSync();
	void characterVault.init();
	if (import.meta.hot) {
		import.meta.hot.dispose(() => {
			characterVault.detachBrowserSync();
		});
	}
}
