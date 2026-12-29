"""HTTP caching and weak ETag helpers for read-only Last Arc rulebook APIs."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
from importlib.metadata import PackageNotFoundError, version as package_version
import json
from typing import Any

from fastapi import Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from lastarctoolkit.database.models.book_models.books import Book


def _resolve_package_version() -> str:
    try:
        return package_version("lastarctoolkit")
    except PackageNotFoundError:
        return "dev"


CACHE_SCHEMA_VERSION = f"v1:{_resolve_package_version()}"

PUBLIC_COMPENDIUM_CACHE_CONTROL = "public, max-age=300, stale-while-revalidate=3600"
PUBLIC_SCHEMA_CACHE_CONTROL = "public, max-age=3600"
PRIVATE_NO_CACHE_CONTROL = "private, no-cache"
IMMUTABLE_ASSET_CACHE_CONTROL = "public, max-age=31536000, immutable"
STATIC_ASSET_CACHE_CONTROL = "public, max-age=3600"
NO_CACHE_CONTROL = "no-cache"


def _format_utc_timestamp(value: datetime | None) -> str:
    if value is None:
        return ""
    utc_value = (
        value.replace(tzinfo=timezone.utc)
        if value.tzinfo is None
        else value.astimezone(timezone.utc)
    )
    return utc_value.isoformat()


def get_catalog_fingerprint(session: Session) -> str:
    """Return a deterministic version token representing all imported rulebooks."""

    rows = session.execute(
        select(Book.uuid, Book.last_updated, Book.name).order_by(Book.uuid)
    ).all()
    if not rows:
        return "empty"
    parts = [
        f"{row.uuid}:{_format_utc_timestamp(row.last_updated)}:{row.name}"
        for row in rows
    ]
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:16]


def build_weak_etag(
    catalog_fingerprint: str,
    scope: str,
    canonical_params: Any = None,
    *,
    schema_version: str | None = None,
) -> str:
    """Build a weak ETag scoped to the cache schema version, catalog state, and request parameters."""

    version_token = CACHE_SCHEMA_VERSION if schema_version is None else schema_version
    serialized = json.dumps(
        canonical_params,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    digest = hashlib.sha256(
        f"{version_token}|{catalog_fingerprint}|{scope}|{serialized}".encode("utf-8")
    ).hexdigest()[:16]
    return f'W/"{digest}"'


def _strip_weak_prefix(tag: str) -> str:
    cleaned = tag.strip()
    if cleaned.startswith(("W/", "w/")):
        return cleaned[2:].strip()
    return cleaned


def etag_matches(if_none_match: str | None, etag: str) -> bool:
    """Return True if ``If-None-Match`` contains a tag matching ``etag`` (weak comparison).

    Wildcard ``*`` is intentionally ignored so conditional requests cannot bypass
    parameter validation or 404 checks on invalid/missing resources.
    """

    if not if_none_match:
        return False
    target = _strip_weak_prefix(etag)
    for candidate in if_none_match.split(","):
        cleaned = candidate.strip()
        if not cleaned or cleaned == "*":
            continue
        if _strip_weak_prefix(cleaned) == target:
            return True
    return False


def check_not_modified(
    request: Request,
    *,
    etag: str,
    cache_control: str = PUBLIC_COMPENDIUM_CACHE_CONTROL,
) -> Response | None:
    """Return ``304 Not Modified`` when ``If-None-Match`` matches ``etag``."""

    if etag_matches(request.headers.get("if-none-match"), etag):
        return Response(
            status_code=304,
            headers={
                "ETag": etag,
                "Cache-Control": cache_control,
            },
        )
    return None


def set_public_cache_headers(
    response: Response,
    *,
    etag: str,
    cache_control: str = PUBLIC_COMPENDIUM_CACHE_CONTROL,
) -> None:
    """Set ``ETag`` and public ``Cache-Control`` headers on a successful response."""

    response.headers["ETag"] = etag
    response.headers["Cache-Control"] = cache_control


def set_private_no_cache(response: Response) -> None:
    """Mark a response as private/user-scoped so shared caches never store it."""

    response.headers["Cache-Control"] = PRIVATE_NO_CACHE_CONTROL
    response.headers["Vary"] = "Cookie, Authorization"


__all__ = [
    "CACHE_SCHEMA_VERSION",
    "IMMUTABLE_ASSET_CACHE_CONTROL",
    "NO_CACHE_CONTROL",
    "PRIVATE_NO_CACHE_CONTROL",
    "PUBLIC_COMPENDIUM_CACHE_CONTROL",
    "PUBLIC_SCHEMA_CACHE_CONTROL",
    "STATIC_ASSET_CACHE_CONTROL",
    "build_weak_etag",
    "check_not_modified",
    "etag_matches",
    "get_catalog_fingerprint",
    "set_private_no_cache",
    "set_public_cache_headers",
]
