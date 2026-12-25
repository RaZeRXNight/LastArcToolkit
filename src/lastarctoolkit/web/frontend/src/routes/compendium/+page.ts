import {
	fetchCompendium,
	fetchCompendiumBooks,
	type CompendiumBook,
	type CompendiumEntry
} from '#lib/compendium/types.js';
import {
	getQueryFetchSignature,
	loadSavedSourcesPreference,
	parseCompendiumUrlParams,
	type CompendiumQueryState,
	type SavedSourcesPreference
} from '#lib/compendium/url-state.js';
import { PAGE_SIZE } from '#lib/constants.js';
import type { PageLoad } from './$types';

export interface CompendiumPageLoadData {
	savedSourcesPreference: SavedSourcesPreference;
	parsedState: CompendiumQueryState;
	fetchSignature: string;
	books: CompendiumBook[];
	entries: CompendiumEntry[];
	errorMessage: string | null;
}

export const load: PageLoad = async ({ url, fetch, depends }): Promise<CompendiumPageLoadData> => {
	depends('app:compendium');

	const savedSourcesPreference = loadSavedSourcesPreference();
	const parsed = parseCompendiumUrlParams(url.searchParams, savedSourcesPreference);
	const parsedState = parsed.state;
	const fetchSignature = getQueryFetchSignature(parsedState);

	const booksPromise = fetchCompendiumBooks({ fetch }).catch((): CompendiumBook[] => []);

	// Explicitly 0 sources enabled: skip compendium query API call
	if (parsedState.sourceIds !== null && parsedState.sourceIds.length === 0) {
		const books = await booksPromise;
		return {
			savedSourcesPreference,
			parsedState,
			fetchSignature,
			books,
			entries: [],
			errorMessage: null
		};
	}

	let books: CompendiumBook[];
	let entries: CompendiumEntry[] = [];
	let errorMessage: string | null = null;

	try {
		const [loadedBooks, response] = await Promise.all([
			booksPromise,
			fetchCompendium(
				{
					type: parsedState.type,
					query: parsedState.query,
					source_id: parsedState.sourceIds ?? undefined,
					filters: parsedState.filters,
					sort_by: parsedState.sortBy,
					sort_order: parsedState.sortOrder,
					limit: PAGE_SIZE,
					offset: parsedState.offset
				},
				{ fetch }
			)
		]);
		books = loadedBooks;
		entries = response.results;
	} catch (err) {
		books = await booksPromise;
		errorMessage = err instanceof Error ? err.message : 'Unable to load compendium entries.';
	}

	return {
		savedSourcesPreference,
		parsedState,
		fetchSignature,
		books,
		entries,
		errorMessage
	};
};
