import { afterEach, describe, expect, it, vi } from 'vitest';
import { QueryCache } from './queryCache.js';

describe('QueryCache', () => {
	afterEach(() => {
		vi.useRealTimers();
	});

	it('returns cached values within TTL and expires after TTL', async () => {
		vi.useFakeTimers();
		const cache = new QueryCache<string>({ ttlMs: 1000, maxEntries: 5 });
		const fetcher = vi.fn().mockResolvedValueOnce('v1').mockResolvedValueOnce('v2');

		expect(await cache.getOrFetch('key', fetcher)).toBe('v1');
		expect(await cache.getOrFetch('key', fetcher)).toBe('v1');
		expect(fetcher).toHaveBeenCalledTimes(1);

		vi.advanceTimersByTime(1001);
		expect(await cache.getOrFetch('key', fetcher)).toBe('v2');
		expect(fetcher).toHaveBeenCalledTimes(2);
	});

	it('evicts the least recently used entry when exceeding maxEntries', () => {
		const cache = new QueryCache<number>({ ttlMs: 60_000, maxEntries: 2 });
		cache.set('a', 1);
		cache.set('b', 2);
		// Touch 'a' so 'b' becomes least recently used
		expect(cache.get('a')).toBe(1);

		cache.set('c', 3);
		expect(cache.get('b')).toBeUndefined();
		expect(cache.get('a')).toBe(1);
		expect(cache.get('c')).toBe(3);
	});

	it('deduplicates concurrent in-flight requests for the same key', async () => {
		const cache = new QueryCache<string>({ ttlMs: 60_000, maxEntries: 5 });
		let resolveFetch!: (value: string) => void;
		const fetcher = vi.fn(
			() =>
				new Promise<string>((resolve) => {
					resolveFetch = resolve;
				})
		);

		const p1 = cache.getOrFetch('shared', fetcher);
		const p2 = cache.getOrFetch('shared', fetcher);
		expect(fetcher).toHaveBeenCalledTimes(1);

		resolveFetch('ok');
		expect(await Promise.all([p1, p2])).toEqual(['ok', 'ok']);
	});

	it('keeps shared fetch alive when one subscriber aborts and aborts underlying only when all abort', async () => {
		const cache = new QueryCache<string>({ ttlMs: 60_000, maxEntries: 5 });
		let capturedSignal: AbortSignal | undefined;
		let resolveFetch!: (value: string) => void;
		const fetcher = vi.fn((signal?: AbortSignal) => {
			capturedSignal = signal;
			return new Promise<string>((resolve, reject) => {
				resolveFetch = resolve;
				signal?.addEventListener('abort', () => {
					reject(new DOMException('Aborted', 'AbortError'));
				});
			});
		});

		const ctrl1 = new AbortController();
		const ctrl2 = new AbortController();

		const p1 = cache.getOrFetch('k1', fetcher, { signal: ctrl1.signal });
		const p2 = cache.getOrFetch('k1', fetcher, { signal: ctrl2.signal });

		ctrl1.abort();
		await expect(p1).rejects.toMatchObject({ name: 'AbortError' });
		expect(capturedSignal?.aborted).toBe(false);

		resolveFetch('done');
		expect(await p2).toBe('done');

		// Now verify aborting the sole/last subscriber cancels the underlying fetch
		const ctrl3 = new AbortController();
		const p3 = cache.getOrFetch('k2', fetcher, { signal: ctrl3.signal });
		ctrl3.abort();
		await expect(p3).rejects.toMatchObject({ name: 'AbortError' });
		expect(capturedSignal?.aborted).toBe(true);
	});

	it('supports bypassCache and predicate invalidation via deleteWhere', async () => {
		const cache = new QueryCache<string>({ ttlMs: 60_000, maxEntries: 5 });
		const fetcher = vi.fn().mockResolvedValueOnce('initial').mockResolvedValueOnce('refreshed');

		expect(await cache.getOrFetch('camp-1|core', fetcher)).toBe('initial');
		expect(await cache.getOrFetch('camp-1|core', fetcher, { bypassCache: true })).toBe('refreshed');
		expect(fetcher).toHaveBeenCalledTimes(2);

		cache.set('camp-2|core', 'other');
		cache.deleteWhere((key) => key.startsWith('camp-1|'));
		expect(cache.get('camp-1|core')).toBeUndefined();
		expect(cache.get('camp-2|core')).toBe('other');
	});

	it('invalidates in-flight fetches on delete() so stale responses never poison cache or get joined', async () => {
		const cache = new QueryCache<string>({ ttlMs: 60_000, maxEntries: 5 });
		let resolveStale!: (value: string) => void;
		let resolveFresh!: (value: string) => void;

		const staleFetcher = vi.fn(
			() =>
				new Promise<string>((resolve) => {
					resolveStale = resolve;
				})
		);
		const freshFetcher = vi.fn(
			() =>
				new Promise<string>((resolve) => {
					resolveFresh = resolve;
				})
		);

		const pStale = cache.getOrFetch('camp-1|all|all', staleFetcher);
		cache.delete('camp-1|all|all');

		// Subsequent caller must NOT join the invalidated in-flight promise
		const pFresh = cache.getOrFetch('camp-1|all|all', freshFetcher);
		expect(freshFetcher).toHaveBeenCalledTimes(1);

		resolveFresh('user-b-fresh');
		expect(await pFresh).toBe('user-b-fresh');

		// Late resolution of invalidated fetch must not overwrite cache
		resolveStale('user-a-stale');
		expect(await pStale).toBe('user-a-stale');
		expect(cache.get('camp-1|all|all')).toBe('user-b-fresh');
	});

	it('invalidates matching in-flight fetches on deleteWhere() without disturbing non-matching keys', async () => {
		const cache = new QueryCache<string>({ ttlMs: 60_000, maxEntries: 5 });
		let resolveCamp1!: (value: string) => void;
		let resolveCamp2!: (value: string) => void;

		const p1 = cache.getOrFetch(
			'camp-1|core',
			() =>
				new Promise<string>((resolve) => {
					resolveCamp1 = resolve;
				})
		);
		const p2 = cache.getOrFetch(
			'camp-2|core',
			() =>
				new Promise<string>((resolve) => {
					resolveCamp2 = resolve;
				})
		);

		cache.deleteWhere((key) => key.startsWith('camp-1|'));

		// Non-matching key still deduplicates with p2
		const camp2Extra = vi.fn().mockResolvedValue('unused');
		const p2Joined = cache.getOrFetch('camp-2|core', camp2Extra);
		expect(camp2Extra).not.toHaveBeenCalled();

		// Matching key starts a new fetch rather than joining p1
		const camp1Fresh = vi.fn().mockResolvedValue('camp-1-fresh');
		const p1Fresh = cache.getOrFetch('camp-1|core', camp1Fresh);
		expect(camp1Fresh).toHaveBeenCalledTimes(1);
		expect(await p1Fresh).toBe('camp-1-fresh');

		resolveCamp1('camp-1-stale');
		resolveCamp2('camp-2-ok');
		expect(await p1).toBe('camp-1-stale');
		expect(await Promise.all([p2, p2Joined])).toEqual(['camp-2-ok', 'camp-2-ok']);

		expect(cache.get('camp-1|core')).toBe('camp-1-fresh');
		expect(cache.get('camp-2|core')).toBe('camp-2-ok');
	});

	it('invalidates all in-flight fetches on clear() so late resolutions never repopulate cache', async () => {
		const cache = new QueryCache<string>({ ttlMs: 60_000, maxEntries: 5 });
		let resolveStale!: (value: string) => void;

		const pStale = cache.getOrFetch(
			'secret|user-a',
			() =>
				new Promise<string>((resolve) => {
					resolveStale = resolve;
				})
		);

		cache.clear();

		resolveStale('user-a-private');
		expect(await pStale).toBe('user-a-private');
		expect(cache.get('secret|user-a')).toBeUndefined();
		expect(cache.size).toBe(0);
	});

	it('invalidates prior in-flight fetches on bypassCache: true so stale responses never overwrite fresh data', async () => {
		const cache = new QueryCache<string>({ ttlMs: 60_000, maxEntries: 5 });
		let resolveStale!: (value: string) => void;
		let resolveBypass!: (value: string) => void;

		const pStale = cache.getOrFetch(
			'monsters|p1',
			() =>
				new Promise<string>((resolve) => {
					resolveStale = resolve;
				})
		);

		const pBypass = cache.getOrFetch(
			'monsters|p1',
			() =>
				new Promise<string>((resolve) => {
					resolveBypass = resolve;
				}),
			{ bypassCache: true }
		);

		// A subsequent normal caller joins the fresh bypassed request, not the stale one
		const extraFetcher = vi.fn().mockResolvedValue('unexpected');
		const pJoined = cache.getOrFetch('monsters|p1', extraFetcher);
		expect(extraFetcher).not.toHaveBeenCalled();

		resolveBypass('fresh-data');
		expect(await Promise.all([pBypass, pJoined])).toEqual(['fresh-data', 'fresh-data']);

		// Stale pre-bypass request resolves later and must NOT poison the cache
		resolveStale('stale-data');
		expect(await pStale).toBe('stale-data');
		expect(cache.get('monsters|p1')).toBe('fresh-data');
	});
});
