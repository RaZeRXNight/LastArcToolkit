import { describe, expect, it, vi } from 'vitest';
import {
	CATEGORY_MAP,
	COMPENDIUM_CATEGORIES,
	fetchCompendium,
	fetchCompendiumBooks,
	formatMonsterAttack,
	getEntryKey,
	isElementType
} from './types.js';

describe('compendium helpers and query builder', () => {
	it('validates all 9 compendium element types', () => {
		expect(COMPENDIUM_CATEGORIES).toHaveLength(9);
		for (const cat of COMPENDIUM_CATEGORIES) {
			expect(isElementType(cat.type)).toBe(true);
			expect(CATEGORY_MAP[cat.type].label).toBe(cat.label);
		}
		expect(isElementType('dragons')).toBe(false);
		expect(isElementType(null)).toBe(false);
	});

	it('generates distinct entry keys using id, source_id, and equipage category fallbacks', () => {
		expect(getEntryKey('monsters', { name: 'Owlbear' })).toBe('monsters:Owlbear');
		expect(getEntryKey('equipage', { name: 'Battleaxe', category: 'Axes' })).toBe(
			'equipage:Axes:Battleaxe'
		);

		// Same-named entries from different books must produce distinct keys
		expect(getEntryKey('technicks', { id: 2, source_id: 'book-a', name: 'Agile Manoeuvres' })).toBe(
			'technicks:id:2'
		);
		expect(
			getEntryKey('technicks', { id: 242, source_id: 'book-b', name: 'Agile Manoeuvres' })
		).toBe('technicks:id:242');

		// Fallback to source_id when numeric id is absent
		expect(getEntryKey('magick', { source_id: 'book-a', name: 'Aphasia' })).toBe(
			'magick:book-a:Aphasia'
		);
		expect(getEntryKey('magick', { source_id: 'book-b', name: 'Aphasia' })).toBe(
			'magick:book-b:Aphasia'
		);
		expect(
			getEntryKey('equipage', { source_id: 'book-a', name: 'Battleaxe', category: 'Axes' })
		).toBe('equipage:book-a:Axes:Battleaxe');
	});

	it('formats both structured monster attack objects and legacy strings', () => {
		expect(
			formatMonsterAttack({
				type: 'Melee',
				name: 'Bite',
				bonus: '+28',
				damage: '2d6+18'
			})
		).toBe('Melee Bite +28 (2d6+18)');
		expect(
			formatMonsterAttack({
				type: 'Ranged',
				name: 'Twin-Shot',
				bonus: '+22',
				damage: '3d6+11',
				notes: 'with deadly aim'
			})
		).toBe('Ranged Twin-Shot +22 (3d6+11) with deadly aim');
		expect(formatMonsterAttack('  Melee Claw +5 (1d6+2)  ')).toBe('Melee Claw +5 (1d6+2)');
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
			source_id: '5959e792-feb6-4cf0-8204-cc98bdf80456',
			filters: { cr: '4', size: '   ' },
			sort_by: 'name',
			sort_order: 'desc',
			limit: 10,
			offset: 0
		});

		expect(fetchSpy).toHaveBeenCalledOnce();
		const calledUrl = String(fetchSpy.mock.calls[0][0]);
		expect(calledUrl).toContain('/v1/api/query?');
		expect(calledUrl).toContain('type=monsters');
		expect(calledUrl).toContain('query=skeleton');
		expect(calledUrl).toContain('source_id=5959e792-feb6-4cf0-8204-cc98bdf80456');
		expect(calledUrl).toContain('cr=4');
		expect(calledUrl).not.toContain('size=');
		expect(data.count).toBe(1);
		expect(data.results[0].name).toBe('Skeleton Knight');

		fetchSpy.mockRestore();
	});

	it('serializes multiple source_id values as repeated query params', async () => {
		const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
			new Response(
				JSON.stringify({
					type: 'magick',
					count: 0,
					results: []
				}),
				{ status: 200, headers: { 'Content-Type': 'application/json' } }
			)
		);

		await fetchCompendium({
			type: 'magick',
			source_id: ['book-uuid-1', '  book-uuid-2  ', ''],
			sort_by: 'school',
			sort_order: 'desc'
		});

		const calledUrl = new URL(String(fetchSpy.mock.calls[0][0]), 'http://localhost');
		expect(calledUrl.searchParams.getAll('source_id')).toEqual(['book-uuid-1', 'book-uuid-2']);
		expect(calledUrl.searchParams.get('sort_by')).toBe('school');
		expect(calledUrl.searchParams.get('sort_order')).toBe('desc');

		fetchSpy.mockRestore();
	});

	it('fetches available source books from /v1/api/books', async () => {
		const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
			new Response(
				JSON.stringify({
					count: 2,
					results: [
						{ uuid: 'book-1', name: 'Rules Cyclopedia' },
						{ uuid: 'book-2', name: 'Atlas and Gazetteer' }
					]
				}),
				{ status: 200, headers: { 'Content-Type': 'application/json' } }
			)
		);

		const books = await fetchCompendiumBooks();
		expect(fetchSpy).toHaveBeenCalledWith('/v1/api/books', { signal: undefined });
		expect(books).toHaveLength(2);
		expect(books[0].name).toBe('Rules Cyclopedia');

		fetchSpy.mockRestore();
	});
});
