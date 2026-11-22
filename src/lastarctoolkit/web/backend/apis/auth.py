"""BetterAuth-compatible authentication API endpoints and dependencies."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from lastarctoolkit.database import get_session, init_db
from lastarctoolkit.database.models.web_models import AuthSession, User
from lastarctoolkit.database.query.auth import (
    DEFAULT_SESSION_TTL_DAYS,
    auth_session_to_dict,
    authenticate_user,
    create_auth_session,
    create_user_with_password,
    get_session_by_token,
    revoke_auth_session,
    user_to_dict,
)

SESSION_COOKIE_NAME = "better-auth.session_token"
SESSION_MAX_AGE_SECONDS = DEFAULT_SESSION_TTL_DAYS * 24 * 60 * 60

router = APIRouter(prefix="/v1/api/auth", tags=["auth"])
auth_router = router


def get_db_session() -> Iterator[Session]:
    """Yield a SQLAlchemy session for a FastAPI request."""

    init_db()
    with get_session() as session:
        yield session


DbSessionDep = Annotated[Session, Depends(get_db_session)]


def _extract_session_token(request: Request) -> str | None:
    auth_header = request.headers.get("authorization")
    if auth_header:
        parts = auth_header.strip().split(" ", 1)
        if len(parts) == 2 and parts[0].lower() == "bearer":
            token = parts[1].strip()
            if token:
                return token

    cookie_token = request.cookies.get(SESSION_COOKIE_NAME) or request.cookies.get(
        "session_token"
    )
    if cookie_token and cookie_token.strip():
        return cookie_token.strip()

    return None


def get_optional_session(
    request: Request,
    session: DbSessionDep,
) -> AuthSession | None:
    """Resolve the active :class:`AuthSession` from cookie or bearer token, if any."""

    token = _extract_session_token(request)
    if not token:
        return None
    auth_session = get_session_by_token(session, token)
    session.commit()
    return auth_session


OptionalSessionDep = Annotated[
    AuthSession | None, Depends(get_optional_session)
]


def get_optional_user(
    auth_session: OptionalSessionDep,
) -> User | None:
    """Resolve the authenticated :class:`User` if a valid session exists."""

    if auth_session is None:
        return None
    return auth_session.user


OptionalUserDep = Annotated[User | None, Depends(get_optional_user)]


def get_current_user(
    user: OptionalUserDep,
) -> User:
    """Require an authenticated :class:`User`, raising ``401`` when absent."""

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required.",
        )
    return user


CurrentUserDep = Annotated[User, Depends(get_current_user)]


def _set_session_cookie(
    response: Response,
    token: str,
    request: Request | None = None,
) -> None:
    is_https = request is not None and (
        request.url.scheme == "https"
        or request.headers.get("x-forwarded-proto", "").strip().lower()
        == "https"
    )
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_MAX_AGE_SECONDS,
        httponly=True,
        secure=is_https,
        samesite="lax",
        path="/",
    )


class SignUpEmailRequest(BaseModel):
    """Payload for ``POST /v1/api/auth/sign-up/email``."""

    email: str
    password: str
    name: str | None = None
    image: str | None = None


class SignInEmailRequest(BaseModel):
    """Payload for ``POST /v1/api/auth/sign-in/email``."""

    email: str
    password: str


@router.post("/sign-up/email", status_code=201)
def sign_up_email(
    payload: SignUpEmailRequest,
    request: Request,
    response: Response,
    session: DbSessionDep,
) -> dict[str, Any]:
    """Register a user with email & password and issue a session token."""

    try:
        user = create_user_with_password(
            session,
            email=payload.email,
            password=payload.password,
            name=payload.name,
            image=payload.image,
        )
        auth_session = create_auth_session(
            session,
            user,
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent"),
        )
        session.commit()
    except ValueError as exc:
        session.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    _set_session_cookie(response, auth_session.token, request)
    return {
        "user": user_to_dict(user),
        "session": auth_session_to_dict(auth_session),
        "token": auth_session.token,
    }


@router.post("/sign-in/email")
def sign_in_email(
    payload: SignInEmailRequest,
    request: Request,
    response: Response,
    session: DbSessionDep,
) -> dict[str, Any]:
    """Authenticate a user by email & password and issue a session token."""

    user = authenticate_user(session, payload.email, payload.password)
    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password.",
        )

    auth_session = create_auth_session(
        session,
        user,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    session.commit()

    _set_session_cookie(response, auth_session.token, request)
    return {
        "user": user_to_dict(user),
        "session": auth_session_to_dict(auth_session),
        "token": auth_session.token,
    }


@router.post("/sign-out")
def sign_out(
    request: Request,
    response: Response,
    session: DbSessionDep,
) -> dict[str, bool]:
    """Revoke the active session token and clear the session cookie."""

    token = _extract_session_token(request)
    if token:
        revoke_auth_session(session, token)
        session.commit()

    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return {"success": True}


@router.get("/get-session")
@router.get("/me")
def get_current_session(
    response: Response,
    auth_session: OptionalSessionDep,
) -> dict[str, Any]:
    """Return the active user and session, or ``null`` values when unauthenticated."""

    response.headers["Cache-Control"] = "no-store"
    if auth_session is None or auth_session.user is None:
        return {"user": None, "session": None}

    return {
        "user": user_to_dict(auth_session.user),
        "session": auth_session_to_dict(auth_session, include_token=False),
    }


__all__ = [
    "CurrentUserDep",
    "DbSessionDep",
    "OptionalSessionDep",
    "OptionalUserDep",
    "SESSION_COOKIE_NAME",
    "auth_router",
    "get_current_session",
    "get_current_user",
    "get_db_session",
    "get_optional_session",
    "get_optional_user",
    "router",
    "sign_in_email",
    "sign_out",
    "sign_up_email",
]
