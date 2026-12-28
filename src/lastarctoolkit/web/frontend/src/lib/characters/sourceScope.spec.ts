import type { CompendiumBook } from '#lib/compendium/types.js';
import { describe, expect, it } from 'vitest';
import {
	extractCharacterSourceIds,
	formatSourceScopeLabel,
	getEnabledSourceNames,
	isSourceScopeRestricted,
	resolveSheetSourceIds
} from './sourceScope.js';

const SAMPLE_BOOKS: CompendiumBook[] = [
	{ uuid: 'book-core', name: 'Core Rulebook' },
	{ uuid: 'book-exp', name: 'Ivalice Expansion' },
	{ uuid: 'book-bestiary', name: 'Bestiary Vol. 2' }
];

describe('Character Sheet source limitation helpers', () => {
	it('extracts null when enabled_source_ids is unset or null, and preserves empty arrays', () => {
		expect(extractCharacterSourceIds(undefined)).toBeNull();
		expect(extractCharacterSourceIds({})).toBeNull();
		expect(extractCharacterSourceIds({ enabled_source_ids: null })).toBeNull();
		expect(extractCharacterSourceIds({ enabled_source_ids: [] })).toEqual([]);
		expect(
			extractCharacterSourceIds({ enabled_source_ids: [' book-core ', 'book-core', '', 123] })
		).toEqual(['book-core']);
	});

	it('intersects character and campaign source IDs accurately', () => {
		expect(resolveSheetSourceIds(null, null)).toBeNull();
		expect(resolveSheetSourceIds(['book-core'], null)).toEqual(['book-core']);
		expect(resolveSheetSourceIds(null, ['book-core', 'book-exp'])).toEqual([
			'book-core',
			'book-exp'
		]);
		expect(
			resolveSheetSourceIds(['book-core', 'book-bestiary'], ['book-core', 'book-exp'])
		).toEqual(['book-core']);
		expect(resolveSheetSourceIds([], ['book-core'])).toEqual([]);
		expect(resolveSheetSourceIds(['book-bestiary'], ['book-core'])).toEqual([]);
	});

	it('detects whether the effective selection is restricted relative to available books', () => {
		expect(isSourceScopeRestricted(null, SAMPLE_BOOKS)).toBe(false);
		expect(isSourceScopeRestricted(['book-core', 'book-exp', 'book-bestiary'], SAMPLE_BOOKS)).toBe(
			false
		);
		expect(isSourceScopeRestricted(['book-core'], SAMPLE_BOOKS)).toBe(true);
		expect(isSourceScopeRestricted([], SAMPLE_BOOKS)).toBe(true);
		expect(isSourceScopeRestricted(['book-core'], [])).toBe(true);
	});

	it('formats compact labels and resolves book names', () => {
		expect(getEnabledSourceNames(['book-core', 'book-exp'], SAMPLE_BOOKS)).toEqual([
			'Core Rulebook',
			'Ivalice Expansion'
		]);
		expect(formatSourceScopeLabel(null, SAMPLE_BOOKS)).toBeNull();
		expect(formatSourceScopeLabel([], SAMPLE_BOOKS)).toBe('Sources: 0 books');
		expect(formatSourceScopeLabel(['book-core'], SAMPLE_BOOKS)).toBe('Source: Core Rulebook');
		expect(formatSourceScopeLabel(['book-core', 'book-exp'], SAMPLE_BOOKS)).toBe(
			'Sources: 2 books'
		);
	});
});
