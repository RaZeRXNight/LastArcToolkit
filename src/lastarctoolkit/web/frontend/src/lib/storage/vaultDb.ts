import {
	DEFAULT_VAULT_META,
	VAULT_DB_NAME,
	VAULT_DB_VERSION,
	type LocalCharacterEnvelope,
	type VaultMeta,
	type VaultStorageAdapter
} from './types.js';

const CHARS_STORE = 'characters';
const META_STORE = 'meta';
const ENCOUNTERS_STORE = 'encounters';
const META_RECORD_KEY = 'vault_meta';

const LS_CHARACTERS_KEY = 'lastarc.vault.characters.v1';
const LS_META_KEY = 'lastarc.vault.meta.v1';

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

function createLocalStorageAdapter(storage: Storage): VaultStorageAdapter {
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
		try {
			storage.setItem(LS_CHARACTERS_KEY, JSON.stringify(list));
		} catch {
			// Best-effort fallback when storage quota is exceeded
		}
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
		async listCharacters() {
			return sortEnvelopes(readAll());
		},
		async getCharacter(localId) {
			return readAll().find((item) => item.localId === localId) ?? null;
		},
		async putCharacter(envelope) {
			const list = readAll();
			const idx = list.findIndex((item) => item.localId === envelope.localId);
			const next = cloneEnvelope(envelope);
			if (idx >= 0) list[idx] = next;
			else list.push(next);
			writeAll(list);
		},
		async putCharacters(envelopes) {
			const map = new Map(readAll().map((item) => [item.localId, item]));
			for (const env of envelopes) {
				map.set(env.localId, cloneEnvelope(env));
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
			try {
				storage.setItem(LS_META_KEY, JSON.stringify(next));
			} catch {
				// Best-effort fallback
			}
			return next;
		}
	};
}

function openVaultIndexedDb(): Promise<IDBDatabase> {
	return new Promise((resolve, reject) => {
		const req = indexedDB.open(VAULT_DB_NAME, VAULT_DB_VERSION);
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
		req.onsuccess = () => resolve(req.result);
		req.onerror = () => reject(req.error ?? new Error('Failed to open IndexedDB vault.'));
	});
}

function createIndexedDbAdapter(): VaultStorageAdapter {
	let dbPromise: Promise<IDBDatabase> | null = null;

	function getDb(): Promise<IDBDatabase> {
		if (!dbPromise) {
			dbPromise = openVaultIndexedDb();
		}
		return dbPromise;
	}

	function runTx<T>(
		storeName: string,
		mode: IDBTransactionMode,
		executor: (store: IDBObjectStore) => IDBRequest<T>
	): Promise<T> {
		return getDb().then(
			(db) =>
				new Promise<T>((resolve, reject) => {
					const tx = db.transaction(storeName, mode);
					const store = tx.objectStore(storeName);
					const req = executor(store);
					req.onsuccess = () => resolve(req.result);
					req.onerror = () => reject(req.error ?? new Error(`IndexedDB request failed.`));
				})
		);
	}

	return {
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
			const db = await getDb();
			await new Promise<void>((resolve, reject) => {
				const tx = db.transaction(CHARS_STORE, 'readwrite');
				const store = tx.objectStore(CHARS_STORE);
				for (const env of envelopes) {
					store.put(cloneEnvelope(env));
				}
				tx.oncomplete = () => resolve();
				tx.onerror = () => reject(tx.error ?? new Error('IndexedDB batch write failed.'));
			});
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

let cachedBrowserAdapter: VaultStorageAdapter | null = null;

export function getBrowserVaultAdapter(): VaultStorageAdapter {
	if (cachedBrowserAdapter) return cachedBrowserAdapter;

	const memoryFallback = createMemoryVaultAdapter();
	const lsFallback =
		typeof localStorage !== 'undefined' ? createLocalStorageAdapter(localStorage) : memoryFallback;

	if (typeof indexedDB === 'undefined') {
		cachedBrowserAdapter = lsFallback;
		return cachedBrowserAdapter;
	}

	const idb = createIndexedDbAdapter();
	let active: VaultStorageAdapter = idb;

	async function withFallback<T>(op: (adapter: VaultStorageAdapter) => Promise<T>): Promise<T> {
		try {
			return await op(active);
		} catch {
			if (active !== lsFallback) {
				active = lsFallback;
				return op(active);
			}
			active = memoryFallback;
			return op(active);
		}
	}

	cachedBrowserAdapter = {
		listCharacters: () => withFallback((a) => a.listCharacters()),
		getCharacter: (id) => withFallback((a) => a.getCharacter(id)),
		putCharacter: (env) => withFallback((a) => a.putCharacter(env)),
		putCharacters: (envs) => withFallback((a) => a.putCharacters(envs)),
		deleteCharacter: (id) => withFallback((a) => a.deleteCharacter(id)),
		clearCharacters: () => withFallback((a) => a.clearCharacters()),
		getMeta: () => withFallback((a) => a.getMeta()),
		setMeta: (patch) => withFallback((a) => a.setMeta(patch))
	};
	return cachedBrowserAdapter;
}
