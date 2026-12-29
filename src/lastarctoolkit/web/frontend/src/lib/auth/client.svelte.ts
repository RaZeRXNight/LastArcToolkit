import {
	formatOfflineErrorMessage,
	isOfflineHttpStatus,
	serverStatus
} from '#lib/api/status.svelte.js';

export interface AuthUser {
	id: string;
	name: string;
	email: string;
	email_verified: boolean;
	image: string | null;
	created_at: string | null;
	updated_at: string | null;
}

export interface AuthSessionData {
	id: string;
	user_id: string;
	token?: string;
	expires_at: string | null;
	ip_address: string | null;
	user_agent: string | null;
	created_at: string | null;
	updated_at: string | null;
}

export interface AuthPayload {
	user: AuthUser;
	session: AuthSessionData;
	token?: string;
}

const authChangeListeners: (() => void)[] = [];

export function onAuthStateCleared(listener: () => void): () => void {
	if (!authChangeListeners.includes(listener)) {
		authChangeListeners.push(listener);
	}
	return () => {
		const idx = authChangeListeners.indexOf(listener);
		if (idx >= 0) {
			authChangeListeners.splice(idx, 1);
		}
	};
}

function notifyAuthStateCleared(): void {
	for (const listener of [...authChangeListeners]) {
		try {
			listener();
		} catch {
			// Best-effort cache invalidation listener
		}
	}
}

export async function authFetch(
	input: string,
	init: RequestInit = {},
	customFetch: typeof fetch = fetch
): Promise<Response> {
	const headers = new Headers(init.headers);
	if (init.body && typeof init.body === 'string' && !headers.has('Content-Type')) {
		headers.set('Content-Type', 'application/json');
	}
	try {
		const response = await customFetch(input, {
			...init,
			headers,
			credentials: 'include'
		});
		if (response.ok || response.status < 500) {
			serverStatus.markOnline();
		} else if (response.status === 502 || response.status === 503 || response.status === 504) {
			serverStatus.markOffline(formatOfflineErrorMessage());
		} else if (response.status === 500) {
			const contentType = response.headers.get('content-type') ?? '';
			if (!contentType.includes('application/json')) {
				serverStatus.markOffline(formatOfflineErrorMessage());
			}
		}
		return response;
	} catch (err) {
		if (!(err instanceof DOMException && err.name === 'AbortError')) {
			serverStatus.markOffline(formatOfflineErrorMessage());
		}
		throw err;
	}
}

export class AuthClient {
	user = $state.raw<AuthUser | null>(null);
	session = $state.raw<AuthSessionData | null>(null);
	loading = $state<boolean>(false);
	initialized = $state<boolean>(false);
	error = $state<string | null>(null);
	sheetOpen = $state<boolean>(false);
	sheetMode = $state<'sign-in' | 'sign-up'>('sign-in');

	isAuthenticated = $derived(this.user !== null);

	private sessionPromise: Promise<AuthUser | null> | null = null;

	openSheet(mode: 'sign-in' | 'sign-up' = 'sign-in') {
		this.error = null;
		this.sheetMode = mode;
		this.sheetOpen = true;
	}

	closeSheet() {
		this.sheetOpen = false;
	}

	ensureSession(customFetch?: typeof fetch): Promise<AuthUser | null> {
		if (this.initialized) {
			return Promise.resolve(this.user);
		}
		if (this.sessionPromise) {
			return this.sessionPromise;
		}
		return this.refreshSession(customFetch);
	}

	async refreshSession(customFetch?: typeof fetch): Promise<AuthUser | null> {
		if (this.sessionPromise) {
			return this.sessionPromise;
		}
		this.loading = true;
		const request = (async () => {
			let settledDefinitively = false;
			try {
				const prevUserId = this.user?.id ?? null;
				const res = await authFetch('/v1/api/auth/get-session', {}, customFetch);
				if (!res.ok) {
					const contentType = res.headers.get('content-type') ?? '';
					if (isOfflineHttpStatus(res.status, contentType.includes('application/json'))) {
						serverStatus.markOffline(formatOfflineErrorMessage());
						return null;
					}
					settledDefinitively = true;
					this.user = null;
					this.session = null;
					if (prevUserId !== null) {
						notifyAuthStateCleared();
					}
					return null;
				}
				const data = (await res.json()) as {
					user: AuthUser | null;
					session: AuthSessionData | null;
				};
				settledDefinitively = true;
				const nextUser = data.user ?? null;
				const nextUserId = nextUser?.id ?? null;
				this.user = nextUser;
				this.session = data.session ?? null;
				if (prevUserId !== nextUserId) {
					notifyAuthStateCleared();
				}
				return this.user;
			} catch {
				return null;
			} finally {
				this.loading = false;
				if (settledDefinitively) {
					this.initialized = true;
				}
			}
		})();
		this.sessionPromise = request;
		void request.finally(() => {
			if (this.sessionPromise === request) {
				this.sessionPromise = null;
			}
		});
		return request;
	}

	async signInEmail(params: { email: string; password: string }): Promise<AuthUser> {
		this.loading = true;
		this.error = null;
		try {
			const res = await authFetch('/v1/api/auth/sign-in/email', {
				method: 'POST',
				body: JSON.stringify({
					email: params.email.trim(),
					password: params.password
				})
			});
			const payload = await res.json().catch(() => ({}));
			if (!res.ok) {
				const detail = payload?.detail ? String(payload.detail) : 'Invalid email or password.';
				this.error = detail;
				throw new Error(detail);
			}
			const authData = payload as AuthPayload;
			const prevUserId = this.user?.id ?? null;
			this.user = authData.user;
			this.session = authData.session;
			this.initialized = true;
			this.sheetOpen = false;
			if (prevUserId !== authData.user.id) {
				notifyAuthStateCleared();
			}
			return authData.user;
		} finally {
			this.loading = false;
		}
	}

	async signUpEmail(params: { email: string; password: string; name?: string }): Promise<AuthUser> {
		this.loading = true;
		this.error = null;
		try {
			const res = await authFetch('/v1/api/auth/sign-up/email', {
				method: 'POST',
				body: JSON.stringify({
					email: params.email.trim(),
					password: params.password,
					name: params.name?.trim() || undefined
				})
			});
			const payload = await res.json().catch(() => ({}));
			if (!res.ok) {
				const detail = payload?.detail ? String(payload.detail) : 'Unable to create account.';
				this.error = detail;
				throw new Error(detail);
			}
			const authData = payload as AuthPayload;
			const prevUserId = this.user?.id ?? null;
			this.user = authData.user;
			this.session = authData.session;
			this.initialized = true;
			this.sheetOpen = false;
			if (prevUserId !== authData.user.id) {
				notifyAuthStateCleared();
			}
			return authData.user;
		} finally {
			this.loading = false;
		}
	}

	async signOut(): Promise<void> {
		this.loading = true;
		this.error = null;
		try {
			const res = await authFetch('/v1/api/auth/sign-out', { method: 'POST' });
			if (!res.ok) {
				if (res.status === 401) {
					this.user = null;
					this.session = null;
					this.initialized = true;
					notifyAuthStateCleared();
					return;
				}
				const payload = await res.json().catch(() => ({}));
				const detail = payload?.detail ? String(payload.detail) : 'Unable to sign out.';
				this.error = detail;
				throw new Error(detail);
			}
			this.user = null;
			this.session = null;
			this.initialized = true;
			notifyAuthStateCleared();
		} catch (err) {
			if (!this.error) {
				this.error = err instanceof Error ? err.message : 'Unable to sign out.';
			}
			throw err;
		} finally {
			this.loading = false;
		}
	}
}

export const authState = new AuthClient();
