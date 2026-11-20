# Auth

## Web Interface

- Provides email and password sign-up, sign-in, and sign-out via header controls and modal dialogs.
- Reactive Svelte 5 auth store (`#lib/auth/client.svelte.ts`) tracks `user`, `session`, and loading state using session cookies (`better-auth.session_token`) or bearer tokens.
- Supports guest/unauthenticated browsing for the Compendium and local Encounter Builder.

## Backend Logic

- Uses stdlib `hashlib.scrypt` password hashing (`scrypt$<salt>$<hex>`) and cryptographically random session/verification tokens.
- Query helpers live in `src/lastarctoolkit/database/query/auth.py` (`create_user_with_password`, `authenticate_user`, `create_auth_session`, `get_session_by_token`, `revoke_auth_session`, `revoke_user_sessions`, `create_verification_token`, `consume_verification_token`, `user_to_dict`, `auth_session_to_dict`).

### API

`src/lastarctoolkit/web/backend/apis/auth.py` (prefix `/v1/api/auth`)

- `POST /v1/api/auth/sign-up/email` — Register user, create credential account & session, set session cookie.
- `POST /v1/api/auth/sign-in/email` — Authenticate credentials, create session, set session cookie.
- `POST /v1/api/auth/sign-out` — Revoke current session and clear cookie.
- `GET /v1/api/auth/get-session` (alias `/v1/api/auth/me`) — Return `{user, session}` or `null`.

### Models

`src/lastarctoolkit/database/models/web_models/auth.py`

- **`User` (`users`)**: `id (UUID PK)`, `name`, `email (unique)`, `email_verified`, `image`, `created_at`, `updated_at`.
- **`AuthSession` (`auth_sessions`)**: `id (UUID PK)`, `user_id (FK -> users.id)`, `token (unique)`, `expires_at`, `ip_address`, `user_agent`, `created_at`, `updated_at`.
- **`AuthAccount` (`auth_accounts`)**: `id (UUID PK)`, `user_id (FK -> users.id)`, `account_id`, `provider_id`, `password`, OAuth token fields, `created_at`, `updated_at`.
- **`AuthVerification` (`auth_verifications`)**: `id (UUID PK)`, `identifier`, `value`, `expires_at`, `created_at`, `updated_at`.
