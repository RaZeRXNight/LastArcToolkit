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
});
