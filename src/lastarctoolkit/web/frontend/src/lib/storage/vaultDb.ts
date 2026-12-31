import {
	DEFAULT_VAULT_META,
	VAULT_DB_NAME,
	VAULT_DB_VERSION,
	type LocalCharacterEnvelope,
	type VaultMeta,
	type VaultStorageAdapter,
	type VaultStorageBackend
} from './types.js';

const CHARS_STORE = 'characters';
const META_STORE = 'meta';
const ENCOUNTERS_STORE = 'encounters';
const META_RECORD_KEY = 'vault_meta';

export const LS_CHARACTERS_KEY = 'lastarc.vault.characters.v1';
export const LS_META_KEY = 'lastarc.vault.meta.v1';
const TOMBSTONE_TTL_MS = 30 * 24 * 60 * 60 * 1000;

function sanitizeTombstones(value: unknown, nowMs = Date.now()): Record<string, string> {
	if (!value || typeof value !== 'object' || Array.isArray(value)) {
		return {};
	}
	const result: Record<string, string> = {};
	for (const [id, ts] of Object.entries(value as Record<string, unknown>)) {
		const cleanId = id.trim();
		if (!cleanId || typeof ts !== 'string' || !ts.trim()) continue;
		const parsed = Date.parse(ts);
		if (!Number.isFinite(parsed)) continue;
		if (nowMs - parsed > TOMBSTONE_TTL_MS) continue;
		result[cleanId] = ts;
	}
	return result;
}

function mergeTombstoneMaps(
	...maps: Array<Record<string, string> | undefined>
): Record<string, string> {
	const nowMs = Date.now();
	const merged: Record<string, string> = {};
	for (const map of maps) {
		if (!map) continue;
		for (const [id, ts] of Object.entries(sanitizeTombstones(map, nowMs))) {
			const prev = merged[id];
			if (!prev || (Date.parse(ts) || 0) >= (Date.parse(prev) || 0)) {
				merged[id] = ts;
			}
		}
	}
	return merged;
}

function tombstonesEqual(a: Record<string, string>, b: Record<string, string>): boolean {
	const aKeys = Object.keys(a);
	const bKeys = Object.keys(b);
	if (aKeys.length !== bKeys.length) return false;
	for (const key of aKeys) {
		if (a[key] !== b[key]) return false;
	}
	return true;
}

function normalizeVaultMeta(raw?: Partial<VaultMeta> | null): VaultMeta {
	const base = raw && typeof raw === 'object' && !Array.isArray(raw) ? raw : {};
	const lastAuthenticatedUserId =
		typeof base.lastAuthenticatedUserId === 'string' && base.lastAuthenticatedUserId.trim()
			? base.lastAuthenticatedUserId.trim()
			: null;
	return {
		lastFileBackupAt:
			typeof base.lastFileBackupAt === 'string' && base.lastFileBackupAt.trim()
				? base.lastFileBackupAt
				: null,
		lastCloudSyncAt:
			typeof base.lastCloudSyncAt === 'string' && base.lastCloudSyncAt.trim()
				? base.lastCloudSyncAt
				: null,
		autoCloudBackup:
			typeof base.autoCloudBackup === 'boolean'
				? base.autoCloudBackup
				: DEFAULT_VAULT_META.autoCloudBackup,
		lastAuthenticatedUserId,
		clearCloudCopiesOnSignOut:
			typeof base.clearCloudCopiesOnSignOut === 'boolean'
				? base.clearCloudCopiesOnSignOut
				: DEFAULT_VAULT_META.clearCloudCopiesOnSignOut,
		deletedLocalIds: sanitizeTombstones(base.deletedLocalIds)
	};
}

function isValidEnvelope(value: unknown): value is LocalCharacterEnvelope {
	if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
	const candidate = value as Partial<LocalCharacterEnvelope>;
	if (typeof candidate.localId !== 'string' || !candidate.localId.trim()) return false;
	if (
		!candidate.record ||
		typeof candidate.record !== 'object' ||
		Array.isArray(candidate.record)
	) {
		return false;
	}
	return true;
}

function sortEnvelopes(list: LocalCharacterEnvelope[]): LocalCharacterEnvelope[] {
	const byId = new Map<string, LocalCharacterEnvelope>();
	for (const env of list) {
		if (!isValidEnvelope(env)) continue;
		const existing = byId.get(env.localId);
		if (!existing) {
			byId.set(env.localId, env);
		} else {
			const existingTime = Date.parse(existing.localUpdatedAt ?? '') || 0;
			const nextTime = Date.parse(env.localUpdatedAt ?? '') || 0;
			if (nextTime >= existingTime) {
				byId.set(env.localId, env);
			}
		}
	}
	return [...byId.values()].sort((a, b) => {
		const aTime = Date.parse(a.localUpdatedAt ?? '') || 0;
		const bTime = Date.parse(b.localUpdatedAt ?? '') || 0;
		if (bTime !== aTime) return bTime - aTime;
		const aName = typeof a.record?.name === 'string' ? a.record.name : '';
		const bName = typeof b.record?.name === 'string' ? b.record.name : '';
		return aName.localeCompare(bName);
	});
}

function cloneEnvelope(envelope: LocalCharacterEnvelope): LocalCharacterEnvelope {
	return JSON.parse(JSON.stringify(envelope)) as LocalCharacterEnvelope;
}

/**
 * Strip the bulky derived `record.computed` blob before writing to the compact
 * `localStorage` mirror so dozens of characters stay well within the ~5 MB
 * `localStorage` quota. The sheet calculator deterministically recomputes it
 * from `record.data` whenever a character is restored from the mirror.
 */
export function stripComputedForMirror(envelope: LocalCharacterEnvelope): LocalCharacterEnvelope {
	const cloned = cloneEnvelope(envelope);
	if (cloned.record && 'computed' in cloned.record) {
		delete cloned.record.computed;
	}
	return cloned;
}

export function createMemoryVaultAdapter(
	initial: LocalCharacterEnvelope[] = [],
	initialMeta: Partial<VaultMeta> = {}
): VaultStorageAdapter {
	const store = new Map<string, LocalCharacterEnvelope>();
	for (const env of initial) {
		store.set(env.localId, cloneEnvelope(env));
	}
	let meta: VaultMeta = normalizeVaultMeta(initialMeta);

	return {
		getBackend: () => 'memory',
		async listCharacters() {
			return sortEnvelopes([...store.values()].map(cloneEnvelope));
		},
		async getCharacter(localId) {
			const found = store.get(localId);
			return found ? cloneEnvelope(found) : null;
		},
		async putCharacter(envelope) {
			store.set(envelope.localId, cloneEnvelope(envelope));
		},
		async putCharacters(envelopes) {
			for (const env of envelopes) {
				store.set(env.localId, cloneEnvelope(env));
			}
		},
		async replaceCharacters(envelopes) {
			store.clear();
			for (const env of envelopes) {
				store.set(env.localId, cloneEnvelope(env));
			}
		},
		async deleteCharacter(localId) {
			store.delete(localId);
		},
		async clearCharacters() {
			store.clear();
		},
		async getMeta() {
			return normalizeVaultMeta(meta);
		},
		async setMeta(patch) {
			meta = normalizeVaultMeta({ ...meta, ...patch });
			return normalizeVaultMeta(meta);
		}
	};
}

export function createLocalStorageAdapter(
	storage: Storage,
	options: { compact?: boolean } = {}
): VaultStorageAdapter {
	const compact = options.compact ?? true;
	const normalize = (env: LocalCharacterEnvelope) =>
		compact ? stripComputedForMirror(env) : cloneEnvelope(env);

	function readAll(): LocalCharacterEnvelope[] {
		try {
			const raw = storage.getItem(LS_CHARACTERS_KEY);
			if (!raw) return [];
			const parsed = JSON.parse(raw) as unknown;
			return Array.isArray(parsed) ? parsed.filter(isValidEnvelope) : [];
		} catch {
			return [];
		}
	}

	function writeAll(list: LocalCharacterEnvelope[]): void {
		storage.setItem(LS_CHARACTERS_KEY, JSON.stringify(list));
	}

	function readMeta(): VaultMeta {
		try {
			const raw = storage.getItem(LS_META_KEY);
			if (!raw) return normalizeVaultMeta();
			const parsed = JSON.parse(raw) as unknown;
			if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
				return normalizeVaultMeta();
			}
			return normalizeVaultMeta(parsed as Partial<VaultMeta>);
		} catch {
			return normalizeVaultMeta();
		}
	}

	return {
		getBackend: () => 'localstorage',
		async listCharacters() {
			return sortEnvelopes(readAll());
		},
		async getCharacter(localId) {
			return readAll().find((item) => item.localId === localId) ?? null;
		},
		async putCharacter(envelope) {
			const list = readAll();
			const idx = list.findIndex((item) => item.localId === envelope.localId);
			const next = normalize(envelope);
			if (idx >= 0) list[idx] = next;
			else list.push(next);
			writeAll(list);
		},
		async putCharacters(envelopes) {
			const map = new Map(readAll().map((item) => [item.localId, item]));
			for (const env of envelopes) {
				map.set(env.localId, normalize(env));
			}
			writeAll([...map.values()]);
		},
		async replaceCharacters(envelopes) {
			const map = new Map<string, LocalCharacterEnvelope>();
			for (const env of envelopes) {
				if (!isValidEnvelope(env)) continue;
				map.set(env.localId, normalize(env));
			}
			writeAll([...map.values()]);
		},
		async deleteCharacter(localId) {
			writeAll(readAll().filter((item) => item.localId !== localId));
		},
		async clearCharacters() {
			writeAll([]);
		},
		async getMeta() {
			return readMeta();
		},
		async setMeta(patch) {
			const next = normalizeVaultMeta({ ...readMeta(), ...patch });
			storage.setItem(LS_META_KEY, JSON.stringify(next));
			return next;
		}
	};
}

function openVaultIndexedDb(onInvalidate: () => void): Promise<IDBDatabase> {
	return new Promise((resolve, reject) => {
		let req: IDBOpenDBRequest;
		try {
			req = indexedDB.open(VAULT_DB_NAME, VAULT_DB_VERSION);
		} catch (err) {
			reject(err instanceof Error ? err : new Error('Failed to open IndexedDB vault.'));
			return;
		}

		req.onupgradeneeded = () => {
			const db = req.result;
			if (!db.objectStoreNames.contains(CHARS_STORE)) {
				const charStore = db.createObjectStore(CHARS_STORE, { keyPath: 'localId' });
				charStore.createIndex('cloudId', 'cloudId', { unique: false });
				charStore.createIndex('localUpdatedAt', 'localUpdatedAt', { unique: false });
			}
			if (!db.objectStoreNames.contains(META_STORE)) {
				db.createObjectStore(META_STORE, { keyPath: 'key' });
			}
			if (!db.objectStoreNames.contains(ENCOUNTERS_STORE)) {
				db.createObjectStore(ENCOUNTERS_STORE, { keyPath: 'localId' });
			}
		};
		req.onblocked = () => {
			reject(new Error('IndexedDB vault upgrade is blocked by another open tab.'));
		};
		req.onsuccess = () => {
			const db = req.result;
			db.onversionchange = () => {
				db.close();
				onInvalidate();
			};
			db.onclose = () => {
				onInvalidate();
			};
			resolve(db);
		};
		req.onerror = () => reject(req.error ?? new Error('Failed to open IndexedDB vault.'));
	});
}

const RETRYABLE_IDB_ERROR_NAMES = new Set([
	'InvalidStateError',
	'TransactionInactiveError',
	'AbortError',
	'UnknownError'
]);

function isRetryableIdbConnectionError(err: unknown): boolean {
	if (!err || typeof err !== 'object') return false;
	const name = (err as { name?: unknown }).name;
	if (typeof name === 'string' && RETRYABLE_IDB_ERROR_NAMES.has(name)) {
		return true;
	}
	const message = (err as { message?: unknown }).message;
	if (typeof message === 'string') {
		const lower = message.toLowerCase();
		if (
			lower.includes('database connection is closing') ||
			lower.includes('connection to indexed database') ||
			lower.includes('connection has been closed')
		) {
			return true;
		}
	}
	return false;
}

export function createIndexedDbAdapter(): VaultStorageAdapter {
	let dbPromise: Promise<IDBDatabase> | null = null;

	function resetDb() {
		dbPromise = null;
	}

	function closeAndResetDb(staleDb?: IDBDatabase | null) {
		dbPromise = null;
		if (staleDb) {
			try {
				staleDb.close();
			} catch {
				// Ignore errors closing an already-closed handle
			}
		}
	}

	function getDb(): Promise<IDBDatabase> {
		if (!dbPromise) {
			const pending = openVaultIndexedDb(resetDb).catch((err) => {
				if (dbPromise === pending) {
					dbPromise = null;
				}
				throw err;
			});
			dbPromise = pending;
		}
		return dbPromise;
	}

	async function runTx<T>(
		storeName: string,
		mode: IDBTransactionMode,
		executor: (store: IDBObjectStore) => IDBRequest<T>,
		attempt = 0
	): Promise<T> {
		const db = await getDb();
		try {
			return await new Promise<T>((resolve, reject) => {
				let tx: IDBTransaction;
				try {
					tx = db.transaction(storeName, mode);
				} catch (err) {
					reject(err);
					return;
				}
				const store = tx.objectStore(storeName);
				const req = executor(store);
				let resultValue: T;
				let hasResult = false;

				req.onsuccess = () => {
					resultValue = req.result;
					hasResult = true;
					if (mode === 'readonly') {
						resolve(resultValue);
					}
				};
				req.onerror = () => reject(req.error ?? new Error('IndexedDB request failed.'));
				tx.oncomplete = () => {
					if (mode !== 'readonly') {
						resolve(resultValue);
					} else if (hasResult) {
						resolve(resultValue);
					}
				};
				tx.onerror = () =>
					reject(tx.error ?? req.error ?? new Error('IndexedDB transaction failed.'));
				tx.onabort = () =>
					reject(tx.error ?? new Error('IndexedDB transaction was aborted before committing.'));
			});
		} catch (err) {
			// Only retry connection-closing errors, closing the stale handle before reopening.
			if (attempt === 0 && isRetryableIdbConnectionError(err)) {
				closeAndResetDb(db);
				return runTx(storeName, mode, executor, 1);
			}
			throw err;
		}
	}

	async function runBatchPut(envelopes: LocalCharacterEnvelope[], attempt = 0): Promise<void> {
		const db = await getDb();
		try {
			await new Promise<void>((resolve, reject) => {
				let tx: IDBTransaction;
				try {
					tx = db.transaction(CHARS_STORE, 'readwrite');
				} catch (err) {
					reject(err);
					return;
				}
				const store = tx.objectStore(CHARS_STORE);
				for (const env of envelopes) {
					store.put(cloneEnvelope(env));
				}
				tx.oncomplete = () => resolve();
				tx.onerror = () => reject(tx.error ?? new Error('IndexedDB batch write failed.'));
				tx.onabort = () =>
					reject(tx.error ?? new Error('IndexedDB batch write was aborted before committing.'));
			});
		} catch (err) {
			if (attempt === 0 && isRetryableIdbConnectionError(err)) {
				closeAndResetDb(db);
				return runBatchPut(envelopes, 1);
			}
			throw err;
		}
	}

	async function runReplaceAll(envelopes: LocalCharacterEnvelope[], attempt = 0): Promise<void> {
		const db = await getDb();
		try {
			await new Promise<void>((resolve, reject) => {
				let tx: IDBTransaction;
				try {
					tx = db.transaction(CHARS_STORE, 'readwrite');
				} catch (err) {
					reject(err);
					return;
				}
				const store = tx.objectStore(CHARS_STORE);
				store.clear();
				for (const env of envelopes) {
					store.put(cloneEnvelope(env));
				}
				tx.oncomplete = () => resolve();
				tx.onerror = () => reject(tx.error ?? new Error('IndexedDB replace write failed.'));
				tx.onabort = () =>
					reject(tx.error ?? new Error('IndexedDB replace write was aborted before committing.'));
			});
		} catch (err) {
			if (attempt === 0 && isRetryableIdbConnectionError(err)) {
				closeAndResetDb(db);
				return runReplaceAll(envelopes, 1);
			}
			throw err;
		}
	}

	async function runMetaUpdate(patch: Partial<VaultMeta>, attempt = 0): Promise<VaultMeta> {
		const db = await getDb();
		try {
			return await new Promise<VaultMeta>((resolve, reject) => {
				let tx: IDBTransaction;
				try {
					tx = db.transaction(META_STORE, 'readwrite');
				} catch (err) {
					reject(err);
					return;
				}
				const store = tx.objectStore(META_STORE);
				const getReq = store.get(META_RECORD_KEY);
				let nextMeta: VaultMeta = normalizeVaultMeta(patch);

				getReq.onsuccess = () => {
					const row = getReq.result as { key: string; value?: Partial<VaultMeta> } | undefined;
					nextMeta = normalizeVaultMeta({ ...(row?.value ?? {}), ...patch });
					try {
						const putReq = store.put({ key: META_RECORD_KEY, value: nextMeta });
						putReq.onerror = () =>
							reject(putReq.error ?? new Error('IndexedDB meta write failed.'));
					} catch (err) {
						reject(err);
					}
				};
				getReq.onerror = () => reject(getReq.error ?? new Error('IndexedDB meta read failed.'));
				tx.oncomplete = () => resolve(nextMeta);
				tx.onerror = () =>
					reject(tx.error ?? getReq.error ?? new Error('IndexedDB meta transaction failed.'));
				tx.onabort = () =>
					reject(
						tx.error ?? new Error('IndexedDB meta transaction was aborted before committing.')
					);
			});
		} catch (err) {
			if (attempt === 0 && isRetryableIdbConnectionError(err)) {
				closeAndResetDb(db);
				return runMetaUpdate(patch, 1);
			}
			throw err;
		}
	}

	return {
		getBackend: () => 'indexeddb',
		async listCharacters() {
			const rows = await runTx<LocalCharacterEnvelope[]>(CHARS_STORE, 'readonly', (store) =>
				store.getAll()
			);
			return sortEnvelopes(rows ?? []);
		},
		async getCharacter(localId) {
			const row = await runTx<LocalCharacterEnvelope | undefined>(
				CHARS_STORE,
				'readonly',
				(store) => store.get(localId)
			);
			return row && isValidEnvelope(row) ? row : null;
		},
		async putCharacter(envelope) {
			await runTx(CHARS_STORE, 'readwrite', (store) => store.put(cloneEnvelope(envelope)));
		},
		async putCharacters(envelopes) {
			await runBatchPut(envelopes);
		},
		async replaceCharacters(envelopes) {
			await runReplaceAll(envelopes);
		},
		async deleteCharacter(localId) {
			await runTx(CHARS_STORE, 'readwrite', (store) => store.delete(localId));
		},
		async clearCharacters() {
			await runTx(CHARS_STORE, 'readwrite', (store) => store.clear());
		},
		async getMeta() {
			const row = await runTx<{ key: string; value: VaultMeta } | undefined>(
				META_STORE,
				'readonly',
				(store) => store.get(META_RECORD_KEY)
			);
			return normalizeVaultMeta(row?.value);
		},
		async setMeta(patch) {
			return runMetaUpdate(patch);
		}
	};
}

function mergePrimaryAndMirror(
	primary: LocalCharacterEnvelope[],
	mirror: LocalCharacterEnvelope[]
): {
	merged: LocalCharacterEnvelope[];
	recoveredFromMirror: LocalCharacterEnvelope[];
	mirrorNeedsSync: boolean;
} {
	const validPrimary = primary.filter(isValidEnvelope);
	const validMirror = mirror.filter(isValidEnvelope);

	const byId = new Map<string, LocalCharacterEnvelope>();
	for (const env of validPrimary) {
		byId.set(env.localId, env);
	}

	const recoveredFromMirror: LocalCharacterEnvelope[] = [];
	const mirrorIds = new Set<string>();
	let mirrorNeedsSync = validMirror.length !== mirror.length;

	for (const env of validMirror) {
		mirrorIds.add(env.localId);
		const existing = byId.get(env.localId);
		if (!existing) {
			byId.set(env.localId, env);
			recoveredFromMirror.push(env);
		} else {
			const primaryTime = Date.parse(existing.localUpdatedAt ?? '') || 0;
			const mirrorTime = Date.parse(env.localUpdatedAt ?? '') || 0;
			if (mirrorTime > primaryTime) {
				byId.set(env.localId, env);
				recoveredFromMirror.push(env);
			} else if (primaryTime > mirrorTime) {
				mirrorNeedsSync = true;
			}
		}
	}

	for (const env of validPrimary) {
		if (!mirrorIds.has(env.localId)) {
			mirrorNeedsSync = true;
			break;
		}
	}

	return {
		merged: sortEnvelopes([...byId.values()]),
		recoveredFromMirror,
		mirrorNeedsSync
	};
}

/**
 * Dual-store resilient adapter:
 * - Uses IndexedDB as primary store (full envelopes, large quota, durable `tx.oncomplete`).
 * - Maintains a compact `localStorage` mirror (without bulky `record.computed`) so a
 *   transient IndexedDB error or eviction can never silently drop characters on refresh.
 * - Reconciles primary + mirror on reads and backfills missing/newer entries automatically.
 * - Preserves pending memory-only writes when both primary and mirror fail transiently.
 * - Propagates deletes and clears to both stores so deleted heroes never resurrect.
 */
export function createResilientVaultAdapter(params: {
	primary: VaultStorageAdapter | null;
	mirror: VaultStorageAdapter | null;
	memory: VaultStorageAdapter;
}): VaultStorageAdapter {
	const { primary, mirror, memory } = params;
	const pendingMemoryIds = new Set<string>();
	let activeBackend: VaultStorageBackend = primary
		? 'indexeddb'
		: mirror
			? 'localstorage'
			: 'memory';

	async function safeMirrorWrite(op: (m: VaultStorageAdapter) => Promise<void>): Promise<boolean> {
		if (!mirror) return false;
		try {
			await op(mirror);
			return true;
		} catch {
			return false;
		}
	}

	async function syncMirrorAtomic(envelopes: LocalCharacterEnvelope[]): Promise<boolean> {
		return safeMirrorWrite(async (m) => {
			if (m.replaceCharacters) {
				await m.replaceCharacters(envelopes);
			} else {
				await m.clearCharacters();
				if (envelopes.length > 0) await m.putCharacters(envelopes);
			}
		});
	}

	async function getPendingMemoryRows(): Promise<LocalCharacterEnvelope[]> {
		if (pendingMemoryIds.size === 0) return [];
		const rows = await memory.listCharacters();
		return rows.filter((env) => isValidEnvelope(env) && pendingMemoryIds.has(env.localId));
	}

	async function readMergedTombstones(): Promise<{
		tombstones: Record<string, string>;
		primaryTombstones: Record<string, string> | null;
		mirrorTombstones: Record<string, string> | null;
	}> {
		let primaryTombstones: Record<string, string> | null = null;
		let mirrorTombstones: Record<string, string> | null = null;
		let memoryTombstones: Record<string, string>;

		if (primary) {
			try {
				primaryTombstones = sanitizeTombstones((await primary.getMeta()).deletedLocalIds);
			} catch {
				primaryTombstones = null;
			}
		}
		if (mirror) {
			try {
				mirrorTombstones = sanitizeTombstones((await mirror.getMeta()).deletedLocalIds);
			} catch {
				mirrorTombstones = null;
			}
		}
		try {
			memoryTombstones = sanitizeTombstones((await memory.getMeta()).deletedLocalIds);
		} catch {
			memoryTombstones = {};
		}

		const tombstones = mergeTombstoneMaps(
			primaryTombstones ?? undefined,
			mirrorTombstones ?? undefined,
			memoryTombstones
		);
		return { tombstones, primaryTombstones, mirrorTombstones };
	}

	async function writeTombstonesToStores(tombstones: Record<string, string>): Promise<void> {
		if (primary) {
			try {
				await primary.setMeta({ deletedLocalIds: tombstones });
			} catch {
				// Best-effort tombstone sync to primary
			}
		}
		if (mirror) {
			try {
				await mirror.setMeta({ deletedLocalIds: tombstones });
			} catch {
				// Best-effort tombstone sync to mirror
			}
		}
		try {
			await memory.setMeta({ deletedLocalIds: tombstones });
		} catch {
			// Best-effort tombstone sync to memory
		}
	}

	async function clearTombstonesForIds(localIds: readonly string[]): Promise<void> {
		if (localIds.length === 0) return;
		const { tombstones } = await readMergedTombstones();
		let changed = false;
		const next = { ...tombstones };
		for (const id of localIds) {
			if (id in next) {
				delete next[id];
				changed = true;
			}
		}
		if (changed) {
			await writeTombstonesToStores(next);
		}
	}

	return {
		getBackend: () => activeBackend,

		async listCharacters() {
			let primaryRows: LocalCharacterEnvelope[] | null = null;
			let mirrorRows: LocalCharacterEnvelope[] | null = null;

			if (primary) {
				try {
					primaryRows = await primary.listCharacters();
				} catch {
					primaryRows = null;
				}
			}

			if (mirror) {
				try {
					mirrorRows = await mirror.listCharacters();
				} catch {
					mirrorRows = null;
				}
			}

			const { tombstones, primaryTombstones, mirrorTombstones } = await readMergedTombstones();
			const hasTombstones = Object.keys(tombstones).length > 0;
			const isDeleted = (env: LocalCharacterEnvelope) => Boolean(tombstones[env.localId]);

			if (hasTombstones) {
				// Propagate tombstones across stores if one backend missed a delete meta write
				if (
					primary &&
					primaryTombstones !== null &&
					!tombstonesEqual(primaryTombstones, tombstones)
				) {
					try {
						await primary.setMeta({ deletedLocalIds: tombstones });
					} catch {
						// Ignore transient meta write failure
					}
				}
				if (mirror && mirrorTombstones !== null && !tombstonesEqual(mirrorTombstones, tombstones)) {
					try {
						await mirror.setMeta({ deletedLocalIds: tombstones });
					} catch {
						// Ignore transient meta write failure
					}
				}
			}

			const pendingMemRows = (await getPendingMemoryRows()).filter((env) => !isDeleted(env));

			if (primaryRows !== null) {
				activeBackend = 'indexeddb';
				const stalePrimaryIds: string[] = [];
				let workingPrimary: LocalCharacterEnvelope[] = [];
				for (const env of primaryRows) {
					if (!isValidEnvelope(env)) continue;
					if (isDeleted(env)) {
						stalePrimaryIds.push(env.localId);
						continue;
					}
					workingPrimary.push(env);
				}

				// Actively purge any tombstoned records that survived a failed primary delete
				if (stalePrimaryIds.length > 0) {
					for (const staleId of stalePrimaryIds) {
						try {
							await primary!.deleteCharacter(staleId);
						} catch {
							// Keep tombstone so it remains filtered out until primary accepts the delete
						}
					}
				}

				const rawMirrorValid = (mirrorRows ?? []).filter(isValidEnvelope);
				const mirrorHadStale = rawMirrorValid.some((env) => isDeleted(env));
				const mirrorValid = rawMirrorValid.filter((env) => !isDeleted(env));
				let mirrorNeedsSync = mirrorHadStale;
				const toBackfillPrimary: LocalCharacterEnvelope[] = [];

				if (mirrorValid.length > 0 || (mirrorRows !== null && mirrorRows.length > 0)) {
					const reconciled = mergePrimaryAndMirror(workingPrimary, mirrorValid);
					workingPrimary = reconciled.merged;
					toBackfillPrimary.push(...reconciled.recoveredFromMirror);
					mirrorNeedsSync = mirrorNeedsSync || reconciled.mirrorNeedsSync;
				} else if (workingPrimary.length > 0 && mirror) {
					mirrorNeedsSync = true;
				}

				if (pendingMemRows.length > 0) {
					const memReconciled = mergePrimaryAndMirror(workingPrimary, pendingMemRows);
					workingPrimary = memReconciled.merged;
					for (const recovered of memReconciled.recoveredFromMirror) {
						if (!toBackfillPrimary.some((r) => r.localId === recovered.localId)) {
							toBackfillPrimary.push(recovered);
						}
					}
					if (memReconciled.recoveredFromMirror.length > 0 && mirror) {
						mirrorNeedsSync = true;
					}
				}

				let primaryBackfillOk = false;
				if (toBackfillPrimary.length > 0) {
					try {
						await primary!.putCharacters(toBackfillPrimary);
						primaryBackfillOk = true;
					} catch {
						// Keep recovered items in memory/mirror even if backfill fails
					}
				}

				let mirrorSyncOk = false;
				if (mirrorNeedsSync && mirror) {
					mirrorSyncOk = await syncMirrorAtomic(workingPrimary);
				}

				if (pendingMemRows.length > 0 && (primaryBackfillOk || mirrorSyncOk)) {
					for (const env of pendingMemRows) {
						pendingMemoryIds.delete(env.localId);
					}
				} else if (pendingMemRows.length > 0 && toBackfillPrimary.length === 0) {
					// Primary/mirror already has newer or equal copies of all pending memory records
					for (const env of pendingMemRows) {
						pendingMemoryIds.delete(env.localId);
					}
				}

				return sortEnvelopes(workingPrimary);
			}

			if (mirrorRows !== null) {
				activeBackend = 'localstorage';
				const rawMirrorValid = mirrorRows.filter(isValidEnvelope);
				const mirrorHadStale = rawMirrorValid.some((env) => isDeleted(env));
				const cleanMirrorRows = rawMirrorValid.filter((env) => !isDeleted(env));
				if (mirrorHadStale) {
					await syncMirrorAtomic(cleanMirrorRows);
				}
				if (pendingMemRows.length > 0) {
					const reconciled = mergePrimaryAndMirror(cleanMirrorRows, pendingMemRows);
					if (reconciled.recoveredFromMirror.length > 0) {
						const ok = await syncMirrorAtomic(reconciled.merged);
						if (ok) {
							for (const env of pendingMemRows) {
								pendingMemoryIds.delete(env.localId);
							}
						}
					} else {
						for (const env of pendingMemRows) {
							pendingMemoryIds.delete(env.localId);
						}
					}
					return reconciled.merged;
				}
				return sortEnvelopes(cleanMirrorRows);
			}

			activeBackend = 'memory';
			const memRows = await memory.listCharacters();
			return sortEnvelopes(memRows.filter((env) => !isDeleted(env)));
		},

		async getCharacter(localId) {
			const all = await this.listCharacters();
			return all.find((item) => item.localId === localId) ?? null;
		},

		async putCharacter(envelope) {
			await clearTombstonesForIds([envelope.localId]);
			let primaryOk = false;
			if (primary) {
				try {
					await primary.putCharacter(envelope);
					primaryOk = true;
				} catch {
					primaryOk = false;
				}
			}
			const mirrorOk = await safeMirrorWrite((m) => m.putCharacter(envelope));
			await memory.putCharacter(envelope);

			if (primaryOk) {
				pendingMemoryIds.delete(envelope.localId);
				activeBackend = 'indexeddb';
			} else if (mirrorOk) {
				pendingMemoryIds.delete(envelope.localId);
				activeBackend = 'localstorage';
			} else {
				pendingMemoryIds.add(envelope.localId);
				activeBackend = 'memory';
			}
		},

		async putCharacters(envelopes) {
			await clearTombstonesForIds(envelopes.map((e) => e.localId));
			let primaryOk = false;
			if (primary) {
				try {
					await primary.putCharacters(envelopes);
					primaryOk = true;
				} catch {
					primaryOk = false;
				}
			}
			const mirrorOk = await safeMirrorWrite((m) => m.putCharacters(envelopes));
			await memory.putCharacters(envelopes);

			if (primaryOk) {
				for (const env of envelopes) pendingMemoryIds.delete(env.localId);
				activeBackend = 'indexeddb';
			} else if (mirrorOk) {
				for (const env of envelopes) pendingMemoryIds.delete(env.localId);
				activeBackend = 'localstorage';
			} else {
				for (const env of envelopes) pendingMemoryIds.add(env.localId);
				activeBackend = 'memory';
			}
		},

		async replaceCharacters(envelopes) {
			await clearTombstonesForIds(envelopes.map((e) => e.localId));
			let primaryOk = false;
			if (primary) {
				try {
					if (primary.replaceCharacters) {
						await primary.replaceCharacters(envelopes);
					} else {
						await primary.clearCharacters();
						if (envelopes.length > 0) await primary.putCharacters(envelopes);
					}
					primaryOk = true;
				} catch {
					primaryOk = false;
				}
			}
			const mirrorOk = await syncMirrorAtomic(envelopes);
			if (memory.replaceCharacters) {
				await memory.replaceCharacters(envelopes);
			} else {
				await memory.clearCharacters();
				if (envelopes.length > 0) await memory.putCharacters(envelopes);
			}

			pendingMemoryIds.clear();
			if (primaryOk) {
				activeBackend = 'indexeddb';
			} else if (mirrorOk) {
				activeBackend = 'localstorage';
			} else {
				for (const env of envelopes) pendingMemoryIds.add(env.localId);
				activeBackend = 'memory';
			}
		},

		async deleteCharacter(localId) {
			const cleanId = localId.trim();
			if (!cleanId) return;
			const { tombstones } = await readMergedTombstones();
			const nextTombstones = {
				...tombstones,
				[cleanId]: new Date().toISOString()
			};
			await writeTombstonesToStores(nextTombstones);

			let primaryOk = false;
			if (primary) {
				try {
					await primary.deleteCharacter(cleanId);
					primaryOk = true;
				} catch {
					primaryOk = false;
				}
			}
			const mirrorOk = await safeMirrorWrite((m) => m.deleteCharacter(cleanId));
			await memory.deleteCharacter(cleanId);
			pendingMemoryIds.delete(cleanId);

			if (primaryOk) activeBackend = 'indexeddb';
			else if (mirrorOk) activeBackend = 'localstorage';
		},

		async clearCharacters() {
			let primaryOk = false;
			if (primary) {
				try {
					await primary.clearCharacters();
					primaryOk = true;
				} catch {
					primaryOk = false;
				}
			}
			const mirrorOk = await safeMirrorWrite((m) => m.clearCharacters());
			await memory.clearCharacters();
			pendingMemoryIds.clear();

			if (primaryOk) activeBackend = 'indexeddb';
			else if (mirrorOk) activeBackend = 'localstorage';
		},

		async getMeta() {
			const { tombstones } = await readMergedTombstones();
			if (primary) {
				try {
					return normalizeVaultMeta({ ...(await primary.getMeta()), deletedLocalIds: tombstones });
				} catch {
					// Fall through to mirror
				}
			}
			if (mirror) {
				try {
					return normalizeVaultMeta({ ...(await mirror.getMeta()), deletedLocalIds: tombstones });
				} catch {
					// Fall through to memory
				}
			}
			return normalizeVaultMeta({ ...(await memory.getMeta()), deletedLocalIds: tombstones });
		},

		async setMeta(patch) {
			let result: VaultMeta | null = null;
			if (primary) {
				try {
					result = await primary.setMeta(patch);
				} catch {
					result = null;
				}
			}
			if (mirror) {
				try {
					const mirrorResult = await mirror.setMeta(patch);
					result ??= mirrorResult;
				} catch {
					// Ignore mirror meta write failure if primary succeeded
				}
			}
			const memResult = await memory.setMeta(patch);
			return result ?? memResult;
		}
	};
}

let cachedBrowserAdapter: VaultStorageAdapter | null = null;
let persistenceRequested = false;

function requestBrowserPersistentStorage(): void {
	if (persistenceRequested) return;
	persistenceRequested = true;
	if (typeof navigator !== 'undefined' && typeof navigator.storage?.persist === 'function') {
		void navigator.storage.persist().catch(() => {});
	}
}

export function getBrowserVaultAdapter(): VaultStorageAdapter {
	if (cachedBrowserAdapter) return cachedBrowserAdapter;

	requestBrowserPersistentStorage();

	const memory = createMemoryVaultAdapter();
	const mirror =
		typeof localStorage !== 'undefined'
			? createLocalStorageAdapter(localStorage, { compact: true })
			: null;
	const primary = typeof indexedDB !== 'undefined' ? createIndexedDbAdapter() : null;

	cachedBrowserAdapter = createResilientVaultAdapter({
		primary,
		mirror,
		memory
	});
	return cachedBrowserAdapter;
}
