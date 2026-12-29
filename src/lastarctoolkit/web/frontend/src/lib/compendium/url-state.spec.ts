import { describe, expect, it } from 'vitest';
import { COMPENDIUM_SOURCES_STORAGE_KEY } from '#lib/constants.js';
import {
	areSourceSelectionsEqual,
	buildCompendiumSearchParams,
	collapseAllSourcesSelection,
	CompendiumNavigationGuard,
	getQueryFetchSignature,
	loadSavedSourcesPreference,
	parseCompendiumUrlParams,
	saveSourcesPreference
} from './url-state.js';

function createMemoryStorage() {
	const map = new Map<string, string>();
	return {
		getItem: (key: string) => map.get(key) ?? null,
		setItem: (key: string, value: string) => {
			map.set(key, value);
		},
		removeItem: (key: string) => {
			map.delete(key);
		}
	};
}

describe('compendium URL state and source persistence', () => {
	it('serializes full query state including type, query, sources, filters, sort, offset, and item', () => {
		const params = buildCompendiumSearchParams({
			type: 'magick',
			query: 'fire',
			sourceIds: ['book-1', 'book-2'],
			filters: { school: 'Black Magick', mp_cost: '6', ignored_key: 'foo' },
			sortBy: 'school',
			sortOrder: 'desc',
			offset: 15,
			itemName: 'Fira',
			itemId: '42'
		});

		expect(params.get('type')).toBe('magick');
		expect(params.get('query')).toBe('fire');
		expect(params.getAll('source_id')).toEqual(['book-1', 'book-2']);
		expect(params.get('school')).toBe('Black Magick');
		expect(params.get('mp_cost')).toBe('6');
		expect(params.get('ignored_key')).toBeNull();
		expect(params.get('sort_by')).toBe('school');
		expect(params.get('sort_order')).toBe('desc');
		expect(params.get('offset')).toBe('15');
		expect(params.get('item')).toBe('Fira');
		expect(params.get('item_id')).toBe('42');
	});

	it('round-trips URL params and supports both repeated and comma-separated source_id values', () => {
		const repeated = new URLSearchParams(
			'type=monsters&query=goblin&source_id=uuid-a&source_id=uuid-b&cr=1/2&sort_by=cr&sort_order=desc&offset=30&item=Goblin+Scout&item_id=7'
		);
		const parsedRepeated = parseCompendiumUrlParams(repeated);
		expect(parsedRepeated.hasExplicitSourceParam).toBe(true);
		expect(parsedRepeated.state).toEqual({
			type: 'monsters',
			query: 'goblin',
			sourceIds: ['uuid-a', 'uuid-b'],
			filters: { cr: '1/2' },
			sortBy: 'cr',
			sortOrder: 'desc',
			offset: 30,
			itemName: 'Goblin Scout',
			itemId: '7'
		});

		const csv = new URLSearchParams('type=skills&source_id=uuid-a,uuid-b,uuid-a&sort_by=attribute');
		const parsedCsv = parseCompendiumUrlParams(csv);
		expect(parsedCsv.state.sourceIds).toEqual(['uuid-a', 'uuid-b']);
		expect(parsedCsv.state.sortBy).toBe('attribute');
		expect(parsedCsv.state.sortOrder).toBe('asc');
	});

	it('hydrates remembered browser sources when URL omits source params, while respecting explicit URL overrides', () => {
		const savedPref = { remember: true, sourceIds: ['book-core'] };

		// Fresh navigation without source params inherits remembered sources
		const fresh = parseCompendiumUrlParams(new URLSearchParams('type=classes'), savedPref);
		expect(fresh.hasExplicitSourceParam).toBe(false);
		expect(fresh.state.sourceIds).toEqual(['book-core']);

		// Explicit URL source_id wins over saved preference
		const explicit = parseCompendiumUrlParams(
			new URLSearchParams('type=classes&source_id=book-exp'),
			savedPref
		);
		expect(explicit.hasExplicitSourceParam).toBe(true);
		expect(explicit.state.sourceIds).toEqual(['book-exp']);

		// Explicit sources=all overrides saved subset so browser Back/Forward preserves "All Sources"
		const allOverride = parseCompendiumUrlParams(
			new URLSearchParams('type=classes&sources=all'),
			savedPref
		);
		expect(allOverride.hasExplicitSourceParam).toBe(true);
		expect(allOverride.state.sourceIds).toBeNull();

		// Serializing all sources while a saved subset exists emits sources=all
		const serializedAll = buildCompendiumSearchParams(allOverride.state, savedPref);
		expect(serializedAll.get('sources')).toBe('all');

		// Explicit sources=none represents zero selected sources
		const noneOverride = parseCompendiumUrlParams(
			new URLSearchParams('type=classes&sources=none'),
			savedPref
		);
		expect(noneOverride.state.sourceIds).toEqual([]);
		expect(buildCompendiumSearchParams(noneOverride.state, savedPref).get('sources')).toBe('none');
	});

	it('persists and loads browser source preferences safely', () => {
		const storage = createMemoryStorage();
		expect(loadSavedSourcesPreference(storage)).toEqual({ remember: true, sourceIds: null });

		saveSourcesPreference({ remember: true, sourceIds: ['b1', 'b2', 'b1'] }, storage);
		expect(loadSavedSourcesPreference(storage)).toEqual({
			remember: true,
			sourceIds: ['b1', 'b2']
		});

		saveSourcesPreference({ remember: false, sourceIds: ['b1'] }, storage);
		expect(loadSavedSourcesPreference(storage)).toEqual({ remember: false, sourceIds: null });

		// Corrupt storage falls back safely
		storage.setItem(COMPENDIUM_SOURCES_STORAGE_KEY, '{not-json');
		expect(loadSavedSourcesPreference(storage)).toEqual({ remember: true, sourceIds: null });
	});

	it('collapses full book selection to null (All Sources) and ignores item selection in fetch signature', () => {
		const books = [
			{ uuid: 'b1', name: 'Core' },
			{ uuid: 'b2', name: 'Supplement' }
		];
		expect(collapseAllSourcesSelection(['b1', 'b2'], books)).toBeNull();
		expect(collapseAllSourcesSelection(['b1'], books)).toEqual(['b1']);
		expect(areSourceSelectionsEqual(['b1', 'b2'], ['b2', 'b1'])).toBe(true);
		expect(areSourceSelectionsEqual(null, ['b1'])).toBe(false);

		const sig1 = getQueryFetchSignature({
			type: 'monsters',
			query: 'goblin',
			sourceIds: ['b2', 'b1'],
			filters: { cr: '1' },
			sortBy: 'name',
			sortOrder: 'asc',
			offset: 0,
			itemName: 'Goblin',
			itemId: '1'
		});
		const sig2 = getQueryFetchSignature({
			type: 'monsters',
			query: 'goblin',
			sourceIds: ['b1', 'b2'],
			filters: { cr: '1' },
			sortBy: 'name',
			sortOrder: 'asc',
			offset: 0,
			itemName: null,
			itemId: null
		});
		expect(sig1).toBe(sig2);
	});

	it('identifies stale self-initiated goto navigations after newer keystrokes while allowing popstate and fresh navigations', () => {
		const guard = new CompendiumNavigationGuard();

		// User types "dra" and debounced goto starts at revision 3
		guard.markInputEdit();
		guard.markInputEdit();
		const revDra = guard.markInputEdit();
		const urlDra = '/compendium?type=monsters&query=dra&sort_by=name&sort_order=asc';
		guard.beginSelfNavigation(urlDra, revDra);

		// While goto(?query=dra) is in-flight, user keeps typing "gon"
		guard.markInputEdit();
		guard.markInputEdit();
		const revDragon = guard.markInputEdit();

		// Older goto(?query=dra) settles -> MUST be treated as stale so live input & debounce stay intact
		expect(guard.isStaleSelfNavigation('goto', urlDra)).toBe(true);

		// Newer debounced goto(?query=dragon) runs and settles -> fresh!
		const urlDragon = '/compendium?type=monsters&query=dragon&sort_by=name&sort_order=asc';
		guard.beginSelfNavigation(urlDragon, revDragon);
		expect(guard.isStaleSelfNavigation('goto', urlDragon)).toBe(false);

		// Superseded self-nav skipped by SvelteKit: newer goto settles directly -> fresh and queue drained
		const revA = guard.markInputEdit();
		guard.beginSelfNavigation('/compendium?type=monsters&query=a', revA);
		const revAb = guard.markInputEdit();
		guard.beginSelfNavigation('/compendium?type=monsters&query=ab', revAb);
		expect(guard.isStaleSelfNavigation('goto', '/compendium?type=monsters&query=ab')).toBe(false);

		// External history (popstate) and link navigations ALWAYS sync from URL even with newer local edits
		const revPending = guard.markInputEdit();
		guard.beginSelfNavigation('/compendium?type=monsters&query=xyz', revPending);
		guard.markInputEdit();
		expect(guard.isStaleSelfNavigation('popstate', '/compendium?type=monsters&query=dragon')).toBe(
			false
		);

		const revLink = guard.markInputEdit();
		const token = guard.beginSelfNavigation('/compendium?type=magick', revLink);
		guard.cancelSelfNavigation(token);
		expect(guard.isStaleSelfNavigation('link', '/compendium?type=skills')).toBe(false);
	});
});
