# Auth

## Web Interface

- Provides email and password sign-up, sign-in, and sign-out via header controls and modal dialogs.
- Reactive Svelte 5 auth store tracks `user`, `session`, and loading state using session cookies (`better-auth.session_token`) or bearer tokens.
- Supports guest/unauthenticated browsing for the Compendium and local Encounter Builder.

### Frontend Source Files

- [`src/lastarctoolkit/web/frontend/src/lib/auth/client.svelte.ts`](../../src/lastarctoolkit/web/frontend/src/lib/auth/client.svelte.ts)
- [`src/lastarctoolkit/web/frontend/src/lib/auth/AuthSheet.svelte`](../../src/lastarctoolkit/web/frontend/src/lib/auth/AuthSheet.svelte)

## Backend Logic

- Uses stdlib `hashlib.scrypt` password hashing (`scrypt$<salt>$<hex>`) and cryptographically random session/verification tokens.
- Query helpers live in [`src/lastarctoolkit/database/query/auth.py`](../../src/lastarctoolkit/database/query/auth.py) (`create_user_with_password`, `authenticate_user`, `create_auth_session`, `get_session_by_token`, `revoke_auth_session`, `revoke_user_sessions`, `create_verification_token`, `consume_verification_token`, `user_to_dict`, `auth_session_to_dict`).

### API

[`src/lastarctoolkit/web/backend/apis/auth.py`](../../src/lastarctoolkit/web/backend/apis/auth.py) (prefix `/v1/api/auth`)

- `POST /v1/api/auth/sign-up/email` — Register user, create credential account & session, set session cookie.
- `POST /v1/api/auth/sign-in/email` — Authenticate credentials, create session, set session cookie.
- `POST /v1/api/auth/sign-out` — Revoke current session and clear cookie.
- `GET /v1/api/auth/get-session` (alias `/v1/api/auth/me`) — Return `{user, session}` or `null`.

## Database Dependencies

Authentication tables (`users`, `auth_sessions`, `auth_accounts`, `auth_verifications`) and query helpers are documented in the dedicated database docs:

- Schema: [Web Models — Auth](../database/web-models.md#auth)
- Queries: [Database Query Layer — Web Entity Queries](../database/queries.md#web-entity-queries)
