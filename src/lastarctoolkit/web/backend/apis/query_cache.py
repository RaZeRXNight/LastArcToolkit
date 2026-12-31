"""Server-side W-TinyLFU frequency-aware response cache for read-only rulebook APIs."""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
import hashlib
import json
import struct
from threading import Lock
import time
from typing import Any

from fastapi.encoders import jsonable_encoder

from lastarctoolkit.shared.settings import settings

_SKETCH_DEPTH = 4
_SKETCH_MAX_COUNTER = 15
_MIN_SKETCH_WIDTH = 64
_MAX_SKETCH_WIDTH = 65_536


def _next_power_of_two(value: int) -> int:
    if value <= 1:
        return 1
    return 1 << (value - 1).bit_length()


@dataclass(frozen=True, slots=True)
class CachedHttpResponse:
    """Immutable pre-serialized HTTP JSON response stored in the query cache."""

    body: bytes
    etag: str
    cache_control: str
    media_type: str = "application/json"

    @property
    def byte_size(self) -> int:
        """Approximate memory footprint in bytes for cache byte-budget accounting."""

        return (
            len(self.body)
            + len(self.etag)
            + len(self.cache_control)
            + len(self.media_type)
        )


@dataclass(slots=True)
class _CacheEntry:
    value: CachedHttpResponse
    expires_at: float
    size_bytes: int


def serialize_json_bytes(payload: Any) -> bytes:
    """Serialize *payload* into compact UTF-8 JSON bytes matching FastAPI's JSONResponse."""

    try:
        return json.dumps(
            payload,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
    except TypeError:
        return json.dumps(
            jsonable_encoder(payload),
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")


class _FrequencySketch:
    """4-bit Count-Min Sketch with periodic counter halving (TinyLFU aging)."""

    __slots__ = (
        "_mask",
        "_reset_threshold",
        "_resets",
        "_rows",
        "_total_increments",
        "_width",
    )

    def __init__(self, max_entries: int) -> None:
        width = _next_power_of_two(max(_MIN_SKETCH_WIDTH, max_entries))
        self._width = min(width, _MAX_SKETCH_WIDTH)
        self._mask = self._width - 1
        self._rows: tuple[bytearray, ...] = tuple(
            bytearray(self._width) for _ in range(_SKETCH_DEPTH)
        )
        # Classic TinyLFU sample window W = 10 * C (with a small floor for tiny caches)
        self._reset_threshold = 10 * max(8, max_entries)
        self._total_increments = 0
        self._resets = 0

    @property
    def resets(self) -> int:
        return self._resets

    @property
    def width(self) -> int:
        return self._width

    def _indices(self, key: str) -> tuple[int, int, int, int]:
        digest = hashlib.blake2b(key.encode("utf-8"), digest_size=16).digest()
        h0, h1, h2, h3 = struct.unpack("<4I", digest)
        mask = self._mask
        return (h0 & mask, h1 & mask, h2 & mask, h3 & mask)

    def increment(self, key: str) -> int:
        """Increment frequency estimate for *key* (clamped to 15) and age periodically."""

        indices = self._indices(key)
        min_count = _SKETCH_MAX_COUNTER
        for row, idx in zip(self._rows, indices, strict=True):
            current = row[idx]
            if current < _SKETCH_MAX_COUNTER:
                current += 1
                row[idx] = current
            if current < min_count:
                min_count = current

        self._total_increments += 1
        if self._total_increments >= self._reset_threshold:
            self._halve()
        return min_count

    def estimate(self, key: str) -> int:
        """Return the estimated access frequency (0..15) for *key*."""

        indices = self._indices(key)
        return min(
            row[idx] for row, idx in zip(self._rows, indices, strict=True)
        )

    def _halve(self) -> None:
        """Halve all counters so historically popular keys age out over time."""

        for row in self._rows:
            for idx, value in enumerate(row):
                if value:
                    row[idx] = value >> 1
        self._total_increments >>= 1
        self._resets += 1

    def clear(self) -> None:
        """Zero all counters and reset increment tracking."""

        for row in self._rows:
            for idx in range(len(row)):
                row[idx] = 0
        self._total_increments = 0
        self._resets = 0


class WTinyLFUCache:
    """Thread-safe W-TinyLFU (Window LRU + Count-Min Sketch + Segmented Main LRU) cache.

    Hot queries promoted into the main cache are protected against scan pollution
    by one-off requests via the TinyLFU frequency admission filter. Dual bounds on
    ``max_entries`` and ``max_bytes`` plus a safety ``ttl_seconds`` cap memory usage.
    """

    def __init__(
        self,
        *,
        max_entries: int = 512,
        max_bytes: int = 32 * 1024 * 1024,
        ttl_seconds: float = 300.0,
        enabled: bool = True,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._lock = Lock()
        self._clock = clock
        self._window: OrderedDict[str, _CacheEntry] = OrderedDict()
        self._probation: OrderedDict[str, _CacheEntry] = OrderedDict()
        self._protected: OrderedDict[str, _CacheEntry] = OrderedDict()
        self._byte_size = 0
        self._hits = 0
        self._misses = 0
        self._admissions = 0
        self._rejections = 0
        self._evictions = 0
        self._apply_config(
            max_entries=max_entries,
            max_bytes=max_bytes,
            ttl_seconds=ttl_seconds,
            enabled=enabled,
        )

    def _apply_config(
        self,
        *,
        max_entries: int,
        max_bytes: int,
        ttl_seconds: float,
        enabled: bool,
    ) -> None:
        if max_entries < 1:
            raise ValueError("max_entries must be >= 1.")
        if max_bytes < 1:
            raise ValueError("max_bytes must be >= 1.")
        if ttl_seconds < 0:
            raise ValueError("ttl_seconds must be >= 0.")

        self._max_entries = max_entries
        self._max_bytes = max_bytes
        self._ttl_seconds = float(ttl_seconds)
        self._enabled = bool(enabled)

        if max_entries <= 2:
            self._window_cap = max_entries
            self._main_cap = 0
            self._protected_cap = 0
        else:
            self._window_cap = max(1, min(max_entries - 2, max_entries // 100))
            self._main_cap = max_entries - self._window_cap
            # Reserve at least 1 slot in main for probation so protected never starves it.
            self._protected_cap = max(
                1, min(self._main_cap - 1, int(self._main_cap * 0.8))
            )

        self._sketch = _FrequencySketch(max_entries)

    @property
    def enabled(self) -> bool:
        return self._enabled

    def configure(
        self,
        *,
        max_entries: int | None = None,
        max_bytes: int | None = None,
        ttl_seconds: float | None = None,
        enabled: bool | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        """Reconfigure cache limits and clear stored entries."""

        with self._lock:
            self._clear_locked()
            if clock is not None:
                self._clock = clock
            self._apply_config(
                max_entries=(
                    self._max_entries if max_entries is None else max_entries
                ),
                max_bytes=self._max_bytes if max_bytes is None else max_bytes,
                ttl_seconds=(
                    self._ttl_seconds if ttl_seconds is None else ttl_seconds
                ),
                enabled=self._enabled if enabled is None else enabled,
            )

    def _clear_locked(self) -> None:
        self._window.clear()
        self._probation.clear()
        self._protected.clear()
        self._byte_size = 0
        if hasattr(self, "_sketch"):
            self._sketch.clear()

    def clear(self) -> None:
        """Remove all cached entries and reset the frequency sketch."""

        with self._lock:
            self._clear_locked()

    def reset_stats(self) -> None:
        """Reset hit/miss/admission/rejection/eviction counters."""

        with self._lock:
            self._hits = 0
            self._misses = 0
            self._admissions = 0
            self._rejections = 0
            self._evictions = 0

    def _is_expired(self, entry: _CacheEntry, now: float) -> bool:
        return self._ttl_seconds > 0 and now >= entry.expires_at

    def _purge_expired_front(
        self, segment: OrderedDict[str, _CacheEntry], now: float
    ) -> None:
        if self._ttl_seconds <= 0:
            return
        while segment:
            oldest_key = next(iter(segment))
            oldest_entry = segment[oldest_key]
            if not self._is_expired(oldest_entry, now):
                break
            segment.popitem(last=False)
            self._byte_size -= oldest_entry.size_bytes
            self._evictions += 1

    def _evict_for_bytes_locked(
        self, now: float, *, keep_key: str | None = None
    ) -> None:
        if self._byte_size <= self._max_bytes:
            return

        # Drop expired entries at the LRU edge first.
        for segment in (self._probation, self._window, self._protected):
            self._purge_expired_front(segment, now)
            if self._byte_size <= self._max_bytes:
                return

        # Evict lowest-value segments first: probation -> window -> protected.
        while self._byte_size > self._max_bytes:
            evicted = False
            for segment in (self._probation, self._window, self._protected):
                if not segment:
                    continue
                target_key: str | None = None
                for candidate_key in segment:
                    if candidate_key != keep_key:
                        target_key = candidate_key
                        break
                if target_key is None:
                    continue
                removed = segment.pop(target_key)
                self._byte_size -= removed.size_bytes
                self._evictions += 1
                evicted = True
                break
            if not evicted:
                # Only keep_key remains and still exceeds max_bytes (defensive guard).
                for segment in (self._window, self._probation, self._protected):
                    if segment:
                        _, removed = segment.popitem(last=False)
                        self._byte_size -= removed.size_bytes
                        self._evictions += 1
                        break
                else:
                    break

    def get(self, key: str) -> CachedHttpResponse | None:
        """Retrieve a cached response for *key*, updating frequency and segment placement."""

        with self._lock:
            if not self._enabled:
                return None

            now = self._clock()
            self._sketch.increment(key)

            entry = self._protected.get(key)
            if entry is not None:
                if self._is_expired(entry, now):
                    del self._protected[key]
                    self._byte_size -= entry.size_bytes
                    self._evictions += 1
                    self._misses += 1
                    return None
                self._protected.move_to_end(key)
                self._hits += 1
                return entry.value

            entry = self._probation.get(key)
            if entry is not None:
                if self._is_expired(entry, now):
                    del self._probation[key]
                    self._byte_size -= entry.size_bytes
                    self._evictions += 1
                    self._misses += 1
                    return None
                del self._probation[key]
                self._protected[key] = entry
                if len(self._protected) > self._protected_cap:
                    demoted_key, demoted_entry = self._protected.popitem(
                        last=False
                    )
                    self._probation[demoted_key] = demoted_entry
                self._hits += 1
                return entry.value

            entry = self._window.get(key)
            if entry is not None:
                if self._is_expired(entry, now):
                    del self._window[key]
                    self._byte_size -= entry.size_bytes
                    self._evictions += 1
                    self._misses += 1
                    return None
                self._window.move_to_end(key)
                self._hits += 1
                return entry.value

            self._misses += 1
            return None

    def put(self, key: str, value: CachedHttpResponse) -> bool:
        """Insert *value* for *key* into the window LRU and run TinyLFU admission on overflow."""

        with self._lock:
            if not self._enabled:
                return False

            size_bytes = value.byte_size
            if size_bytes > self._max_bytes:
                self._rejections += 1
                return False

            now = self._clock()
            expires_at = (
                now + self._ttl_seconds
                if self._ttl_seconds > 0
                else float("inf")
            )
            new_entry = _CacheEntry(
                value=value,
                expires_at=expires_at,
                size_bytes=size_bytes,
            )

            # Avoid double-counting frequency after a standard get()-miss -> put() flow,
            # while still giving direct put() callers a baseline frequency of 1.
            if self._sketch.estimate(key) == 0:
                self._sketch.increment(key)

            # Update in place if already present in any segment.
            for segment in (self._protected, self._probation, self._window):
                existing = segment.get(key)
                if existing is not None:
                    self._byte_size += size_bytes - existing.size_bytes
                    segment[key] = new_entry
                    segment.move_to_end(key)
                    self._evict_for_bytes_locked(now, keep_key=key)
                    return True

            self._window[key] = new_entry
            self._byte_size += size_bytes

            if len(self._window) > self._window_cap:
                cand_key, cand_entry = self._window.popitem(last=False)
                self._byte_size -= cand_entry.size_bytes
                self._admit_candidate_locked(cand_key, cand_entry, now)

            self._evict_for_bytes_locked(now, keep_key=key)
            return True

    def _admit_candidate_locked(
        self,
        cand_key: str,
        cand_entry: _CacheEntry,
        now: float,
    ) -> None:
        if self._is_expired(cand_entry, now):
            self._evictions += 1
            return

        if self._main_cap <= 0:
            self._evictions += 1
            return

        self._purge_expired_front(self._probation, now)
        self._purge_expired_front(self._protected, now)

        if len(self._probation) + len(self._protected) < self._main_cap:
            self._probation[cand_key] = cand_entry
            self._byte_size += cand_entry.size_bytes
            self._admissions += 1
            return

        if self._probation:
            victim_segment = self._probation
            victim_key = next(iter(self._probation))
        else:
            victim_segment = self._protected
            victim_key = next(iter(self._protected))

        cand_freq = self._sketch.estimate(cand_key)
        victim_freq = self._sketch.estimate(victim_key)

        if cand_freq > victim_freq:
            victim_entry = victim_segment.pop(victim_key)
            self._byte_size -= victim_entry.size_bytes
            self._evictions += 1
            self._probation[cand_key] = cand_entry
            self._byte_size += cand_entry.size_bytes
            self._admissions += 1
        else:
            self._rejections += 1

    def get_stats(self) -> dict[str, Any]:
        """Return a snapshot of cache counters and occupancy metrics."""

        with self._lock:
            return {
                "enabled": self._enabled,
                "hits": self._hits,
                "misses": self._misses,
                "admissions": self._admissions,
                "rejections": self._rejections,
                "evictions": self._evictions,
                "sketch_resets": self._sketch.resets,
                "entry_count": (
                    len(self._window)
                    + len(self._probation)
                    + len(self._protected)
                ),
                "window_count": len(self._window),
                "probation_count": len(self._probation),
                "protected_count": len(self._protected),
                "byte_size": self._byte_size,
                "max_entries": self._max_entries,
                "max_bytes": self._max_bytes,
                "ttl_seconds": self._ttl_seconds,
            }


query_response_cache = WTinyLFUCache(
    max_entries=settings.lastarc_query_cache_max_entries,
    max_bytes=settings.lastarc_query_cache_max_bytes,
    ttl_seconds=settings.lastarc_query_cache_ttl_seconds,
    enabled=settings.lastarc_query_cache_enabled,
)


def get_cache_stats() -> dict[str, Any]:
    """Return observability metrics for the module-level query response cache."""

    return query_response_cache.get_stats()


__all__ = [
    "CachedHttpResponse",
    "WTinyLFUCache",
    "get_cache_stats",
    "query_response_cache",
    "serialize_json_bytes",
]
