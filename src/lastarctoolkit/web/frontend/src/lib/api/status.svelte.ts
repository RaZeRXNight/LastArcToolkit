export interface ApiError extends Error {
	status?: number;
	offline?: boolean;
}

const OFFLINE_ERROR_PATTERNS = [
	'failed to fetch',
	'networkerror',
	'network request failed',
	'load failed',
	'econnrefused',
	'err_connection_refused',
	'server is offline',
	'server is currently offline',
	'unable to reach',
	'the internet connection appears to be offline'
];

export function isOfflineHttpStatus(status: number, hasStructuredDetail = false): boolean {
	if (status === 502 || status === 503 || status === 504) {
		return true;
	}
	// Vite dev proxy and reverse proxies commonly emit a plain/empty 500 when the backend is down
	if (status === 500 && !hasStructuredDetail) {
		return true;
	}
	return false;
}

export function isOfflineError(err: unknown): boolean {
	if (!err) return false;
	if (typeof err === 'object') {
		const record = err as {
			offline?: unknown;
			status?: unknown;
			name?: unknown;
			message?: unknown;
		};
		if (record.offline === true) return true;
		if (record.name === 'TypeError' && typeof record.message === 'string') {
			const msg = record.message.toLowerCase();
			if (OFFLINE_ERROR_PATTERNS.some((pattern) => msg.includes(pattern))) {
				return true;
			}
		}
		if (typeof record.status === 'number') {
			if (record.status === 502 || record.status === 503 || record.status === 504) {
				return true;
			}
		}
	}
	const message =
		typeof err === 'string'
			? err.toLowerCase()
			: err instanceof Error
				? err.message.toLowerCase()
				: '';
	return OFFLINE_ERROR_PATTERNS.some((pattern) => message.includes(pattern));
}

export function createApiError(
	message: string,
	options: { status?: number; offline?: boolean } = {}
): ApiError {
	const err = new Error(message) as ApiError;
	if (options.status !== undefined) err.status = options.status;
	if (options.offline !== undefined) err.offline = options.offline;
	return err;
}

export function formatOfflineErrorMessage(context?: string): string {
	const prefix = context ? `${context}: ` : '';
	return `${prefix}The Last Arc API server is currently offline or unreachable.`;
}

class ServerStatusStore {
	offline = $state(false);
	checking = $state(false);
	lastError = $state<string | null>(null);
	lastCheckedAt = $state<number | null>(null);

	markOnline(): void {
		this.offline = false;
		this.lastError = null;
		this.lastCheckedAt = Date.now();
	}

	markOffline(reason?: string): void {
		this.offline = true;
		this.lastError = reason ?? formatOfflineErrorMessage();
		this.lastCheckedAt = Date.now();
	}

	reportResponse(response: Response, hasStructuredDetail = false): boolean {
		if (response.ok || response.status < 500) {
			this.markOnline();
			return false;
		}
		if (isOfflineHttpStatus(response.status, hasStructuredDetail)) {
			this.markOffline(formatOfflineErrorMessage());
			return true;
		}
		return false;
	}

	async checkConnection(customFetch: typeof fetch = fetch): Promise<boolean> {
		if (this.checking) return !this.offline;
		this.checking = true;
		try {
			const res = await customFetch('/v1/api/books', {
				method: 'GET',
				cache: 'no-store'
			});
			if (res.ok || res.status < 500) {
				this.markOnline();
				return true;
			}
			this.markOffline(formatOfflineErrorMessage());
			return false;
		} catch (err) {
			if (err instanceof DOMException && err.name === 'AbortError') {
				return !this.offline;
			}
			this.markOffline(formatOfflineErrorMessage());
			return false;
		} finally {
			this.checking = false;
		}
	}
}

export const serverStatus = new ServerStatusStore();
