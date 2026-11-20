import { TOKEN_STORAGE_KEY } from '#lib/constants.js';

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
	token: string;
	expires_at: string | null;
	ip_address: string | null;
	user_agent: string | null;
	created_at: string | null;
	updated_at: string | null;
}

export interface AuthPayload {
	user: AuthUser;
	session: AuthSessionData;
	token: string;
}

function readStoredToken(): string | null {
	if (typeof localStorage === 'undefined') return null;
	try {
		return localStorage.getItem(TOKEN_STORAGE_KEY);
	} catch {
		return null;
	}
}

function writeStoredToken(token: string | null): void {
	if (typeof localStorage === 'undefined') return;
	try {
		if (token) {
			localStorage.setItem(TOKEN_STORAGE_KEY, token);
		} else {
			localStorage.removeItem(TOKEN_STORAGE_KEY);
		}
	} catch {
		// Ignore storage quota / privacy mode errors
	}
}

export async function authFetch(input: string, init: RequestInit = {}): Promise<Response> {
	const headers = new Headers(init.headers);
	const token = authState.token ?? readStoredToken();
	if (token && !headers.has('Authorization')) {
		headers.set('Authorization', `Bearer ${token}`);
	}
	if (init.body && typeof init.body === 'string' && !headers.has('Content-Type')) {
		headers.set('Content-Type', 'application/json');
	}
	return fetch(input, {
		...init,
		headers,
		credentials: 'include'
	});
}

class AuthClient {
	user = $state.raw<AuthUser | null>(null);
	session = $state.raw<AuthSessionData | null>(null);
	token = $state<string | null>(readStoredToken());
	loading = $state<boolean>(false);
	initialized = $state<boolean>(false);
	error = $state<string | null>(null);
	sheetOpen = $state<boolean>(false);
	sheetMode = $state<'sign-in' | 'sign-up'>('sign-in');

	isAuthenticated = $derived(this.user !== null);

	openSheet(mode: 'sign-in' | 'sign-up' = 'sign-in') {
		this.error = null;
		this.sheetMode = mode;
		this.sheetOpen = true;
	}

	closeSheet() {
		this.sheetOpen = false;
	}

	async refreshSession(): Promise<AuthUser | null> {
		this.loading = true;
		try {
			this.token = readStoredToken();
			const res = await authFetch('/v1/api/auth/get-session');
			if (!res.ok) {
				this.user = null;
				this.session = null;
				writeStoredToken(null);
				this.token = null;
				return null;
			}
			const data = (await res.json()) as {
				user: AuthUser | null;
				session: AuthSessionData | null;
			};
			this.user = data.user ?? null;
			this.session = data.session ?? null;
			if (data.session?.token) {
				this.token = data.session.token;
				writeStoredToken(data.session.token);
			} else if (!data.user) {
				this.token = null;
				writeStoredToken(null);
			}
			return this.user;
		} catch {
			return null;
		} finally {
			this.loading = false;
			this.initialized = true;
		}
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
			this.user = authData.user;
			this.session = authData.session;
			this.token = authData.token;
			writeStoredToken(authData.token);
			this.sheetOpen = false;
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
			this.user = authData.user;
			this.session = authData.session;
			this.token = authData.token;
			writeStoredToken(authData.token);
			this.sheetOpen = false;
			return authData.user;
		} finally {
			this.loading = false;
		}
	}

	async signOut(): Promise<void> {
		this.loading = true;
		this.error = null;
		try {
			await authFetch('/v1/api/auth/sign-out', { method: 'POST' });
		} finally {
			this.user = null;
			this.session = null;
			this.token = null;
			writeStoredToken(null);
			this.loading = false;
		}
	}
}

export const authState = new AuthClient();
