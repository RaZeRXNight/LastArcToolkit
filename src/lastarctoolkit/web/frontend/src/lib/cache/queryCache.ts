export interface QueryCacheOptions {
	ttlMs: number;
	maxEntries: number;
}

export interface QueryCacheFetchOptions {
	signal?: AbortSignal;
	bypassCache?: boolean;
}

interface CacheEntry<T> {
	data: T;
	expiresAt: number;
}

interface InFlightEntry<T> {
	promise: Promise<T>;
	controller: AbortController | null;
	subscribers: number;
	invalidated: boolean;
}

function createAbortError(): DOMException {
	return new DOMException('The operation was aborted.', 'AbortError');
}

/**
 * Bounded LRU + TTL in-memory cache with signal-safe in-flight deduplication.
 *
 * When multiple callers request the same key concurrently, they share one
 * underlying fetch. Aborting one caller's AbortSignal rejects only that caller
 * and cancels the underlying fetch only once every subscriber has aborted.
 */
export class QueryCache<T> {
	private readonly ttlMs: number;
	private readonly maxEntries: number;
	private readonly entries = new Map<string, CacheEntry<T>>();
	private readonly inFlight = new Map<string, InFlightEntry<T>>();

	constructor(options: QueryCacheOptions) {
		this.ttlMs = Math.max(0, options.ttlMs);
		this.maxEntries = Math.max(1, options.maxEntries);
	}

	get size(): number {
		return this.entries.size;
	}

	get(key: string): T | undefined {
		const entry = this.entries.get(key);
		if (!entry) return undefined;
		if (Date.now() >= entry.expiresAt) {
			this.entries.delete(key);
			return undefined;
		}
		// Refresh LRU order
		this.entries.delete(key);
		this.entries.set(key, entry);
		return entry.data;
	}

	has(key: string): boolean {
		return this.get(key) !== undefined;
	}

	set(key: string, data: T): void {
		if (this.entries.has(key)) {
			this.entries.delete(key);
		}
		this.entries.set(key, {
			data,
			expiresAt: Date.now() + this.ttlMs
		});
		while (this.entries.size > this.maxEntries) {
			const oldestKey = this.entries.keys().next().value;
			if (oldestKey === undefined) break;
			this.entries.delete(oldestKey);
		}
	}

	delete(key: string): void {
		this.entries.delete(key);
		const pending = this.inFlight.get(key);
		if (pending) {
			pending.invalidated = true;
			this.inFlight.delete(key);
		}
	}

	deleteWhere(predicate: (key: string) => boolean): void {
		for (const key of this.entries.keys()) {
			if (predicate(key)) {
				this.entries.delete(key);
			}
		}
		for (const [key, pending] of this.inFlight.entries()) {
			if (predicate(key)) {
				pending.invalidated = true;
				this.inFlight.delete(key);
			}
		}
	}

	clear(): void {
		this.entries.clear();
		for (const pending of this.inFlight.values()) {
			pending.invalidated = true;
		}
		this.inFlight.clear();
	}

	getOrFetch(
		key: string,
		fetcher: (signal?: AbortSignal) => Promise<T>,
		options: QueryCacheFetchOptions = {}
	): Promise<T> {
		const { signal, bypassCache = false } = options;

		if (signal?.aborted) {
			return Promise.reject(createAbortError());
		}

		if (bypassCache) {
			const pending = this.inFlight.get(key);
			if (pending) {
				pending.invalidated = true;
				this.inFlight.delete(key);
			}
		} else {
			const cached = this.get(key);
			if (cached !== undefined) {
				return Promise.resolve(cached);
			}
		}

		let shared = !bypassCache ? this.inFlight.get(key) : undefined;
		if (!shared) {
			const controller = signal ? new AbortController() : null;
			const record: InFlightEntry<T> = {
				promise: null as unknown as Promise<T>,
				controller,
				subscribers: 0,
				invalidated: false
			};
			this.inFlight.set(key, record);
			let rawPromise: Promise<T>;
			try {
				rawPromise = Promise.resolve(fetcher(controller?.signal));
			} catch (err) {
				rawPromise = Promise.reject(err);
			}
			record.promise = rawPromise
				.then((data) => {
					if (!record.invalidated) {
						this.set(key, data);
					}
					return data;
				})
				.finally(() => {
					if (this.inFlight.get(key) === record) {
						this.inFlight.delete(key);
					}
				});

			shared = record;
		}

		const active = shared;
		active.subscribers += 1;

		if (!signal) {
			return active.promise.finally(() => {
				active.subscribers = Math.max(0, active.subscribers - 1);
			});
		}

		return new Promise<T>((resolve, reject) => {
			let settled = false;

			const onAbort = () => {
				if (settled) return;
				settled = true;
				active.subscribers = Math.max(0, active.subscribers - 1);
				if (active.subscribers === 0 && active.controller) {
					if (this.inFlight.get(key) === active) {
						this.inFlight.delete(key);
					}
					active.controller.abort();
				}
				reject(createAbortError());
			};

			signal.addEventListener('abort', onAbort, { once: true });

			active.promise.then(
				(data) => {
					if (settled) return;
					settled = true;
					signal.removeEventListener('abort', onAbort);
					active.subscribers = Math.max(0, active.subscribers - 1);
					resolve(data);
				},
				(err) => {
					if (settled) return;
					settled = true;
					signal.removeEventListener('abort', onAbort);
					active.subscribers = Math.max(0, active.subscribers - 1);
					reject(err);
				}
			);
		});
	}
}
