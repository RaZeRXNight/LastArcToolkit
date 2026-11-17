import { describe, expect, it, vi } from 'vitest';
import {
	CATEGORY_MAP,
	COMPENDIUM_CATEGORIES,
	fetchCompendium,
	getEntryKey,
	isElementType
} from './types.js';

describe('compendium helpers and query builder', () => {
	it('validates all 10 compendium element types', () => {
		expect(COMPENDIUM_CATEGORIES).toHaveLength(10);
		for (const cat of COMPENDIUM_CATEGORIES) {
			expect(isElementType(cat.type)).toBe(true);
			expect(CATEGORY_MAP[cat.type].label).toBe(cat.label);
		}
		expect(isElementType('dragons')).toBe(false);
		expect(isElementType(null)).toBe(false);
	});

	it('generates distinct entry keys including equipage category', () => {
		expect(getEntryKey('monsters', { name: 'Owlbear' })).toBe('monsters:Owlbear');
		expect(getEntryKey('equipage', { name: 'Battleaxe', category: 'Axes' })).toBe(
			'equipage:Axes:Battleaxe'
		);
	});

	it('serializes query params and filters for /v1/api/query', async () => {
		const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
			new Response(
				JSON.stringify({
					type: 'monsters',
					count: 1,
					results: [{ name: 'Skeleton Knight', header: { cr: '4' } }]
				}),
				{ status: 200, headers: { 'Content-Type': 'application/json' } }
			)
		);

		const data = await fetchCompendium({
			type: 'monsters',
			query: 'skeleton',
			filters: { cr: '4', size: '   ' },
			sort_by: 'name',
			sort_order: 'desc',
			limit: 50,
			offset: 0
		});

		expect(fetchSpy).toHaveBeenCalledOnce();
		const calledUrl = String(fetchSpy.mock.calls[0][0]);
		expect(calledUrl).toContain('/v1/api/query?');
		expect(calledUrl).toContain('type=monsters');
		expect(calledUrl).toContain('query=skeleton');
		expect(calledUrl).toContain('cr=4');
		expect(calledUrl).not.toContain('size=');
		expect(data.count).toBe(1);
		expect(data.results[0].name).toBe('Skeleton Knight');

		fetchSpy.mockRestore();
	});
});
