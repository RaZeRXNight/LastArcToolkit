import { authState } from '#lib/auth/client.svelte.js';
import { characterVault } from '#lib/storage/characterVault.svelte.js';
import type { LayoutLoad } from './$types';

export const ssr = false;

export const load: LayoutLoad = ({ fetch }) => {
	// Start session hydration and browser character vault warmup immediately without blocking public routes.
	void authState.ensureSession(fetch);
	void characterVault.init();
	return {};
};
