import { authState } from '#lib/auth/client.svelte.js';
import { fetchCharacterOptionsSection } from '#lib/characters/types.js';
import { characterVault } from '#lib/storage/characterVault.svelte.js';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ fetch }) => {
	await Promise.all([
		authState.ensureSession(fetch),
		characterVault.init(),
		fetchCharacterOptionsSection({ sections: 'core', fetch }).catch(() => ({}))
	]);
	return {};
};
