import type { HandleClientError } from '@sveltejs/kit/hooks';
import { formatOfflineErrorMessage, isOfflineError, serverStatus } from '#lib/api/status.svelte.js';

export const handleError: HandleClientError = ({ kind, error }) => {
	// Preserve framework errors such as 404 Not Found as-is
	if (kind === 'framework') {
		return;
	}

	const browserOffline = typeof navigator !== 'undefined' && navigator.onLine === false;
	const offline = browserOffline || isOfflineError(error) || serverStatus.offline;

	if (offline) {
		const offlineMsg = formatOfflineErrorMessage();
		serverStatus.markOffline(offlineMsg);
		return {
			status: 503,
			message: offlineMsg,
			offline: true,
			code: 'SERVER_OFFLINE'
		};
	}

	if (kind === 'app') {
		return;
	}

	const resolvedMessage =
		error instanceof Error && error.message.trim()
			? error.message
			: 'An unexpected error occurred.';

	return {
		message: resolvedMessage,
		offline: false
	};
};
