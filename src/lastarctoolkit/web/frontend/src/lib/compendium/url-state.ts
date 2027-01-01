import { CATEGORY_MAP, COMPENDIUM_SOURCES_STORAGE_KEY, PAGE_SIZE } from '#lib/constants.js';
import { isElementType, type CompendiumBook, type ElementType } from './types.js';

export interface CompendiumQueryState {
	type: ElementType;
	query: string;
	/**
	 * Active source book UUIDs:
	 * - `null`: All available sources enabled (unrestricted)
	 * - `[]`: Explicitly no sources enabled
	 * - `string[]`: Restricted to the listed source book UUIDs
	 */
	sourceIds: string[] | null;
	filters: Record<string, string>;
	sortBy: string;
	sortOrder: 'asc' | 'desc';
	offset: number;
	itemName: string | null;
	itemId: string | null;
}

export interface SavedSourcesPreference {
	remember: boolean;
	sourceIds: string[] | null;
}

export const DEFAULT_SAVED_SOURCES_PREFERENCE: SavedSourcesPreference = {
	remember: true,
	sourceIds: null
};

export function getDefaultCategorySort(type: ElementType): {
	sortBy: string;
	sortOrder: 'asc' | 'desc';
} {
	const category = CATEGORY_MAP[type];
	const sortBy =
		category.defaultSortBy && category.sortFields.some((f) => f.value === category.defaultSortBy)
			? category.defaultSortBy
			: 'name';
	const sortOrder: 'asc' | 'desc' = category.defaultSortOrder ?? 'asc';
	return { sortBy, sortOrder };
}

export function normalizeSourceIds(ids: readonly string[]): string[] {
	const seen = new Set<string>();
	const result: string[] = [];
	for (const raw of ids) {
		for (const token of raw.split(',')) {
			const cleaned = token.trim();
			if (cleaned && !seen.has(cleaned)) {
				seen.add(cleaned);
				result.push(cleaned);
			}
		}
	}
	return result;
}

export function areSourceSelectionsEqual(
	a: readonly string[] | null,
	b: readonly string[] | null
): boolean {
	if (a === null && b === null) return true;
	if (a === null || b === null) return false;
	if (a.length !== b.length) return false;
	const setA = new Set(a);
	return b.every((id) => setA.has(id));
}

export function resolveEffectiveSourceIds(
	sourceIds: readonly string[] | null,
	books: readonly CompendiumBook[]
): string[] {
	if (sourceIds === null) {
		return books.map((b) => b.uuid);
	}
	if (books.length === 0) {
		return [...sourceIds];
	}
	const valid = new Set(books.map((b) => b.uuid));
	return sourceIds.filter((id) => valid.has(id));
}

export function collapseAllSourcesSelection(
	selectedIds: readonly string[],
	books: readonly CompendiumBook[]
): string[] | null {
	const normalized = normalizeSourceIds(selectedIds);
	if (books.length > 0 && normalized.length >= books.length) {
		const selectedSet = new Set(normalized);
		if (books.every((b) => selectedSet.has(b.uuid))) {
			return null;
		}
	}
	return normalized;
}

/**
 * Prunes stale book UUIDs against loaded `books`:
 * - `null` (All Sources) stays `null`.
 * - `[]` (explicit `sources=none`) stays `[]`.
 * - When `books` is empty (not loaded yet), preserves non-empty `sourceIds` normalized.
 * - When a non-empty `sourceIds` list prunes to 0 valid books (e.g. after DB reset/re-import
 *   generating new book UUIDs), falls back to `null` (All Sources) instead of `[]`.
 * - When all remaining valid IDs cover every loaded book, collapses to `null` (All Sources).
 */
export function pruneStaleSourceIds(
	sourceIds: readonly string[] | null,
	books: readonly CompendiumBook[]
): string[] | null {
	if (sourceIds === null) return null;
	if (sourceIds.length === 0) return [];
	const normalized = normalizeSourceIds(sourceIds);
	if (normalized.length === 0) return [];
	if (books.length === 0) return normalized;

	const validSet = new Set(books.map((b) => b.uuid));
	const valid = normalized.filter((id) => validSet.has(id));
	if (valid.length === 0) {
		return null;
	}
	return collapseAllSourcesSelection(valid, books);
}

export function pruneSavedSourcesPreference(
	preference: SavedSourcesPreference,
	books: readonly CompendiumBook[]
): { preference: SavedSourcesPreference; changed: boolean } {
	if (!preference.remember || preference.sourceIds === null) {
		return { preference, changed: false };
	}
	const pruned = pruneStaleSourceIds(preference.sourceIds, books);
	if (areSourceSelectionsEqual(pruned, preference.sourceIds)) {
		return { preference, changed: false };
	}
	return {
		preference: {
			remember: true,
			sourceIds: pruned
		},
		changed: true
	};
}

export interface ResolvedFetchSourceSelection {
	/** Normalized selection to reflect in UI / URL (`null` = all, `[]` = none, `string[]` = subset). */
	sourceIds: string[] | null;
	/** True when zero sources are explicitly enabled (`sources=none`) and API queries must be skipped. */
	skipFetch: boolean;
	/** Value to pass as `source_id` to `fetchCompendium()` when `skipFetch` is false (`undefined` = all sources). */
	querySourceIds: string[] | undefined;
}

export function resolveFetchSourceSelection(
	sourceIds: readonly string[] | null,
	books: readonly CompendiumBook[]
): ResolvedFetchSourceSelection {
	const pruned = pruneStaleSourceIds(sourceIds, books);
	if (pruned === null) {
		return { sourceIds: null, skipFetch: false, querySourceIds: undefined };
	}
	if (pruned.length === 0) {
		return { sourceIds: [], skipFetch: true, querySourceIds: undefined };
	}
	return { sourceIds: pruned, skipFetch: false, querySourceIds: pruned };
}

export function loadSavedSourcesPreference(
	storage: Pick<Storage, 'getItem'> | null | undefined = typeof localStorage !== 'undefined'
		? localStorage
		: null
): SavedSourcesPreference {
	if (!storage) return { ...DEFAULT_SAVED_SOURCES_PREFERENCE };
	try {
		const raw = storage.getItem(COMPENDIUM_SOURCES_STORAGE_KEY);
		if (!raw) return { ...DEFAULT_SAVED_SOURCES_PREFERENCE };
		const parsed = JSON.parse(raw) as unknown;
		if (!parsed || typeof parsed !== 'object') {
			return { ...DEFAULT_SAVED_SOURCES_PREFERENCE };
		}
		const record = parsed as Record<string, unknown>;
		const remember = typeof record.remember === 'boolean' ? record.remember : true;
		if (!remember) {
			return { remember: false, sourceIds: null };
		}
		if (record.sourceIds === null || record.sourceIds === undefined) {
			return { remember: true, sourceIds: null };
		}
		if (Array.isArray(record.sourceIds)) {
			const clean = normalizeSourceIds(
				record.sourceIds.filter((item): item is string => typeof item === 'string')
			);
			return { remember: true, sourceIds: clean };
		}
		return { ...DEFAULT_SAVED_SOURCES_PREFERENCE };
	} catch {
		return { ...DEFAULT_SAVED_SOURCES_PREFERENCE };
	}
}

export function saveSourcesPreference(
	preference: SavedSourcesPreference,
	storage: Pick<Storage, 'setItem' | 'removeItem'> | null | undefined = typeof localStorage !==
	'undefined'
		? localStorage
		: null
): void {
	if (!storage) return;
	try {
		const payload: SavedSourcesPreference = preference.remember
			? {
					remember: true,
					sourceIds: preference.sourceIds === null ? null : normalizeSourceIds(preference.sourceIds)
				}
			: { remember: false, sourceIds: null };
		storage.setItem(COMPENDIUM_SOURCES_STORAGE_KEY, JSON.stringify(payload));
	} catch {
		// Best-effort browser persistence when storage is unavailable or restricted
	}
}

export function parseCompendiumUrlParams(
	searchParams: URLSearchParams,
	savedPreference?: SavedSourcesPreference | null
): {
	state: CompendiumQueryState;
	hasExplicitSourceParam: boolean;
} {
	const rawType = searchParams.get('type');
	const type: ElementType = isElementType(rawType) ? rawType : 'monsters';
	const category = CATEGORY_MAP[type];

	const query = searchParams.get('query') ?? '';

	const rawSourceIds = searchParams.getAll('source_id');
	const normalizedSourceIds = normalizeSourceIds(rawSourceIds);
	const rawSourcesMode = searchParams.get('sources')?.trim().toLowerCase() ?? '';

	let sourceIds: string[] | null = null;
	let hasExplicitSourceParam = false;

	if (normalizedSourceIds.length > 0) {
		sourceIds = normalizedSourceIds;
		hasExplicitSourceParam = true;
	} else if (rawSourcesMode === 'none') {
		sourceIds = [];
		hasExplicitSourceParam = true;
	} else if (rawSourcesMode === 'all') {
		sourceIds = null;
		hasExplicitSourceParam = true;
	} else if (savedPreference?.remember && savedPreference.sourceIds !== null) {
		sourceIds = [...savedPreference.sourceIds];
	}

	const defaultSort = getDefaultCategorySort(type);
	const rawSortBy = searchParams.get('sort_by')?.trim() ?? '';
	const sortBy = category.sortFields.some((f) => f.value === rawSortBy)
		? rawSortBy
		: defaultSort.sortBy;

	const rawSortOrder = searchParams.get('sort_order')?.trim().toLowerCase();
	const sortOrder: 'asc' | 'desc' =
		rawSortOrder === 'asc' || rawSortOrder === 'desc'
			? rawSortOrder
			: sortBy === defaultSort.sortBy
				? defaultSort.sortOrder
				: 'asc';

	const rawOffset = searchParams.get('offset')?.trim();
	const parsedOffset = rawOffset ? Number.parseInt(rawOffset, 10) : 0;
	const offset =
		Number.isFinite(parsedOffset) && parsedOffset >= 0
			? Math.floor(parsedOffset / PAGE_SIZE) * PAGE_SIZE
			: 0;

	const filters: Record<string, string> = {};
	for (const def of category.filters) {
		const val = searchParams.get(def.key)?.trim();
		if (val) {
			filters[def.key] = val;
		}
	}

	const itemName = searchParams.get('item')?.trim() || null;
	const itemId = searchParams.get('item_id')?.trim() || null;

	return {
		state: {
			type,
			query,
			sourceIds,
			filters,
			sortBy,
			sortOrder,
			offset,
			itemName,
			itemId
		},
		hasExplicitSourceParam
	};
}

export function buildCompendiumSearchParams(
	state: CompendiumQueryState,
	savedPreference?: SavedSourcesPreference | null
): URLSearchParams {
	const params = new URLSearchParams();
	const category = CATEGORY_MAP[state.type];

	params.set('type', state.type);

	const trimmedQuery = state.query.trim();
	if (trimmedQuery) {
		params.set('query', trimmedQuery);
	}

	if (state.sourceIds === null) {
		if (savedPreference?.remember && savedPreference.sourceIds !== null) {
			params.set('sources', 'all');
		}
	} else if (state.sourceIds.length === 0) {
		params.set('sources', 'none');
	} else {
		for (const id of normalizeSourceIds(state.sourceIds)) {
			params.append('source_id', id);
		}
	}

	for (const def of category.filters) {
		const val = state.filters[def.key]?.trim();
		if (val) {
			params.set(def.key, val);
		}
	}

	params.set('sort_by', state.sortBy);
	params.set('sort_order', state.sortOrder);

	if (state.offset > 0) {
		params.set('offset', String(state.offset));
	}

	if (state.itemName?.trim()) {
		params.set('item', state.itemName.trim());
		if (state.itemId?.trim()) {
			params.set('item_id', state.itemId.trim());
		}
	} else if (state.itemId?.trim()) {
		params.set('item_id', state.itemId.trim());
	}

	return params;
}

export function getQueryFetchSignature(state: CompendiumQueryState): string {
	const category = CATEGORY_MAP[state.type];
	const activeFilters = category.filters
		.map((def) => [def.key, state.filters[def.key]?.trim() ?? ''] as const)
		.filter(([, value]) => value.length > 0);

	return JSON.stringify({
		type: state.type,
		query: state.query.trim(),
		sourceIds: state.sourceIds === null ? null : [...normalizeSourceIds(state.sourceIds)].sort(),
		filters: activeFilters,
		sortBy: state.sortBy,
		sortOrder: state.sortOrder,
		offset: state.offset
	});
}

export interface PendingSelfNavigation {
	token: number;
	target: string;
	inputRevision: number;
}

export class CompendiumNavigationGuard {
	private editRevision = 0;
	private navSeq = 0;
	private pending: PendingSelfNavigation[] = [];

	get inputEditRevision(): number {
		return this.editRevision;
	}

	markInputEdit(): number {
		this.editRevision += 1;
		return this.editRevision;
	}

	beginSelfNavigation(target: string, inputRevision = this.editRevision): number {
		const token = ++this.navSeq;
		this.pending.push({ token, target, inputRevision });
		return token;
	}

	cancelSelfNavigation(token: number): void {
		this.pending = this.pending.filter((entry) => entry.token !== token);
	}

	/**
	 * Evaluates an `afterNavigate` event.
	 * Returns `true` when the settling navigation is an older self-initiated `goto`
	 * superseded by newer local user input (so callers preserve live input and pending debounces).
	 * Returns `false` for current self-navigations, `popstate`, `link`, `enter`, or external navigations.
	 */
	isStaleSelfNavigation(navType: string | null | undefined, currentLocation: string): boolean {
		if (navType !== 'goto') {
			this.pending = [];
			return false;
		}
		let matchIdx = -1;
		for (let i = this.pending.length - 1; i >= 0; i -= 1) {
			if (this.pending[i].target === currentLocation) {
				matchIdx = i;
				break;
			}
		}
		if (matchIdx < 0) {
			this.pending = [];
			return false;
		}
		const matched = this.pending[matchIdx];
		this.pending = this.pending.slice(matchIdx + 1);
		return matched.inputRevision < this.editRevision;
	}

	reset(): void {
		this.pending = [];
	}
}
