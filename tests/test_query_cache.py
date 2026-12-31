"""Unit and FastAPI integration tests for Phase 4 W-TinyLFU backend query caching."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

import lastarctoolkit.database as db_module
from lastarctoolkit.database import (
    configure_database,
    init_db,
    populate_database,
    reset_database,
)
from lastarctoolkit.shared.settings import Settings
from lastarctoolkit.web.backend.apis import caching
from lastarctoolkit.web.backend.apis.query_cache import (
    CachedHttpResponse,
    WTinyLFUCache,
    get_cache_stats,
    query_response_cache,
    serialize_json_bytes,
)
from lastarctoolkit.web.backend.app import create_app


def _make_cached_resp(tag: str, *, payload_size: int = 16) -> CachedHttpResponse:
    body = serialize_json_bytes({"tag": tag, "pad": "x" * payload_size})
    return CachedHttpResponse(
        body=body,
        etag=f'W/"{tag}"',
        cache_control=caching.PUBLIC_COMPENDIUM_CACHE_CONTROL,
    )


def _seed_compendium_db() -> Any:
    configure_database("sqlite://")
    init_db()
    return populate_database(
        {
            "monsters": [
                {
                    "name": "Goblin Scout",
                    "header": {
                        "cr": "1/2",
                        "size": "Small",
                        "type": "humanoid",
                        "alignment": "chaotic evil",
                        "level": "1",
                        "description": "Sneaky cave dweller.",
                    },
                },
                {
                    "name": "Bomb",
                    "header": {
                        "cr": "2",
                        "size": "Small",
                        "type": "elemental",
                        "alignment": "neutral",
                        "level": "2",
                        "description": "Floating sphere of fire.",
                    },
                },
            ],
            "races": [
                {"name": "Hume", "metadata": {}, "traits": []},
            ],
            "magick": {
                "schools": [
                    {
                        "name": "Black",
                        "description": "Destructive elemental spells.",
                    }
                ],
                "spells": [
                    {
                        "name": "Fire",
                        "school": "Black",
                        "mp_cost": 4,
                        "time": "Primary Action",
                        "target": "One creature within 6 squares",
                        "description": "Deals 1d6+Int fire damage.",
                    }
                ],
                "high_arcana": [
                    {
                        "name": "Distant Spell",
                        "description": "Double the spell's range.",
                    }
                ],
            },
        },
        source_name="Core Rulebook",
    )


# ---------------------------------------------------------------------------
# Unit tests: W-TinyLFU algorithm, dual bounds, TTL, aging, concurrency
# ---------------------------------------------------------------------------


def test_wtinylfu_hot_keys_survive_one_hit_wonder_scan() -> None:
    """Popular keys promoted into Main SLRU must resist eviction by one-off scan queries."""

    cache = WTinyLFUCache(max_entries=10, max_bytes=1024 * 1024, ttl_seconds=300.0)

    # Warm 5 hot keys so they enter Main and promote to Protected with high frequency.
    hot_keys = [f"hot:{i}" for i in range(5)]
    for key in hot_keys:
        assert cache.put(key, _make_cached_resp(key))
    # Push hot keys out of the 1-slot window into probation, then access repeatedly.
    assert cache.put("filler:0", _make_cached_resp("filler:0"))
    for _ in range(6):
        for key in hot_keys:
            assert cache.get(key) is not None

    # Flood with 120 one-hit-wonder queries (simulating HTTP get-miss -> put).
    for idx in range(120):
        cold_key = f"cold:{idx}"
        assert cache.get(cold_key) is None
        cache.put(cold_key, _make_cached_resp(cold_key))

    stats = cache.get_stats()
    assert stats["entry_count"] <= 10
    assert stats["rejections"] > 0

    # Every hot key must still be resident and hit immediately.
    for key in hot_keys:
        hit = cache.get(key)
        assert hit is not None
        assert hit.etag == f'W/"{key}"'


def test_wtinylfu_probation_promotion_and_protected_demotion() -> None:
    """Hits in probation promote to protected; protected overflow demotes LRU back to probation."""

    # max_entries=5 -> window=1, main=4 (protected=3, probation=1)
    cache = WTinyLFUCache(max_entries=5, max_bytes=1024 * 1024, ttl_seconds=300.0)

    for idx in range(5):
        cache.put(f"k{idx}", _make_cached_resp(f"k{idx}"))

    stats_before = cache.get_stats()
    assert stats_before["window_count"] == 1
    assert stats_before["probation_count"] == 4
    assert stats_before["protected_count"] == 0

    # Hit k0, k1, k2 -> each promotes into protected (cap=3).
    for idx in range(3):
        assert cache.get(f"k{idx}") is not None
    stats_mid = cache.get_stats()
    assert stats_mid["protected_count"] == 3
    assert stats_mid["probation_count"] == 1

    # Hit k3 (in probation) -> promotes to protected, demoting k0 (LRU) back to probation.
    assert cache.get("k3") is not None
    stats_after = cache.get_stats()
    assert stats_after["protected_count"] == 3
    assert stats_after["probation_count"] == 1
    assert stats_after["entry_count"] == 5
    # Demoted k0 is still present in cache.
    assert cache.get("k0") is not None


def test_wtinylfu_frequency_aging_allows_newly_popular_keys_to_replace_stale_hot_keys() -> None:
    """Periodic Count-Min Sketch halving must age out old hot keys so new hot keys win admission."""

    # max_entries=4 -> window=1, main=3, reset_threshold=80
    cache = WTinyLFUCache(max_entries=4, max_bytes=1024 * 1024, ttl_seconds=300.0)

    old_keys = ["old:0", "old:1", "old:2", "old:3"]
    for key in old_keys:
        cache.put(key, _make_cached_resp(key))
    # Saturate frequency of old keys.
    for _ in range(15):
        for key in old_keys:
            cache.get(key)

    # Now old keys go completely cold while new keys become popular across aging windows.
    new_keys = ["new:0", "new:1", "new:2"]
    for _ in range(45):
        for key in new_keys:
            if cache.get(key) is None:
                cache.put(key, _make_cached_resp(key))

    stats = cache.get_stats()
    assert stats["sketch_resets"] >= 1
    for key in new_keys:
        assert cache.get(key) is not None


def test_wtinylfu_enforces_max_bytes_and_rejects_oversized_payloads() -> None:
    """Entries larger than max_bytes are rejected; byte budget evicts lower-value items."""

    small_entry = _make_cached_resp("small", payload_size=32)
    entry_size = small_entry.byte_size
    max_bytes = entry_size * 3 + 16
    cache = WTinyLFUCache(max_entries=50, max_bytes=max_bytes, ttl_seconds=300.0)

    # Oversized single entry must be rejected without mutating cache.
    huge_entry = _make_cached_resp("huge", payload_size=max_bytes + 100)
    assert cache.put("huge", huge_entry) is False
    assert cache.get_stats()["rejections"] == 1
    assert cache.get_stats()["entry_count"] == 0

    # Insert 10 small entries -> byte_size must never exceed max_bytes.
    for idx in range(10):
        assert cache.put(f"item:{idx}", _make_cached_resp(f"item:{idx}", payload_size=32))
        assert cache.get_stats()["byte_size"] <= max_bytes

    stats = cache.get_stats()
    assert stats["byte_size"] <= max_bytes
    assert stats["entry_count"] <= 3
    assert stats["evictions"] > 0


def test_wtinylfu_ttl_expiration_with_injectable_clock() -> None:
    """Entries expire cleanly after ttl_seconds and reclaim byte accounting."""

    now = [100.0]
    cache = WTinyLFUCache(
        max_entries=16,
        max_bytes=1024 * 1024,
        ttl_seconds=30.0,
        clock=lambda: now[0],
    )

    assert cache.put("k1", _make_cached_resp("k1"))
    assert cache.get("k1") is not None

    now[0] += 29.9
    assert cache.get("k1") is not None

    now[0] += 0.2
    assert cache.get("k1") is None
    stats = cache.get_stats()
    assert stats["entry_count"] == 0
    assert stats["byte_size"] == 0


def test_wtinylfu_disabled_mode_is_noop() -> None:
    cache = WTinyLFUCache(
        max_entries=16,
        max_bytes=64 * 1024,
        ttl_seconds=60.0,
        enabled=False,
    )
    assert cache.put("k1", _make_cached_resp("k1")) is False
    assert cache.get("k1") is None
    assert cache.get_stats()["entry_count"] == 0


def test_wtinylfu_thread_safety_under_concurrent_access() -> None:
    """Concurrent reads, writes, and stats snapshots preserve all invariants."""

    cache = WTinyLFUCache(max_entries=24, max_bytes=32 * 1024, ttl_seconds=60.0)

    def _worker(worker_id: int) -> None:
        for i in range(150):
            # Mix shared hot keys and thread-local cold keys.
            key = f"hot:{i % 8}" if i % 3 != 0 else f"w{worker_id}:{i}"
            if cache.get(key) is None:
                cache.put(key, _make_cached_resp(key, payload_size=64))
            if i % 50 == 0:
                _ = cache.get_stats()

    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(_worker, wid) for wid in range(8)]
        for fut in futures:
            fut.result()

    stats = cache.get_stats()
    assert 0 <= stats["entry_count"] <= 24
    assert 0 <= stats["byte_size"] <= 32 * 1024
    assert stats["hits"] > 0


def test_query_cache_settings_validation() -> None:
    with pytest.raises(ValueError):
        Settings(lastarc_query_cache_max_entries=0)
    with pytest.raises(ValueError):
        Settings(lastarc_query_cache_max_bytes=512)
    with pytest.raises(ValueError):
        Settings(lastarc_query_cache_ttl_seconds=-1.0)
    with pytest.raises(ValueError):
        Settings(lastarc_fingerprint_cache_ttl_seconds=-0.5)


# ---------------------------------------------------------------------------
# FastAPI integration tests: hits, 0-SQL bypass, ETag/304, invalidation, auth
# ---------------------------------------------------------------------------


def test_api_endpoints_cache_hits_zero_sql_and_debug_header() -> None:
    """Wired read-only endpoints serve cached bytes with 0 SQL queries and debug X-Query-Cache header."""

    _seed_compendium_db()
    query_response_cache.reset_stats()

    debug_client = TestClient(create_app(debug=True))
    prod_client = TestClient(create_app(debug=False))

    sql_queries: list[str] = []

    def _count_sql(_conn: Any, _cursor: Any, statement: str, *_args: Any) -> None:
        sql_queries.append(statement)

    event.listen(db_module.engine, "before_cursor_execute", _count_sql)
    try:
        # 1. /v1/api/query/schema
        s1 = debug_client.get("/v1/api/query/schema")
        assert s1.status_code == 200
        assert s1.headers.get("x-query-cache") == "MISS"
        s2 = debug_client.get("/v1/api/query/schema")
        assert s2.status_code == 200
        assert s2.headers.get("x-query-cache") == "HIT"
        assert s2.content == s1.content
        assert s2.headers["etag"] == s1.headers["etag"]

        # 2. /v1/api/query (default pagination canonicalizes with limit=10&offset=0)
        sql_queries.clear()
        q1 = debug_client.get(
            "/v1/api/query", params={"type": "monsters", "sort_by": "name"}
        )
        assert q1.status_code == 200
        assert q1.headers.get("x-query-cache") == "MISS"
        assert len(sql_queries) > 0

        sql_queries.clear()
        q2 = debug_client.get(
            "/v1/api/query",
            params={
                "type": "monsters",
                "sort_by": "name",
                "limit": "10",
                "offset": "0",
            },
        )
        assert q2.status_code == 200
        assert q2.headers.get("x-query-cache") == "HIT"
        assert q2.content == q1.content
        assert q2.headers["etag"] == q1.headers["etag"]
        assert len(sql_queries) == 0  # Zero DB queries on cache hit!

        # 304 Not Modified still works cleanly with cached ETag
        q304 = debug_client.get(
            "/v1/api/query",
            params={"type": "monsters", "sort_by": "name"},
            headers={"If-None-Match": q1.headers["etag"]},
        )
        assert q304.status_code == 304
        assert len(sql_queries) == 0

        # Non-debug app omits X-Query-Cache header while still hitting the cache with 0 SQL
        q_prod = prod_client.get(
            "/v1/api/query", params={"type": "monsters", "sort_by": "name"}
        )
        assert q_prod.status_code == 200
        assert "x-query-cache" not in q_prod.headers
        assert q_prod.content == q1.content
        assert len(sql_queries) == 0

        # 3. /v1/api/compendium/{element_type}/{identifier}
        goblin_id = q1.json()["results"][1]["id"]
        sql_queries.clear()
        item1 = debug_client.get(f"/v1/api/compendium/monsters/{goblin_id}")
        assert item1.status_code == 200
        assert item1.headers.get("x-query-cache") == "MISS"
        assert len(sql_queries) > 0

        sql_queries.clear()
        item2 = debug_client.get(f"/v1/api/compendium/monsters/{goblin_id}")
        assert item2.status_code == 200
        assert item2.headers.get("x-query-cache") == "HIT"
        assert item2.content == item1.content
        assert len(sql_queries) == 0

        # 4. /v1/api/compendium/high-arcana/compatibility
        spell_res = debug_client.get("/v1/api/query", params={"type": "magick"})
        spell_id = spell_res.json()["results"][0]["id"]
        sql_queries.clear()
        compat1 = debug_client.get(
            "/v1/api/compendium/high-arcana/compatibility",
            params={"spell_id": spell_id},
        )
        assert compat1.status_code == 200
        assert compat1.headers.get("x-query-cache") == "MISS"
        assert len(sql_queries) > 0

        sql_queries.clear()
        compat2 = debug_client.get(
            "/v1/api/compendium/high-arcana/compatibility",
            params={"spell_id": spell_id},
        )
        assert compat2.status_code == 200
        assert compat2.headers.get("x-query-cache") == "HIT"
        assert compat2.content == compat1.content
        assert len(sql_queries) == 0

        # 5. /v1/api/characters/options (public)
        sql_queries.clear()
        opts1 = debug_client.get(
            "/v1/api/characters/options", params={"sections": "races"}
        )
        assert opts1.status_code == 200
        assert opts1.headers.get("x-query-cache") == "MISS"
        assert len(sql_queries) > 0

        sql_queries.clear()
        opts2 = debug_client.get(
            "/v1/api/characters/options", params={"sections": "races"}
        )
        assert opts2.status_code == 200
        assert opts2.headers.get("x-query-cache") == "HIT"
        assert opts2.content == opts1.content
        assert len(sql_queries) == 0

        # 6. /v1/api/books
        sql_queries.clear()
        books1 = debug_client.get("/v1/api/books")
        assert books1.status_code == 200
        assert books1.headers.get("x-query-cache") == "MISS"
        assert len(sql_queries) > 0

        sql_queries.clear()
        books2 = debug_client.get("/v1/api/books")
        assert books2.status_code == 200
        assert books2.headers.get("x-query-cache") == "HIT"
        assert books2.content == books1.content
        assert len(sql_queries) == 0

        stats = get_cache_stats()
        assert stats["hits"] >= 7
        assert stats["entry_count"] >= 6
    finally:
        event.remove(db_module.engine, "before_cursor_execute", _count_sql)


def test_source_id_order_canonicalizes_to_single_cache_entry() -> None:
    """Equivalent multi-source_id query orderings share one cached response."""

    book_a = _seed_compendium_db()
    book_b = populate_database(
        {"monsters": [{"name": "Malboro", "header": {"cr": "8"}}]},
        source_name="Atlas & Gazetteer",
    )

    client = TestClient(create_app(debug=True))
    r1 = client.get(
        "/v1/api/query",
        params={"type": "monsters", "source_id": f"{book_b.uuid},{book_a.uuid}"},
    )
    assert r1.status_code == 200
    assert r1.headers.get("x-query-cache") == "MISS"

    r2 = client.get(
        "/v1/api/query",
        params={"type": "monsters", "source_id": f"{book_a.uuid},{book_b.uuid}"},
    )
    assert r2.status_code == 200
    assert r2.headers.get("x-query-cache") == "HIT"
    assert r2.content == r1.content
    assert r2.headers["etag"] == r1.headers["etag"]


def test_database_lifecycle_hooks_invalidate_query_and_fingerprint_caches() -> None:
    """populate_database, reset_database, and configure_database invalidate all catalog caches."""

    _seed_compendium_db()
    client = TestClient(create_app(debug=True))

    # Warm cache
    r1 = client.get("/v1/api/query", params={"type": "monsters"})
    assert r1.status_code == 200
    assert r1.headers.get("x-query-cache") == "MISS"
    assert r1.json()["count"] == 2

    r2 = client.get("/v1/api/query", params={"type": "monsters"})
    assert r2.headers.get("x-query-cache") == "HIT"

    # 1. populate_database invalidates immediately (even within fingerprint TTL)
    populate_database(
        {"monsters": [{"name": "Behemoth", "header": {"cr": "10"}}]},
        source_name="Expansion Bestiary",
    )
    assert get_cache_stats()["entry_count"] == 0

    r3 = client.get("/v1/api/query", params={"type": "monsters"})
    assert r3.status_code == 200
    assert r3.headers.get("x-query-cache") == "MISS"
    assert r3.json()["count"] == 3

    # 2. reset_database invalidates immediately
    reset_database()
    assert get_cache_stats()["entry_count"] == 0

    r4 = client.get("/v1/api/query", params={"type": "monsters"})
    assert r4.status_code == 200
    assert r4.headers.get("x-query-cache") == "MISS"
    assert r4.json()["count"] == 0

    # 3. configure_database invalidates immediately
    r4_hit = client.get("/v1/api/query", params={"type": "monsters"})
    assert r4_hit.headers.get("x-query-cache") == "HIT"

    configure_database("sqlite://")
    init_db()
    assert get_cache_stats()["entry_count"] == 0

    r5 = client.get("/v1/api/query", params={"type": "monsters"})
    assert r5.status_code == 200
    assert r5.headers.get("x-query-cache") == "MISS"


def test_private_campaign_character_options_enforce_auth_and_private_headers_even_when_warm() -> None:
    """Private campaign options must never bypass 401/403 or emit public/ETag headers after cache warm."""

    _seed_compendium_db()
    app_instance = create_app(debug=True)
    gm_client = TestClient(app_instance)
    other_client = TestClient(app_instance)
    anon_client = TestClient(app_instance)

    gm_signup = gm_client.post(
        "/v1/api/auth/sign-up/email",
        json={
            "email": "gm-cache@example.com",
            "password": "securepassword123",
            "name": "GM Cache",
        },
    )
    assert gm_signup.status_code == 201

    other_signup = other_client.post(
        "/v1/api/auth/sign-up/email",
        json={
            "email": "outsider-cache@example.com",
            "password": "securepassword123",
            "name": "Outsider",
        },
    )
    assert other_signup.status_code == 201

    camp = gm_client.post(
        "/v1/api/campaigns",
        json={"name": "Secret Campaign", "public": False},
    )
    assert camp.status_code == 201
    campaign_id = camp.json()["campaign_id"]

    # Authorized GM: 1st request MISS, 2nd request HIT, both private + no ETag
    r1 = gm_client.get(
        "/v1/api/characters/options",
        params={"campaign_id": campaign_id, "sections": "races"},
    )
    assert r1.status_code == 200
    assert r1.headers["cache-control"] == "private, no-cache"
    assert "etag" not in r1.headers
    assert r1.headers.get("x-query-cache") == "MISS"

    r2 = gm_client.get(
        "/v1/api/characters/options",
        params={"campaign_id": campaign_id, "sections": "races"},
    )
    assert r2.status_code == 200
    assert r2.headers["cache-control"] == "private, no-cache"
    assert "etag" not in r2.headers
    assert r2.headers.get("x-query-cache") == "HIT"
    assert r2.content == r1.content

    # Unauthenticated and unauthorized callers are still rejected!
    assert (
        anon_client.get(
            "/v1/api/characters/options",
            params={"campaign_id": campaign_id, "sections": "races"},
        ).status_code
        == 401
    )
    assert (
        other_client.get(
            "/v1/api/characters/options",
            params={"campaign_id": campaign_id, "sections": "races"},
        ).status_code
        == 403
    )


def test_error_responses_are_never_cached() -> None:
    """400 validation errors and 404 lookups must never be admitted into the query cache."""

    _seed_compendium_db()
    client = TestClient(create_app(debug=True))

    assert get_cache_stats()["entry_count"] == 0

    bad_limit = client.get(
        "/v1/api/query", params={"type": "monsters", "limit": "99"}
    )
    assert bad_limit.status_code == 400
    assert "x-query-cache" not in bad_limit.headers

    bad_filter = client.get(
        "/v1/api/query", params={"type": "monsters", "unknown_field": "abc"}
    )
    assert bad_filter.status_code == 400

    missing_item = client.get("/v1/api/compendium/monsters/999999")
    assert missing_item.status_code == 404
    assert "x-query-cache" not in missing_item.headers

    missing_compat = client.get(
        "/v1/api/compendium/high-arcana/compatibility",
        params={"spell_id": 999999},
    )
    assert missing_compat.status_code == 404

    assert get_cache_stats()["entry_count"] == 0


def test_engine_cache_key_unwraps_connection_and_is_monotonic() -> None:
    """Sessions bound to a Connection share their parent Engine key; distinct engines get unique keys."""

    engine_a = create_engine("sqlite://")
    engine_b = create_engine("sqlite://")
    try:
        with Session(engine_a) as session_a, engine_a.connect() as conn_a:
            with Session(bind=conn_a) as session_conn_a:
                key_engine_a = caching.get_engine_cache_key(session_a)
                key_conn_a = caching.get_engine_cache_key(session_conn_a)
                assert key_conn_a == key_engine_a

        with Session(engine_b) as session_b:
            key_engine_b = caching.get_engine_cache_key(session_b)
            assert key_engine_b != key_engine_a
            assert key_engine_b > key_engine_a
    finally:
        engine_a.dispose()
        engine_b.dispose()


def test_character_options_sections_canonicalize_and_reject_invalid_before_cache() -> None:
    """Equivalent section aliases/casing/duplicates share one cache entry; invalid sections return 400."""

    _seed_compendium_db()
    query_response_cache.reset_stats()
    client = TestClient(create_app(debug=True))

    # 'core' expands to races, classes, skills
    r1 = client.get("/v1/api/characters/options", params={"sections": "core"})
    assert r1.status_code == 200
    assert r1.headers.get("x-query-cache") == "MISS"

    r2 = client.get(
        "/v1/api/characters/options",
        params={"sections": "RACES,skills,classes,races"},
    )
    assert r2.status_code == 200
    assert r2.headers.get("x-query-cache") == "HIT"
    assert r2.headers["etag"] == r1.headers["etag"]
    assert r2.content == r1.content

    # Omitting sections and passing sections=all also share one cache entry
    r_all_1 = client.get("/v1/api/characters/options")
    assert r_all_1.status_code == 200
    assert r_all_1.headers.get("x-query-cache") == "MISS"

    r_all_2 = client.get("/v1/api/characters/options", params={"sections": "ALL"})
    assert r_all_2.status_code == 200
    assert r_all_2.headers.get("x-query-cache") == "HIT"
    assert r_all_2.headers["etag"] == r_all_1.headers["etag"]

    # Invalid section returns 400 without incrementing cache misses
    misses_before = get_cache_stats()["misses"]
    bad = client.get(
        "/v1/api/characters/options", params={"sections": "not_a_real_section"}
    )
    assert bad.status_code == 400
    assert get_cache_stats()["misses"] == misses_before


def test_case_insensitive_query_filters_share_cache_entry() -> None:
    """Case-only variations on string filters hit the same cache entry and ETag."""

    _seed_compendium_db()
    client = TestClient(create_app(debug=True))

    r1 = client.get(
        "/v1/api/query", params={"type": "monsters", "name": "Goblin"}
    )
    assert r1.status_code == 200
    assert r1.headers.get("x-query-cache") == "MISS"

    r2 = client.get(
        "/v1/api/query", params={"type": "monsters", "name": "goblin"}
    )
    assert r2.status_code == 200
    assert r2.headers.get("x-query-cache") == "HIT"
    assert r2.headers["etag"] == r1.headers["etag"]
    assert r2.content == r1.content


def test_high_arcana_compat_validates_params_before_cache_lookup() -> None:
    """Missing both spell_id and high_arcana_id fails with 400 before touching cache."""

    _seed_compendium_db()
    query_response_cache.reset_stats()
    client = TestClient(create_app(debug=True))

    misses_before = get_cache_stats()["misses"]
    r_none = client.get("/v1/api/compendium/high-arcana/compatibility")
    assert r_none.status_code == 400
    assert get_cache_stats()["misses"] == misses_before


def test_query_endpoint_validates_filters_and_sort_before_cache_lookup() -> None:
    """Invalid filter keys and sort_by return 400 without polluting the query cache."""

    _seed_compendium_db()
    query_response_cache.reset_stats()
    client = TestClient(create_app(debug=True))

    misses_before = get_cache_stats()["misses"]
    r_bad_filter = client.get(
        "/v1/api/query", params={"type": "monsters", "bogus_filter": "abc"}
    )
    assert r_bad_filter.status_code == 400
    assert get_cache_stats()["misses"] == misses_before

    r_bad_sort = client.get(
        "/v1/api/query", params={"type": "monsters", "sort_by": "nonexistent"}
    )
    assert r_bad_sort.status_code == 400
    assert get_cache_stats()["misses"] == misses_before


def test_characters_options_endpoint_does_not_double_cache() -> None:
    """HTTP /v1/api/characters/options bypasses _OPTIONS_CACHE and uses query_response_cache."""

    from lastarctoolkit.database.query.character import (
        _OPTIONS_CACHE,
        clear_character_builder_options_cache,
    )

    _seed_compendium_db()
    clear_character_builder_options_cache()
    query_response_cache.clear()
    query_response_cache.reset_stats()
    client = TestClient(create_app(debug=True))

    r1 = client.get("/v1/api/characters/options", params={"sections": "core"})
    assert r1.status_code == 200
    assert r1.headers.get("x-query-cache") == "MISS"
    assert len(_OPTIONS_CACHE) == 0

    r2 = client.get("/v1/api/characters/options", params={"sections": "core"})
    assert r2.status_code == 200
    assert r2.headers.get("x-query-cache") == "HIT"
    assert len(_OPTIONS_CACHE) == 0


def test_redis_query_cache_framing_admission_epoch_and_fail_open() -> None:
    """RedisQueryCache round-trips framed bytes, enforces 2-hit admission, invalidates by epoch, and fails open."""

    from lastarctoolkit.web.backend.apis.query_cache import (
        RedisQueryCache,
        decode_cached_response,
        encode_cached_response,
    )

    entry = CachedHttpResponse(
        body=b'{"name":"Ifrit \\u2605","notes":"line1\\nline2"}',
        etag='W/"abc123"',
        cache_control="public, max-age=300",
    )
    assert decode_cached_response(encode_cached_response(entry)) == entry
    assert decode_cached_response(b"corrupt") is None

    class FakeRedis:
        def __init__(self) -> None:
            self.store: dict[str, bytes] = {}
            self.should_fail = False

        def get(self, key: str) -> bytes | None:
            if self.should_fail:
                raise ConnectionError("redis down")
            return self.store.get(key)

        def setex(self, key: str, ttl: int, value: bytes) -> None:
            if self.should_fail:
                raise ConnectionError("redis down")
            assert ttl == 300
            self.store[key] = value

        def set(self, key: str, value: bytes) -> None:
            if self.should_fail:
                raise ConnectionError("redis down")
            self.store[key] = value

        def incr(self, key: str) -> int:
            if self.should_fail:
                raise ConnectionError("redis down")
            cur = int(self.store.get(key, b"0").decode("utf-8")) + 1
            self.store[key] = str(cur).encode("utf-8")
            return cur

    fake = FakeRedis()
    cache = RedisQueryCache(
        client=fake,
        key_prefix="testarc",
        ttl_seconds=300,
        admission_min_hits=2,
    )

    # 1st miss: rejected by 2-hit admission filter
    assert cache.get("k1") is None
    assert cache.put("k1", entry) is False
    assert cache.get_stats()["rejections"] == 1
    assert not any(k.startswith("testarc:qc:") for k in fake.store)

    # 2nd miss: admitted to Redis
    assert cache.get("k1") is None
    assert cache.put("k1", entry) is True
    assert cache.get_stats()["admissions"] == 1

    # 3rd call: HIT from Redis
    assert cache.get("k1") == entry
    assert cache.get_stats()["hits"] == 1

    # Epoch invalidation makes previous key miss immediately in O(1)
    cache.clear()
    assert fake.store["testarc:catalog:epoch"] == b"1"
    assert cache.get("k1") is None

    # Fail-open resilience on outage
    fake.should_fail = True
    assert cache.get("k1") is None
    assert cache.put("k1", entry) is False
    cache.clear()
    assert cache.get_stats()["errors"] >= 3


def test_build_redis_client_enables_resp3_cache_config_with_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """_build_redis_client wires protocol=3 + CacheConfig when available and falls back safely."""

    import sys
    import types

    from lastarctoolkit.web.backend.apis.query_cache import _build_redis_client

    calls: list[dict[str, object]] = []

    class FakeRedisClass:
        @staticmethod
        def from_url(url: str, **kwargs: object) -> dict[str, object]:
            calls.append({"url": url, **kwargs})
            return {"url": url, **kwargs}

    fake_redis_mod = types.SimpleNamespace(Redis=FakeRedisClass)
    fake_cache_mod = types.ModuleType("redis.cache")

    class FakeCacheConfig:
        pass

    fake_cache_mod.CacheConfig = FakeCacheConfig  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "redis.cache", fake_cache_mod)

    _client, csc = _build_redis_client(fake_redis_mod, "redis://redis:6379/0")
    assert csc is True
    assert calls[-1]["protocol"] == 3
    assert isinstance(calls[-1]["cache_config"], FakeCacheConfig)
    assert calls[-1]["health_check_interval"] == 30
    assert calls[-1]["retry_on_timeout"] is True

    # Fallback when CacheConfig init fails on older server/client
    def _failing_from_url(url: str, **kwargs: object) -> dict[str, object]:
        calls.append({"url": url, **kwargs})
        if kwargs.get("protocol") == 3:
            raise RuntimeError("RESP3 unsupported")
        return {"url": url, **kwargs}

    fallback_mod = types.SimpleNamespace(
        Redis=types.SimpleNamespace(from_url=_failing_from_url)
    )
    _client2, csc2 = _build_redis_client(fallback_mod, "redis://redis:6379/0")
    assert csc2 is False
    assert "protocol" not in calls[-1]
    assert calls[-1]["health_check_interval"] == 30
    assert calls[-1]["retry_on_timeout"] is True


def test_shared_redis_cache_key_stale_epoch_guard_and_sqlite_isolation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify shared Redis keys drop engine_key, stale writes are skipped, and sqlite:// skips remote INCR."""

    import lastarctoolkit.web.backend.apis.caching as caching_mod
    from lastarctoolkit.web.backend.apis.query_cache import (
        RedisQueryCache,
        encode_cached_response,
    )

    class FakeRedis:
        def __init__(self) -> None:
            self.store: dict[str, bytes] = {}
            self.incr_calls = 0

        def get(self, key: str) -> bytes | None:
            return self.store.get(key)

        def setex(self, key: str, ttl: int, value: bytes) -> None:
            self.store[key] = value

        def set(self, key: str, value: bytes) -> None:
            self.store[key] = value

        def incr(self, key: str) -> int:
            self.incr_calls += 1
            cur = int(self.store.get(key, b"0").decode("utf-8")) + 1
            self.store[key] = str(cur).encode("utf-8")
            return cur

    # Header injection guard
    bad_entry = CachedHttpResponse(
        body=b"{}",
        etag='W/"ok"\nEvil: 1',
        cache_control="public, max-age=300",
    )
    with pytest.raises(ValueError, match="CR/LF"):
        encode_cached_response(bad_entry)

    # build_query_cache_key uses "shared" for RedisQueryCache regardless of engine_key
    fake = FakeRedis()
    redis_cache = RedisQueryCache(
        client=fake,
        key_prefix="testarc",
        ttl_seconds=300,
        admission_min_hits=1,
    )
    monkeypatch.setattr(caching_mod, "query_response_cache", redis_cache)
    k_worker_a = caching_mod.build_query_cache_key(1, "fp1", "query", {"type": "monsters"})
    k_worker_b = caching_mod.build_query_cache_key(42, "fp1", "query", {"type": "monsters"})
    assert k_worker_a == k_worker_b
    assert k_worker_a.startswith("shared|")

    # configure_database("sqlite://"), reset_database(), and populate_database()
    # on in-memory SQLite must NOT bump the remote Redis epoch.
    configure_database("sqlite://")
    reset_database()
    populate_database(
        {
            "monsters": [],
            "races": [],
            "classes": [],
            "equipage": [],
            "skills": [],
            "technicks": [],
            "magick": [],
            "performances": [],
        },
        source_name="InMemoryBook",
    )
    assert fake.incr_calls == 0

    # Explicit invalidate_catalog_caches() DOES bump the remote Redis epoch
    caching_mod.invalidate_catalog_caches()
    assert fake.incr_calls == 1

    # Stale-write race: miss at epoch 1, another worker bumps epoch to 2, put() skips write
    entry = CachedHttpResponse(
        body=b'{"ok":true}',
        etag='W/"v1"',
        cache_control="public, max-age=300",
    )
    assert redis_cache.get(k_worker_a) is None
    fake.incr("testarc:catalog:epoch")  # external worker invalidation
    assert redis_cache.put(k_worker_a, entry) is False
    assert not any(k.startswith("testarc:qc:2:") for k in fake.store)


def test_redis_query_cache_concurrent_miss_stale_write_guard() -> None:
    """Two threads missing concurrently at epoch N cannot leak stale data into epoch N+1."""

    import threading

    from lastarctoolkit.web.backend.apis.query_cache import RedisQueryCache

    class FakeRedis:
        def __init__(self) -> None:
            self.store: dict[str, bytes] = {}

        def get(self, key: str) -> bytes | None:
            return self.store.get(key)

        def setex(self, key: str, ttl: int, value: bytes) -> None:
            self.store[key] = value

        def set(self, key: str, value: bytes) -> None:
            self.store[key] = value

        def incr(self, key: str) -> int:
            cur = int(self.store.get(key, b"0").decode("utf-8")) + 1
            self.store[key] = str(cur).encode("utf-8")
            return cur

    fake = FakeRedis()
    cache = RedisQueryCache(
        client=fake,
        key_prefix="race",
        ttl_seconds=300,
        admission_min_hits=1,
    )
    stale_entry = CachedHttpResponse(
        body=b'{"stale":true}',
        etag='W/"stale"',
        cache_control="public, max-age=300",
    )
    fresh_entry = CachedHttpResponse(
        body=b'{"fresh":true}',
        etag='W/"fresh"',
        cache_control="public, max-age=300",
    )

    both_missed = threading.Barrier(2)
    thread_a_done = threading.Event()
    epoch_bumped = threading.Event()
    results: dict[str, bool] = {}

    def worker_a() -> None:
        assert cache.get("shared|k") is None
        both_missed.wait(timeout=5)
        results["a"] = cache.put("shared|k", fresh_entry)
        thread_a_done.set()

    def worker_b() -> None:
        assert cache.get("shared|k") is None
        both_missed.wait(timeout=5)
        assert epoch_bumped.wait(timeout=5)
        results["b"] = cache.put("shared|k", stale_entry)

    ta = threading.Thread(target=worker_a)
    tb = threading.Thread(target=worker_b)
    ta.start()
    tb.start()
    assert thread_a_done.wait(timeout=5)
    fake.incr("race:catalog:epoch")  # bump to epoch 1 before Thread B calls put()
    epoch_bumped.set()
    ta.join(timeout=5)
    tb.join(timeout=5)

    assert results["a"] is True
    assert results["b"] is False
    assert not any(k.startswith("race:qc:1:") for k in fake.store)


def test_create_query_cache_fallback_and_bounded_csc(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """create_query_cache falls back to WTinyLFUCache cleanly and bounds CacheConfig max_size."""

    import sys
    import types

    from lastarctoolkit.shared.settings import settings as app_settings
    from lastarctoolkit.web.backend.apis.query_cache import (
        WTinyLFUCache,
        _build_redis_client,
        create_query_cache,
    )

    # Disabled cache always yields WTinyLFUCache with is_shared=False
    monkeypatch.setattr(app_settings, "lastarc_redis_url", "redis://localhost:6379/0")
    monkeypatch.setattr(app_settings, "lastarc_query_cache_enabled", False)
    disabled_cache = create_query_cache()
    assert isinstance(disabled_cache, WTinyLFUCache)
    assert disabled_cache.is_shared is False
    assert disabled_cache.enabled is False

    # Broken redis module falls back to WTinyLFUCache
    monkeypatch.setattr(app_settings, "lastarc_query_cache_enabled", True)
    broken_redis = types.ModuleType("redis")
    monkeypatch.setitem(sys.modules, "redis", broken_redis)
    fallback_cache = create_query_cache()
    assert isinstance(fallback_cache, WTinyLFUCache)
    assert fallback_cache.is_shared is False

    # _build_redis_client passes bounded max_size to CacheConfig
    recorded_sizes: list[int] = []

    class SizedCacheConfig:
        def __init__(self, *, max_size: int) -> None:
            recorded_sizes.append(max_size)

    fake_cache_mod = types.ModuleType("redis.cache")
    fake_cache_mod.CacheConfig = SizedCacheConfig  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "redis.cache", fake_cache_mod)
    fake_redis_mod = types.SimpleNamespace(
        Redis=types.SimpleNamespace(from_url=lambda url, **kw: (url, kw))
    )
    _client, csc = _build_redis_client(fake_redis_mod, "redis://redis:6379/0")
    assert csc is True
    assert recorded_sizes == [min(app_settings.lastarc_query_cache_max_entries, 256)]
