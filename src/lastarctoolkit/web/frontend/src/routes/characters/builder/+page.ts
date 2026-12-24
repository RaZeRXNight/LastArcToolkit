import { authState } from '#lib/auth/client.svelte.js';
import { fetchCharacterOptionsSection } from '#lib/characters/types.js';
import { fetchCompendiumBooks } from '#lib/compendium/types.js';
import { loadSavedSourcesPreference } from '#lib/compendium/url-state.js';
import { characterVault } from '#lib/storage/characterVault.svelte.js';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ url, fetch }) => {
	const campaignId = url.searchParams.get('campaign_id') || undefined;
	const savedSources = loadSavedSourcesPreference();
	const sourceIds = savedSources.remember ? savedSources.sourceIds : null;

	// Warm core catalogs, books, vault, and session in parallel on navigation/hover
	await Promise.all([
		authState.ensureSession(fetch),
		characterVault.init(),
		fetchCompendiumBooks({ fetch }).catch(() => []),
		fetchCharacterOptionsSection({
			campaign_id: campaignId,
			source_ids: sourceIds,
			sections: 'core',
			fetch
		}).catch(() => ({}))
	]);

	// Fire-and-forget deferred catalog warmup so Step 6-9 catalogs are ready in cache
	void fetchCharacterOptionsSection({
		campaign_id: campaignId,
		source_ids: sourceIds,
		sections: 'deferred',
		fetch
	}).catch(() => {});

	return {};
};
