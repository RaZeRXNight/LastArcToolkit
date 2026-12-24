import { authState } from '#lib/auth/client.svelte.js';
import type { LayoutLoad } from './$types';

export const ssr = false;

export const load: LayoutLoad = ({ fetch }) => {
	// Start session hydration immediately at router boot without blocking public routes.
	void authState.ensureSession(fetch);
	return {};
};
