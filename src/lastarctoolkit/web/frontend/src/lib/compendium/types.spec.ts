import { beforeEach, describe, expect, it, vi } from 'vitest';
import {
	buildCompendiumItemPath,
	CATEGORY_MAP,
	clearCompendiumCache,
	COMPENDIUM_CATEGORIES,
	expandCompendiumEntityLinks,
	fetchCompendium,
	fetchCompendiumBooks,
	fetchCompendiumItemDetail,
	formatCommaSpacing,
	formatMonsterAttack,
	getEntryKey,
	isElementType,
	normalizeCompendiumReferenceName,
	parseReflexDefence,
	slugifyEntryName
} from './types.js';

describe('compendium helpers and query builder', () => {
	beforeEach(() => {
		clearCompendiumCache();
	});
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

	it('parses Reflex defence values with optional flat-footed annotations', () => {
		expect(parseReflexDefence('24 (flat-footed 20)')).toEqual({
			value: '24',
			flatFooted: '20',
			note: null
		});
		expect(parseReflexDefence('14 (flat-footed 14)')).toEqual({
			value: '14',
			flatFooted: '14',
			note: null
		});
		expect(parseReflexDefence('21 (19 flat-footed)')).toEqual({
			value: '21',
			flatFooted: '19',
			note: null
		});
		expect(parseReflexDefence('18 (FF 15)')).toEqual({
			value: '18',
			flatFooted: '15',
			note: null
		});
		expect(parseReflexDefence('22 (shielded)')).toEqual({
			value: '22',
			flatFooted: null,
			note: 'shielded'
		});
		expect(parseReflexDefence('21')).toEqual({
			value: '21',
			flatFooted: null,
			note: null
		});
		expect(parseReflexDefence(undefined)).toEqual({
			value: '—',
			flatFooted: null,
			note: null
		});
	});

	it('slugifies entry names and builds canonical compendium item paths', () => {
		expect(slugifyEntryName("Berserker's Labrys")).toBe('berserker-s-labrys');
		expect(slugifyEntryName('Chain Lightning')).toBe('chain-lightning');
		expect(buildCompendiumItemPath('magick', { id: 12, name: 'Chain Lightning' })).toBe(
			'/compendium/magick/12-chain-lightning'
		);
		expect(buildCompendiumItemPath('monsters', 'Owlbear Matriarch')).toBe(
			'/compendium/monsters/owlbear-matriarch'
		);
		expect(buildCompendiumItemPath('technicks', 'Weapon Proficiency (knives, staves)')).toBe(
			'/compendium/technicks/weapon-proficiency'
		);
		expect(buildCompendiumItemPath('skills', 'Lore (taken individually)')).toBe(
			'/compendium/skills/lore'
		);
	});

	it('normalizes and expands parameterized technick, skill, and entity references', () => {
		expect(
			normalizeCompendiumReferenceName('technicks', 'Weapon Proficiency (knives, staves)')
		).toBe('Weapon Proficiency');
		expect(
			normalizeCompendiumReferenceName('technicks', 'Skill Focus (persuasion, spellcraft)')
		).toBe('Skill Focus');
		expect(normalizeCompendiumReferenceName('technicks', 'Bardic Study*')).toBe('Bardic Study');
		expect(normalizeCompendiumReferenceName('technicks', 'Armor Proficiency (Heavy)')).toBe(
			'Armour Proficiency (heavy)'
		);
		expect(normalizeCompendiumReferenceName('skills', 'lore (terrestrial)')).toBe('lore');
		expect(normalizeCompendiumReferenceName('skills', 'Light Wpn')).toBe('Light Weapon');
		// Monster names with parenthetical titles must remain intact
		expect(normalizeCompendiumReferenceName('monsters', 'Abaddon (The Fell Angel)')).toBe(
			'Abaddon (The Fell Angel)'
		);

		expect(expandCompendiumEntityLinks('technicks', 'Weapon Proficiency (knives, staves)')).toEqual(
			[
				{
					label: 'Weapon Proficiency (knives, staves)',
					target: 'Weapon Proficiency'
				}
			]
		);
		expect(expandCompendiumEntityLinks('technicks', 'Armour Proficiency (light, heavy)')).toEqual([
			{ label: 'Armour Proficiency (light)', target: 'Armour Proficiency (light)' },
			{ label: 'Armour Proficiency (heavy)', target: 'Armour Proficiency (heavy)' }
		]);
		expect(expandCompendiumEntityLinks('technicks', 'Armor Proficiency (light, mystic)*')).toEqual([
			{ label: 'Armour Proficiency (light)*', target: 'Armour Proficiency (light)' },
			{ label: 'Armour Proficiency (mystic)*', target: 'Armour Proficiency (mystic)' }
		]);
	});

	it('ensures comma-separated values include a trailing space without altering thousands separators', () => {
		expect(formatCommaSpacing('Common,Giant,Celestial')).toBe('Common, Giant, Celestial');
		expect(formatCommaSpacing('Common, Giant')).toBe('Common, Giant');
		expect(formatCommaSpacing('1,200 XP and 13,800 gil')).toBe('1,200 XP and 13,800 gil');
		expect(formatCommaSpacing('Knives,Staves')).toBe('Knives, Staves');
	});

	it('fetches single compendium item detail from /v1/api/compendium/{type}/{identifier}', async () => {
		const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
			new Response(
				JSON.stringify({
					type: 'magick',
					item: { id: 12, name: 'Chain Lightning', school: 'Red Magick', mp_cost: 16 },
					source: { uuid: 'book-1', name: 'Core Rulebook' },
					previous: null,
					next: null,
					related: [],
					siblings: [],
					compatible_high_arcana: []
				}),
				{ status: 200, headers: { 'Content-Type': 'application/json' } }
			)
		);

		const detail = await fetchCompendiumItemDetail('magick', '12-chain-lightning');
		expect(fetchSpy).toHaveBeenCalledWith('/v1/api/compendium/magick/12-chain-lightning', {
			signal: undefined
		});
		expect(detail.item.name).toBe('Chain Lightning');
		expect(detail.source?.name).toBe('Core Rulebook');

		fetchSpy.mockRestore();
	});

	it('caches repeated books and query requests and supports bypassCache', async () => {
		const fetchSpy = vi
			.spyOn(globalThis, 'fetch')
			.mockResolvedValueOnce(
				new Response(
					JSON.stringify({
						count: 1,
						results: [{ uuid: 'book-1', name: 'Core Rulebook' }]
					}),
					{ status: 200, headers: { 'Content-Type': 'application/json' } }
				)
			)
			.mockResolvedValueOnce(
				new Response(
					JSON.stringify({
						type: 'monsters',
						count: 1,
						results: [{ id: 1, name: 'Owlbear' }]
					}),
					{ status: 200, headers: { 'Content-Type': 'application/json' } }
				)
			)
			.mockResolvedValueOnce(
				new Response(
					JSON.stringify({
						type: 'monsters',
						count: 1,
						results: [{ id: 1, name: 'Owlbear Refreshed' }]
					}),
					{ status: 200, headers: { 'Content-Type': 'application/json' } }
				)
			);

		const books1 = await fetchCompendiumBooks();
		const books2 = await fetchCompendiumBooks();
		expect(books1).toEqual(books2);
		expect(fetchSpy).toHaveBeenCalledTimes(1);

		const q1 = await fetchCompendium({
			type: 'monsters',
			source_id: ['b-2', 'b-1'],
			filters: { size: 'Large', cr: '4' }
		});
		const q2 = await fetchCompendium({
			type: 'monsters',
			source_id: ['b-1', 'b-2'],
			filters: { cr: '4', size: 'Large' }
		});
		expect(q1).toEqual(q2);
		expect(fetchSpy).toHaveBeenCalledTimes(2);

		const q3 = await fetchCompendium(
			{
				type: 'monsters',
				source_id: ['b-1', 'b-2'],
				filters: { cr: '4', size: 'Large' }
			},
			{ bypassCache: true }
		);
		expect(q3.results[0].name).toBe('Owlbear Refreshed');
		expect(fetchSpy).toHaveBeenCalledTimes(3);

		fetchSpy.mockRestore();
	});
});
