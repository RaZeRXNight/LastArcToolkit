import { afterEach, describe, expect, it, vi } from 'vitest';
import { serverStatus } from '#lib/api/status.svelte.js';
import {
	AuthClient,
	onAuthStateAuthenticated,
	onAuthStateCleared,
	onAuthStateSignedOut,
	type AuthUser
} from './client.svelte.js';

function makeUser(id: string, name = 'Adventurer'): AuthUser {
	return {
		id,
		name,
		email: `${id}@example.com`,
		email_verified: true,
		image: null,
		created_at: '2026-12-20T00:00:00.000Z',
		updated_at: '2026-12-20T00:00:00.000Z'
	};
}

function makeSession(userId: string) {
	return {
		id: `sess-${userId}`,
		user_id: userId,
		expires_at: '2027-01-01T00:00:00.000Z',
		ip_address: null,
		user_agent: null,
		created_at: '2026-12-20T00:00:00.000Z',
		updated_at: '2026-12-20T00:00:00.000Z'
	};
}

describe('AuthClient', () => {
	afterEach(() => {
		vi.restoreAllMocks();
		vi.unstubAllGlobals();
		serverStatus.markOnline();
	});

	it('recovers via ensureSession() after an offline network error on initial load', async () => {
		const client = new AuthClient();
		const alice = makeUser('user-a', 'Alice');
		let callCount = 0;

		const customFetch = vi.fn(async () => {
			callCount += 1;
			if (callCount === 1) {
				throw new TypeError('Failed to fetch');
			}
			return new Response(JSON.stringify({ user: alice, session: makeSession(alice.id) }), {
				status: 200,
				headers: { 'content-type': 'application/json' }
			});
		}) as unknown as typeof fetch;

		// 1. Initial load while offline must NOT permanently lock initialized = true,
		//    but marks sessionChecked & ready = true so offline local views do not hang on a spinner
		const first = await client.ensureSession(customFetch);
		expect(first).toBeNull();
		expect(client.initialized).toBe(false);
		expect(client.sessionChecked).toBe(true);
		expect(client.ready).toBe(true);
		expect(serverStatus.offline).toBe(true);

		// 2. Once server comes back online, ensureSession() retries and hydrates the user
		const second = await client.ensureSession(customFetch);
		expect(second?.id).toBe('user-a');
		expect(client.user?.id).toBe('user-a');
		expect(client.initialized).toBe(true);
		expect(serverStatus.offline).toBe(false);
		expect(callCount).toBe(2);

		// 3. Subsequent ensureSession() uses cached initialized state without re-fetching
		const third = await client.ensureSession(customFetch);
		expect(third?.id).toBe('user-a');
		expect(callCount).toBe(2);
	});

	it('does not permanently lock initialized when get-session returns an offline HTTP status (503 / plain 500)', async () => {
		const client = new AuthClient();
		const bob = makeUser('user-b', 'Bob');
		let callCount = 0;

		const customFetch = vi.fn(async () => {
			callCount += 1;
			if (callCount === 1) {
				return new Response('Service Unavailable', {
					status: 503,
					headers: { 'content-type': 'text/plain' }
				});
			}
			if (callCount === 2) {
				return new Response('Internal Proxy Error', {
					status: 500,
					headers: { 'content-type': 'text/plain' }
				});
			}
			return new Response(JSON.stringify({ user: bob, session: makeSession(bob.id) }), {
				status: 200,
				headers: { 'content-type': 'application/json' }
			});
		}) as unknown as typeof fetch;

		expect(await client.ensureSession(customFetch)).toBeNull();
		expect(client.initialized).toBe(false);
		expect(serverStatus.offline).toBe(true);

		expect(await client.ensureSession(customFetch)).toBeNull();
		expect(client.initialized).toBe(false);

		const recovered = await client.ensureSession(customFetch);
		expect(recovered?.id).toBe('user-b');
		expect(client.initialized).toBe(true);
		expect(serverStatus.offline).toBe(false);
		expect(callCount).toBe(3);
	});

	it('fires onAuthStateCleared when refreshSession detects session expiry (200 null or 401)', async () => {
		const client = new AuthClient();
		const alice = makeUser('user-a', 'Alice');
		let clearedCount = 0;
		const unsubscribe = onAuthStateCleared(() => {
			clearedCount += 1;
		});

		try {
			// Initial sign-in via refreshSession: null -> user-a notifies once
			await client.refreshSession(
				vi.fn(
					async () =>
						new Response(JSON.stringify({ user: alice, session: makeSession(alice.id) }), {
							status: 200,
							headers: { 'content-type': 'application/json' }
						})
				) as unknown as typeof fetch
			);
			expect(client.user?.id).toBe('user-a');
			expect(clearedCount).toBe(1);

			// Same-user refresh must NOT fire spuriously
			await client.refreshSession(
				vi.fn(
					async () =>
						new Response(JSON.stringify({ user: alice, session: makeSession(alice.id) }), {
							status: 200,
							headers: { 'content-type': 'application/json' }
						})
				) as unknown as typeof fetch
			);
			expect(clearedCount).toBe(1);

			// Session expiry via 200 { user: null, session: null } fires onAuthStateCleared
			await client.refreshSession(
				vi.fn(
					async () =>
						new Response(JSON.stringify({ user: null, session: null }), {
							status: 200,
							headers: { 'content-type': 'application/json' }
						})
				) as unknown as typeof fetch
			);
			expect(client.user).toBeNull();
			expect(client.initialized).toBe(true);
			expect(clearedCount).toBe(2);

			// Re-authenticate, then expire via definitive HTTP 401
			await client.refreshSession(
				vi.fn(
					async () =>
						new Response(JSON.stringify({ user: alice, session: makeSession(alice.id) }), {
							status: 200,
							headers: { 'content-type': 'application/json' }
						})
				) as unknown as typeof fetch
			);
			expect(clearedCount).toBe(3);

			await client.refreshSession(
				vi.fn(
					async () =>
						new Response(JSON.stringify({ detail: 'Unauthorized' }), {
							status: 401,
							headers: { 'content-type': 'application/json' }
						})
				) as unknown as typeof fetch
			);
			expect(client.user).toBeNull();
			expect(client.initialized).toBe(true);
			expect(clearedCount).toBe(4);
		} finally {
			unsubscribe();
		}
	});

	it('notifies on user transitions in signInEmail, signUpEmail, and signOut', async () => {
		const client = new AuthClient();
		const alice = makeUser('user-a', 'Alice');
		const bob = makeUser('user-b', 'Bob');
		let clearedCount = 0;
		const unsubscribe = onAuthStateCleared(() => {
			clearedCount += 1;
		});

		try {
			// signInEmail: null -> user-a
			vi.stubGlobal(
				'fetch',
				vi.fn(
					async () =>
						new Response(JSON.stringify({ user: alice, session: makeSession(alice.id) }), {
							status: 200,
							headers: { 'content-type': 'application/json' }
						})
				)
			);
			await client.signInEmail({ email: 'a@example.com', password: 'secret' });
			expect(client.user?.id).toBe('user-a');
			expect(client.initialized).toBe(true);
			expect(clearedCount).toBe(1);

			// signUpEmail while user-a was active: user-a -> user-b
			vi.stubGlobal(
				'fetch',
				vi.fn(
					async () =>
						new Response(JSON.stringify({ user: bob, session: makeSession(bob.id) }), {
							status: 200,
							headers: { 'content-type': 'application/json' }
						})
				)
			);
			await client.signUpEmail({ email: 'b@example.com', password: 'secret', name: 'Bob' });
			expect(client.user?.id).toBe('user-b');
			expect(clearedCount).toBe(2);

			// signOut: user-b -> null
			vi.stubGlobal(
				'fetch',
				vi.fn(
					async () =>
						new Response(JSON.stringify({ success: true }), {
							status: 200,
							headers: { 'content-type': 'application/json' }
						})
				)
			);
			await client.signOut();
			expect(client.user).toBeNull();
			expect(clearedCount).toBe(3);
		} finally {
			unsubscribe();
		}
	});

	it('fires onAuthStateAuthenticated on login/restore and onAuthStateSignedOut only on sign-out/expiry', async () => {
		const client = new AuthClient();
		const alice = makeUser('user-a', 'Alice');
		const bob = makeUser('user-b', 'Bob');
		const authedUsers: string[] = [];
		const signedOutUsers: string[] = [];

		const unsubAuth = onAuthStateAuthenticated((u) => authedUsers.push(u.id));
		const unsubSignOut = onAuthStateSignedOut((prevId) => signedOutUsers.push(prevId));

		try {
			// Initial cookie hydration via refreshSession
			await client.refreshSession(
				vi.fn(
					async () =>
						new Response(JSON.stringify({ user: alice, session: makeSession(alice.id) }), {
							status: 200,
							headers: { 'content-type': 'application/json' }
						})
				) as unknown as typeof fetch
			);
			expect(authedUsers).toEqual(['user-a']);
			expect(signedOutUsers).toEqual([]);

			// Repeat refresh for same user does not re-fire authenticated
			await client.refreshSession(
				vi.fn(
					async () =>
						new Response(JSON.stringify({ user: alice, session: makeSession(alice.id) }), {
							status: 200,
							headers: { 'content-type': 'application/json' }
						})
				) as unknown as typeof fetch
			);
			expect(authedUsers).toEqual(['user-a']);

			// Switching account via signInEmail fires authenticated for bob, NOT signed-out
			vi.stubGlobal(
				'fetch',
				vi.fn(
					async () =>
						new Response(JSON.stringify({ user: bob, session: makeSession(bob.id) }), {
							status: 200,
							headers: { 'content-type': 'application/json' }
						})
				)
			);
			await client.signInEmail({ email: 'b@example.com', password: 'secret' });
			expect(authedUsers).toEqual(['user-a', 'user-b']);
			expect(signedOutUsers).toEqual([]);

			// Explicit sign-out fires signed-out with bob's user ID
			vi.stubGlobal(
				'fetch',
				vi.fn(
					async () =>
						new Response(JSON.stringify({ success: true }), {
							status: 200,
							headers: { 'content-type': 'application/json' }
						})
				)
			);
			await client.signOut();
			expect(signedOutUsers).toEqual(['user-b']);
		} finally {
			unsubAuth();
			unsubSignOut();
		}
	});
});
