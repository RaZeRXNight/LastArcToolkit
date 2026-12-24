import { beforeEach, describe, expect, it, vi } from 'vitest';
import {
	createApiError,
	isOfflineError,
	isOfflineHttpStatus,
	serverStatus
} from './status.svelte.js';

describe('server offline detection and status store', () => {
	beforeEach(() => {
		serverStatus.markOnline();
	});

	it('classifies proxy 500 without JSON detail and 502/503/504 as offline statuses', () => {
		expect(isOfflineHttpStatus(502)).toBe(true);
		expect(isOfflineHttpStatus(503)).toBe(true);
		expect(isOfflineHttpStatus(504)).toBe(true);
		expect(isOfflineHttpStatus(500, false)).toBe(true);
		expect(isOfflineHttpStatus(500, true)).toBe(false);
		expect(isOfflineHttpStatus(404, false)).toBe(false);
		expect(isOfflineHttpStatus(401, true)).toBe(false);
	});

	it('detects network TypeError and flagged ApiError as offline errors', () => {
		expect(isOfflineError(new TypeError('Failed to fetch'))).toBe(true);
		expect(isOfflineError(createApiError('Backend down', { status: 503, offline: true }))).toBe(
			true
		);
		expect(isOfflineError(new Error('Invalid email or password.'))).toBe(false);
		expect(isOfflineError(createApiError('Not found', { status: 404, offline: false }))).toBe(
			false
		);
	});

	it('updates serverStatus via checkConnection on offline and recovery', async () => {
		const fetchMock = vi
			.fn<typeof fetch>()
			.mockRejectedValueOnce(new TypeError('Failed to fetch'))
			.mockResolvedValueOnce(
				new Response(JSON.stringify({ count: 1, results: [] }), {
					status: 200,
					headers: { 'Content-Type': 'application/json' }
				})
			);

		expect(await serverStatus.checkConnection(fetchMock)).toBe(false);
		expect(serverStatus.offline).toBe(true);

		expect(await serverStatus.checkConnection(fetchMock)).toBe(true);
		expect(serverStatus.offline).toBe(false);
		expect(serverStatus.lastError).toBeNull();
	});
});
