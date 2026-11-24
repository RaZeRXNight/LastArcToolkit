"""Database query helpers for BetterAuth-compatible authentication."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from lastarctoolkit.database.models.web_models import (
    AuthAccount,
    AuthSession,
    AuthVerification,
    User,
)
from lastarctoolkit.shared.encounter_logic import resolve_uuid as _resolve_uuid

DEFAULT_SESSION_TTL_DAYS = 7
DEFAULT_VERIFICATION_TTL_HOURS = 1
_SCRYPT_N = 16384
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 64


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def hash_password(password: str) -> str:
    """Hash *password* using stdlib ``hashlib.scrypt`` with embedded cost parameters."""

    if not password:
        raise ValueError("Password must not be empty.")
    salt = secrets.token_hex(16)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt.encode("utf-8"),
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_SCRYPT_DKLEN,
    )
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${salt}${derived.hex()}"


_DUMMY_PASSWORD_HASH = hash_password("lastarc-dummy-timing-password")


def verify_password(password: str, stored_hash: str | None) -> bool:
    """Verify *password* against a ``scrypt$<n>$<r>$<p>$<salt>$<hex>`` or legacy ``scrypt$<salt>$<hex>`` hash."""

    if not password or not stored_hash:
        return False
    parts = stored_hash.split("$")
    if parts[0] != "scrypt":
        return False

    if len(parts) == 6:
        try:
            n = int(parts[1])
            r = int(parts[2])
            p = int(parts[3])
        except ValueError:
            return False
        salt, expected_hex = parts[4], parts[5]
    elif len(parts) == 3:
        n, r, p = _SCRYPT_N, _SCRYPT_R, _SCRYPT_P
        salt, expected_hex = parts[1], parts[2]
    else:
        return False

    if not salt or not expected_hex or len(expected_hex) % 2 != 0:
        return False
    dklen = len(expected_hex) // 2
    try:
        derived = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt.encode("utf-8"),
            n=n,
            r=r,
            p=p,
            dklen=dklen,
        )
    except ValueError:
        return False
    return hmac.compare_digest(derived.hex(), expected_hex)


def get_user_by_id(session: Session, user_id: UUID | str) -> User | None:
    """Return the :class:`User` with primary key *user_id*, or ``None``."""

    try:
        resolved_id = _resolve_uuid(user_id)
    except ValueError:
        return None
    return session.get(User, resolved_id)


def get_user_by_email(session: Session, email: str) -> User | None:
    """Return the :class:`User` matching *email* (case-insensitive), or ``None``."""

    normalized = email.strip().lower()
    if not normalized:
        return None
    return session.scalar(
        select(User).where(func.lower(User.email) == normalized)
    )


def create_user_with_password(
    session: Session,
    *,
    email: str,
    password: str,
    name: str | None = None,
    image: str | None = None,
    email_verified: bool = False,
) -> User:
    """Create a :class:`User` and a credential :class:`AuthAccount`."""

    normalized_email = email.strip().lower()
    if not normalized_email or "@" not in normalized_email:
        raise ValueError("A valid email address is required.")
    if not password or len(password) < 6:
        raise ValueError("Password must be at least 6 characters long.")

    existing = get_user_by_email(session, normalized_email)
    if existing is not None:
        raise ValueError(f"A user with email '{normalized_email}' already exists.")

    resolved_name = (name or "").strip()
    if not resolved_name:
        resolved_name = normalized_email.split("@", 1)[0]

    user = User(
        name=resolved_name,
        email=normalized_email,
        email_verified=bool(email_verified),
        image=image.strip() if isinstance(image, str) and image.strip() else None,
    )
    account = AuthAccount(
        user=user,
        account_id=normalized_email,
        provider_id="credential",
        password=hash_password(password),
    )
    try:
        with session.begin_nested():
            session.add_all([user, account])
            session.flush()
    except IntegrityError as exc:
        raise ValueError(
            f"A user with email '{normalized_email}' already exists."
        ) from exc
    return user


def authenticate_user(
    session: Session,
    email: str,
    password: str,
) -> User | None:
    """Authenticate a user by *email* and *password*, returning :class:`User` or ``None``."""

    user = get_user_by_email(session, email)
    if user is None:
        verify_password(password or "dummy", _DUMMY_PASSWORD_HASH)
        return None

    account = session.scalar(
        select(AuthAccount).where(
            AuthAccount.user_id == user.id,
            AuthAccount.provider_id == "credential",
        )
    )
    if account is None or not account.password:
        verify_password(password or "dummy", _DUMMY_PASSWORD_HASH)
        return None

    if not verify_password(password, account.password):
        return None

    return user


def create_auth_session(
    session: Session,
    user: User | UUID | str,
    *,
    expires_delta: timedelta | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    token: str | None = None,
) -> AuthSession:
    """Create and persist a new :class:`AuthSession` for *user*."""

    user_id = user.id if isinstance(user, User) else _resolve_uuid(user)
    resolved_token = (
        token.strip() if token and token.strip() else secrets.token_urlsafe(32)
    )
    delta = (
        expires_delta
        if expires_delta is not None
        else timedelta(days=DEFAULT_SESSION_TTL_DAYS)
    )
    expires_at = datetime.now(UTC) + delta

    auth_session = AuthSession(
        user_id=user_id,
        token=resolved_token,
        expires_at=expires_at,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    session.add(auth_session)
    session.flush()
    return auth_session


def get_session_by_token(
    session: Session,
    token: str | None,
    *,
    prune_expired: bool = True,
) -> AuthSession | None:
    """Return an active (non-expired) :class:`AuthSession` for *token*, or ``None``.

    Pass ``prune_expired=False`` for strictly read-only lookups (e.g. HTTP auth
    dependencies), and use :func:`prune_expired_sessions` for periodic cleanup.
    """

    if not token or not token.strip():
        return None

    auth_session = session.scalar(
        select(AuthSession).where(AuthSession.token == token.strip())
    )
    if auth_session is None:
        return None

    now = datetime.now(UTC)
    if _ensure_utc(auth_session.expires_at) <= now:
        if prune_expired:
            session.delete(auth_session)
            session.flush()
        return None

    return auth_session


def prune_expired_sessions(
    session: Session,
    *,
    now: datetime | None = None,
) -> int:
    """Delete all expired :class:`AuthSession` records and return the count removed."""

    cutoff = _ensure_utc(now) if now is not None else datetime.now(UTC)
    result = session.execute(
        delete(AuthSession).where(AuthSession.expires_at <= cutoff)
    )
    session.flush()
    return int(result.rowcount or 0)


def revoke_auth_session(session: Session, token: str | None) -> bool:
    """Delete the :class:`AuthSession` matching *token*. Return ``True`` if deleted."""

    if not token or not token.strip():
        return False

    auth_session = session.scalar(
        select(AuthSession).where(AuthSession.token == token.strip())
    )
    if auth_session is None:
        return False

    session.delete(auth_session)
    session.flush()
    return True


def revoke_user_sessions(session: Session, user_id: UUID | str) -> int:
    """Revoke all :class:`AuthSession` records for *user_id* and return the count removed."""

    resolved_id = _resolve_uuid(user_id)
    result = session.execute(
        delete(AuthSession).where(AuthSession.user_id == resolved_id)
    )
    session.flush()
    return int(result.rowcount or 0)


def create_verification_token(
    session: Session,
    identifier: str,
    value: str | None = None,
    *,
    expires_delta: timedelta | None = None,
) -> AuthVerification:
    """Create an :class:`AuthVerification` record for *identifier*."""

    clean_identifier = identifier.strip()
    if not clean_identifier:
        raise ValueError("Verification identifier must not be empty.")

    resolved_value = (
        value.strip() if value and value.strip() else secrets.token_urlsafe(24)
    )
    delta = (
        expires_delta
        if expires_delta is not None
        else timedelta(hours=DEFAULT_VERIFICATION_TTL_HOURS)
    )
    verification = AuthVerification(
        identifier=clean_identifier,
        value=resolved_value,
        expires_at=datetime.now(UTC) + delta,
    )
    session.add(verification)
    session.flush()
    return verification


def consume_verification_token(
    session: Session,
    identifier: str,
    value: str,
) -> bool:
    """Atomically validate and consume an :class:`AuthVerification` record."""

    clean_identifier = identifier.strip()
    clean_value = value.strip()
    if not clean_identifier or not clean_value:
        return False

    now = datetime.now(UTC)
    valid_result = session.execute(
        delete(AuthVerification).where(
            AuthVerification.identifier == clean_identifier,
            AuthVerification.value == clean_value,
            AuthVerification.expires_at > now,
        )
    )
    if int(valid_result.rowcount or 0) > 0:
        session.flush()
        return True

    # Clean up any matching expired verification record without treating it as valid.
    session.execute(
        delete(AuthVerification).where(
            AuthVerification.identifier == clean_identifier,
            AuthVerification.value == clean_value,
        )
    )
    session.flush()
    return False


def user_to_dict(user: User) -> dict[str, Any]:
    """Serialize a :class:`User` model into a BetterAuth-compatible dictionary."""

    return {
        "id": str(user.id),
        "name": user.name,
        "email": user.email,
        "email_verified": bool(user.email_verified),
        "image": user.image,
        "created_at": user.created_at.isoformat() if user.created_at else None,
        "updated_at": user.updated_at.isoformat() if user.updated_at else None,
    }


def auth_session_to_dict(
    auth_session: AuthSession,
    *,
    include_user: bool = False,
    include_token: bool = True,
) -> dict[str, Any]:
    """Serialize an :class:`AuthSession` model into a dictionary."""

    payload: dict[str, Any] = {
        "id": str(auth_session.id),
        "user_id": str(auth_session.user_id),
        "expires_at": (
            auth_session.expires_at.isoformat()
            if auth_session.expires_at
            else None
        ),
        "ip_address": auth_session.ip_address,
        "user_agent": auth_session.user_agent,
        "created_at": (
            auth_session.created_at.isoformat()
            if auth_session.created_at
            else None
        ),
        "updated_at": (
            auth_session.updated_at.isoformat()
            if auth_session.updated_at
            else None
        ),
    }
    if include_token:
        payload["token"] = auth_session.token
    if include_user and auth_session.user is not None:
        payload["user"] = user_to_dict(auth_session.user)
    return payload


__all__ = [
    "DEFAULT_SESSION_TTL_DAYS",
    "DEFAULT_VERIFICATION_TTL_HOURS",
    "auth_session_to_dict",
    "authenticate_user",
    "consume_verification_token",
    "create_auth_session",
    "create_user_with_password",
    "create_verification_token",
    "get_session_by_token",
    "get_user_by_email",
    "get_user_by_id",
    "hash_password",
    "prune_expired_sessions",
    "revoke_auth_session",
    "revoke_user_sessions",
    "user_to_dict",
    "verify_password",
]
