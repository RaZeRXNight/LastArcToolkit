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

function sortEnvelopes(list: LocalCharacterEnvelope[]): LocalCharacterEnvelope[] {
	return [...list].sort((a, b) => {
		const aTime = Date.parse(a.localUpdatedAt) || 0;
		const bTime = Date.parse(b.localUpdatedAt) || 0;
		if (bTime !== aTime) return bTime - aTime;
		return a.record.name.localeCompare(b.record.name);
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
	let meta: VaultMeta = { ...DEFAULT_VAULT_META, ...initialMeta };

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
		async deleteCharacter(localId) {
			store.delete(localId);
		},
		async clearCharacters() {
			store.clear();
		},
		async getMeta() {
			return { ...meta };
		},
		async setMeta(patch) {
			meta = { ...meta, ...patch };
			return { ...meta };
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
			return Array.isArray(parsed) ? (parsed as LocalCharacterEnvelope[]) : [];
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
			if (!raw) return { ...DEFAULT_VAULT_META };
			const parsed = JSON.parse(raw) as Partial<VaultMeta>;
			return { ...DEFAULT_VAULT_META, ...parsed };
		} catch {
			return { ...DEFAULT_VAULT_META };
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
			const next: VaultMeta = { ...readMeta(), ...patch };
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

function createIndexedDbAdapter(): VaultStorageAdapter {
	let dbPromise: Promise<IDBDatabase> | null = null;

	function resetDb() {
		dbPromise = null;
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
			// If the browser closed the IDB connection (e.g. tab sleep or versionchange),
			// reset the cached handle and retry once with a fresh connection.
			if (attempt === 0) {
				resetDb();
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
			if (attempt === 0) {
				resetDb();
				return runBatchPut(envelopes, 1);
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
			return row ?? null;
		},
		async putCharacter(envelope) {
			await runTx(CHARS_STORE, 'readwrite', (store) => store.put(cloneEnvelope(envelope)));
		},
		async putCharacters(envelopes) {
			await runBatchPut(envelopes);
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
			return { ...DEFAULT_VAULT_META, ...(row?.value ?? {}) };
		},
		async setMeta(patch) {
			const current = await this.getMeta();
			const next: VaultMeta = { ...current, ...patch };
			await runTx(META_STORE, 'readwrite', (store) =>
				store.put({ key: META_RECORD_KEY, value: next })
			);
			return next;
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
	const byId = new Map<string, LocalCharacterEnvelope>();
	for (const env of primary) {
		byId.set(env.localId, env);
	}

	const recoveredFromMirror: LocalCharacterEnvelope[] = [];
	const mirrorIds = new Set<string>();
	let mirrorNeedsSync = false;

	for (const env of mirror) {
		mirrorIds.add(env.localId);
		const existing = byId.get(env.localId);
		if (!existing) {
			byId.set(env.localId, env);
			recoveredFromMirror.push(env);
		} else {
			const primaryTime = Date.parse(existing.localUpdatedAt) || 0;
			const mirrorTime = Date.parse(env.localUpdatedAt) || 0;
			if (mirrorTime > primaryTime) {
				byId.set(env.localId, env);
				recoveredFromMirror.push(env);
			} else if (primaryTime > mirrorTime) {
				mirrorNeedsSync = true;
			}
		}
	}

	for (const env of primary) {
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
 * - Propagates deletes and clears to both stores so deleted heroes never resurrect.
 */
export function createResilientVaultAdapter(params: {
	primary: VaultStorageAdapter | null;
	mirror: VaultStorageAdapter | null;
	memory: VaultStorageAdapter;
}): VaultStorageAdapter {
	const { primary, mirror, memory } = params;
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

			if (primaryRows !== null) {
				activeBackend = 'indexeddb';
				if (mirrorRows && mirrorRows.length > 0) {
					const { merged, recoveredFromMirror, mirrorNeedsSync } = mergePrimaryAndMirror(
						primaryRows,
						mirrorRows
					);
					if (recoveredFromMirror.length > 0) {
						try {
							await primary!.putCharacters(recoveredFromMirror);
						} catch {
							// Keep recovered items in memory/mirror even if backfill fails
						}
					}
					if (mirrorNeedsSync) {
						await safeMirrorWrite(async (m) => {
							await m.clearCharacters();
							if (merged.length > 0) await m.putCharacters(merged);
						});
					}
					return merged;
				}
				if (primaryRows.length > 0 && mirror) {
					await safeMirrorWrite((m) => m.putCharacters(primaryRows!));
				}
				return primaryRows;
			}

			if (mirrorRows !== null) {
				activeBackend = 'localstorage';
				return mirrorRows;
			}

			activeBackend = 'memory';
			return memory.listCharacters();
		},

		async getCharacter(localId) {
			const all = await this.listCharacters();
			return all.find((item) => item.localId === localId) ?? null;
		},

		async putCharacter(envelope) {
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
				activeBackend = 'indexeddb';
			} else if (mirrorOk) {
				activeBackend = 'localstorage';
			} else {
				activeBackend = 'memory';
			}
		},

		async putCharacters(envelopes) {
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
				activeBackend = 'indexeddb';
			} else if (mirrorOk) {
				activeBackend = 'localstorage';
			} else {
				activeBackend = 'memory';
			}
		},

		async deleteCharacter(localId) {
			let primaryOk = false;
			if (primary) {
				try {
					await primary.deleteCharacter(localId);
					primaryOk = true;
				} catch {
					primaryOk = false;
				}
			}
			const mirrorOk = await safeMirrorWrite((m) => m.deleteCharacter(localId));
			await memory.deleteCharacter(localId);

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

			if (primaryOk) activeBackend = 'indexeddb';
			else if (mirrorOk) activeBackend = 'localstorage';
		},

		async getMeta() {
			if (primary) {
				try {
					return await primary.getMeta();
				} catch {
					// Fall through to mirror
				}
			}
			if (mirror) {
				try {
					return await mirror.getMeta();
				} catch {
					// Fall through to memory
				}
			}
			return memory.getMeta();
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
