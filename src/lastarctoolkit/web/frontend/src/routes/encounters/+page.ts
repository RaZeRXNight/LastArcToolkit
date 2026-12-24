import { authState } from '#lib/auth/client.svelte.js';
import { fetchCompendiumBooks } from '#lib/compendium/types.js';
import { characterVault } from '#lib/storage/characterVault.svelte.js';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ fetch }) => {
	await Promise.all([
		authState.ensureSession(fetch),
		characterVault.init(),
		fetchCompendiumBooks({ fetch }).catch(() => [])
	]);
	return {};
};
