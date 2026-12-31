---
name: redis-query-cache
description: Best practices for Last Arc Toolkit's optional RedisQueryCache and WTinyLFUCache layer (RESP3 client-side caching, connection resilience, O(1) epoch invalidation, fail-open behavior, and scan protection). Use when modifying src/lastarctoolkit/web/backend/apis/query_cache.py, caching.py, or Redis compose/env settings.
---

# Redis Query Cache (`RedisQueryCache`)

Last Arc Toolkit uses a dual-backend query response cache in `src/lastarctoolkit/web/backend/apis/query_cache.py`:
- **Default (local / SQLite / tests):** In-process `WTinyLFUCache` (zero external dependencies).
- **Optional (multi-worker / Docker Compose):** `RedisQueryCache` enabled when `LASTARC_REDIS_URL` is set (`redis[hiredis]>=5.0`).

## Connection & Resilience Rules
- Always configure `socket_connect_timeout`, `socket_timeout` (`settings.lastarc_redis_socket_timeout_seconds`), `health_check_interval=30`, and `retry_on_timeout=True`.
- Enable **RESP3 (`protocol=3`) with bounded `redis.cache.CacheConfig(max_size=...)`** so Redis pushes invalidations for hot keys (including `{prefix}:catalog:epoch`) without unbounded in-process RAM growth. Fall back cleanly to standard `Redis.from_url(...)` when `CacheConfig` is unavailable or unsupported.
- Always **fail open** on Redis errors: log a warning, increment `_errors`, and return a cache miss so a Redis outage never returns HTTP 500.
- In multi-worker deployments where round-robin routing causes per-worker sketch admission lag, operators can set `LASTARC_REDIS_ADMISSION_MIN_HITS=1`.

## Key Naming & Invalidation Rules
- Scope all keys under `{prefix}` (`LASTARC_REDIS_KEY_PREFIX`, default `"lastarc"`):
  - Epoch key: `{prefix}:catalog:epoch`
  - Response key: `{prefix}:qc:{epoch}:{blake2b_20_hex}`
- Never use `KEYS *`, `FLUSHDB`, or blocking `SCAN` for invalidation. Use **`INCR {prefix}:catalog:epoch`** for O(1) cross-worker invalidation on `populate_database()`, `reset_database()`, and `invalidate_catalog_caches()`.
- Always set a TTL via `SETEX` when `ttl_seconds > 0` and configure Redis with `--maxmemory-policy allkeys-lfu`.

## Efficiency & Correctness Rules
- Store pre-serialized immutable bytes via `encode_cached_response` / `decode_cached_response` (no JSON re-parsing on hit).
- Validate query parameters (`validate_element_query_params`) **before** calling `get()` or `put()` so invalid requests never pollute the `_FrequencySketch` 2-hit admission gate.
- Never double-cache HTTP `/v1/api/characters/options` in both `_OPTIONS_CACHE` and `query_response_cache` (HTTP routes pass `use_cache=False`).
