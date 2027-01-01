"""HTTP caching and weak ETag helpers for read-only Last Arc rulebook APIs."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
from importlib.metadata import PackageNotFoundError, version as package_version
import json
from threading import Lock
import time
from typing import Any, Literal
from weakref import WeakKeyDictionary

from fastapi import Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from lastarctoolkit.database.models.book_models.books import Book
from lastarctoolkit.shared.settings import settings
from lastarctoolkit.web.backend.apis.query_cache import (
    CachedHttpResponse,
    query_response_cache,
    serialize_json_bytes,
)


def _resolve_package_version() -> str:
    try:
        return package_version("lastarctoolkit")
    except PackageNotFoundError:
        return "dev"


CACHE_SCHEMA_VERSION = f"v4:{_resolve_package_version()}"

PUBLIC_COMPENDIUM_CACHE_CONTROL = "public, max-age=300, stale-while-revalidate=3600"
PUBLIC_SCHEMA_CACHE_CONTROL = "public, max-age=3600"
PRIVATE_NO_CACHE_CONTROL = "private, no-cache"
IMMUTABLE_ASSET_CACHE_CONTROL = "public, max-age=31536000, immutable"
STATIC_ASSET_CACHE_CONTROL = "public, max-age=3600"
NO_CACHE_CONTROL = "no-cache"

_FINGERPRINT_CACHE_LOCK = Lock()
_FINGERPRINT_CACHE: dict[int, tuple[float, str]] = {}
_FINGERPRINT_CACHE_MAX_ENGINES = 256

_ENGINE_KEY_LOCK = Lock()
_ENGINE_KEYS: WeakKeyDictionary[Any, int] = WeakKeyDictionary()
_NEXT_ENGINE_KEY = 1


def get_engine_cache_key(session: Session) -> int:
    """Return a monotonic cache-isolation key scoped to the active SQLAlchemy engine.

    Unwraps ``Connection`` binds to their parent ``Engine`` and uses a
    ``WeakKeyDictionary`` so garbage-collected engines can never collide via
    Python ``id()`` reuse.
    """

    global _NEXT_ENGINE_KEY
    bind = session.get_bind()
    engine = getattr(bind, "engine", bind)
    with _ENGINE_KEY_LOCK:
        try:
            existing = _ENGINE_KEYS.get(engine)
            if existing is not None:
                return existing
            token = _NEXT_ENGINE_KEY
            _NEXT_ENGINE_KEY += 1
            _ENGINE_KEYS[engine] = token
            return token
        except TypeError:
            return id(engine)


def clear_catalog_fingerprint_cache() -> None:
    """Clear all cached per-engine catalog fingerprints."""

    with _FINGERPRINT_CACHE_LOCK:
        _FINGERPRINT_CACHE.clear()


def invalidate_catalog_caches(*, clear_remote: bool = True) -> None:
    """Invalidate backend rulebook/catalog caches.

    Clears:
    1. Per-engine catalog fingerprint cache
    2. W-TinyLFU HTTP query response cache (or Redis epoch when ``clear_remote`` is True)
    3. Character builder options cache
    """

    clear_catalog_fingerprint_cache()
    if clear_remote or not getattr(query_response_cache, "is_shared", False):
        query_response_cache.clear()
    from lastarctoolkit.database.query.character import (
        clear_character_builder_options_cache,
    )

    clear_character_builder_options_cache()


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
    """Return a deterministic version token representing all imported rulebooks.

    Cached per SQLAlchemy bind for ``settings.lastarc_fingerprint_cache_ttl_seconds``
    so hot query-cache hits avoid hitting the ``books`` table on every request.
    """

    ttl = settings.lastarc_fingerprint_cache_ttl_seconds
    engine_key = get_engine_cache_key(session)
    now = time.monotonic()

    if ttl > 0:
        with _FINGERPRINT_CACHE_LOCK:
            cached = _FINGERPRINT_CACHE.get(engine_key)
            if cached is not None and now < cached[0]:
                return cached[1]

    rows = session.execute(
        select(Book.uuid, Book.last_updated, Book.name).order_by(Book.uuid)
    ).all()
    if not rows:
        fingerprint = "empty"
    else:
        parts = [
            f"{row.uuid}:{_format_utc_timestamp(row.last_updated)}:{row.name}"
            for row in rows
        ]
        fingerprint = hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:16]

    if ttl > 0:
        expires_at = time.monotonic() + ttl
        with _FINGERPRINT_CACHE_LOCK:
            if len(_FINGERPRINT_CACHE) >= _FINGERPRINT_CACHE_MAX_ENGINES:
                expired_keys = [
                    k for k, (exp, _) in _FINGERPRINT_CACHE.items() if now >= exp
                ]
                for k in expired_keys:
                    _FINGERPRINT_CACHE.pop(k, None)
                if len(_FINGERPRINT_CACHE) >= _FINGERPRINT_CACHE_MAX_ENGINES:
                    _FINGERPRINT_CACHE.clear()
            _FINGERPRINT_CACHE[engine_key] = (expires_at, fingerprint)

    return fingerprint


def _serialize_canonical_params(canonical_params: Any) -> str:
    return json.dumps(
        canonical_params,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )


def build_weak_etag(
    catalog_fingerprint: str,
    scope: str,
    canonical_params: Any = None,
    *,
    schema_version: str | None = None,
) -> str:
    """Build a weak ETag scoped to the cache schema version, catalog state, and request parameters."""

    version_token = CACHE_SCHEMA_VERSION if schema_version is None else schema_version
    serialized = _serialize_canonical_params(canonical_params)
    digest = hashlib.sha256(
        f"{version_token}|{catalog_fingerprint}|{scope}|{serialized}".encode("utf-8")
    ).hexdigest()[:16]
    return f'W/"{digest}"'


def build_query_cache_key(
    engine_key: int | str,
    catalog_fingerprint: str,
    scope: str,
    canonical_params: Any = None,
    *,
    schema_version: str | None = None,
) -> str:
    """Build a deterministic cache key scoped to engine, schema version, catalog state, route, and params.

    When backed by a shared/distributed cache (e.g. Redis), the per-process ``engine_key``
    is replaced with ``"shared"`` so multiple workers hash identical queries to the same key.
    """

    version_token = CACHE_SCHEMA_VERSION if schema_version is None else schema_version
    serialized = _serialize_canonical_params(canonical_params)
    engine_scope = (
        "shared"
        if getattr(query_response_cache, "is_shared", False)
        else str(engine_key)
    )
    return f"{engine_scope}|{version_token}|{catalog_fingerprint}|{scope}|{serialized}"


def is_request_debug(request: Request) -> bool:
    """Return True when the FastAPI app serving *request* is running in debug mode."""

    return bool(getattr(request.app, "debug", False))


def make_cached_json_response(
    entry: CachedHttpResponse,
    *,
    debug: bool = False,
    cache_status: Literal["HIT", "MISS"] | None = None,
    private: bool = False,
) -> Response:
    """Build a FastAPI ``Response`` directly from pre-serialized immutable JSON bytes."""

    resp = Response(
        content=entry.body,
        status_code=200,
        media_type=entry.media_type,
    )
    if private:
        set_private_no_cache(resp)
    else:
        set_public_cache_headers(
            resp,
            etag=entry.etag,
            cache_control=entry.cache_control,
        )
    if debug and cache_status is not None:
        resp.headers["X-Query-Cache"] = cache_status
    return resp


def store_and_build_json_response(
    cache_key: str,
    payload: Any,
    *,
    etag: str,
    cache_control: str = PUBLIC_COMPENDIUM_CACHE_CONTROL,
    debug: bool = False,
    private: bool = False,
) -> Response:
    """Pre-serialize *payload*, admit it into the W-TinyLFU query cache, and return the HTTP response."""

    entry = CachedHttpResponse(
        body=serialize_json_bytes(payload),
        etag=etag,
        cache_control=cache_control,
    )
    query_response_cache.put(cache_key, entry)
    return make_cached_json_response(
        entry,
        debug=debug,
        cache_status="MISS",
        private=private,
    )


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
    "build_query_cache_key",
    "build_weak_etag",
    "check_not_modified",
    "clear_catalog_fingerprint_cache",
    "etag_matches",
    "get_catalog_fingerprint",
    "get_engine_cache_key",
    "invalidate_catalog_caches",
    "is_request_debug",
    "make_cached_json_response",
    "set_private_no_cache",
    "set_public_cache_headers",
    "store_and_build_json_response",
]
