"""CacheManager — compound-key caching for workflow stage results.

Cache keys are compound: workflow_id + stage + plugin_id + config_hash + artifact_hash.
This prevents false hits when plugin, config, or input data changes.
Each entry carries metadata (timestamp, version, TTL, checksum) for management.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Optional


@dataclass(frozen=True)
class CacheEntryMeta:
    """Metadata for a cached PluginResult."""

    created_at: datetime
    plugin_version: str
    ttl: timedelta
    size: int  # bytes
    checksum: str  # SHA256 of serialized PluginResult


@dataclass
class CacheStats:
    """Aggregate cache statistics."""

    total_entries: int = 0
    total_size_bytes: int = 0
    hit_count: int = 0
    miss_count: int = 0
    expired_count: int = 0


class CacheManager:
    """In-memory cache for PluginResults, keyed by compound key.

    Supports get, put, exists, invalidate (by workflow_id),
    clear, cleanup (by TTL), and stats.
    """

    def __init__(self) -> None:
        self._store: dict[str, Any] = {}
        self._metas: dict[str, CacheEntryMeta] = {}
        self._hit_count: int = 0
        self._miss_count: int = 0

    def get(self, key: str) -> Optional[Any]:
        """Retrieve a cached PluginResult by key.

        Returns None if key not found or entry expired.
        Updates hit/miss counters.
        """
        if key not in self._store:
            self._miss_count += 1
            return None
        meta = self._metas[key]
        if meta.ttl and (datetime.now() - meta.created_at) > meta.ttl:
            del self._store[key]
            del self._metas[key]
            self._miss_count += 1
            return None
        self._hit_count += 1
        return self._store[key]

    def put(self, key: str, result: Any, meta: CacheEntryMeta) -> None:
        """Store a PluginResult in the cache."""
        self._store[key] = result
        self._metas[key] = meta

    def exists(self, key: str) -> bool:
        """Check whether a key exists and is not expired."""
        return self.get(key) is not None

    def invalidate(self, workflow_id: str) -> None:
        """Remove all cache entries for a given workflow_id."""
        prefix = workflow_id + ":"
        keys_to_remove = [k for k in self._store if k.startswith(prefix)]
        for k in keys_to_remove:
            del self._store[k]
            if k in self._metas:
                del self._metas[k]

    def clear(self) -> None:
        """Remove all cache entries."""
        self._store.clear()
        self._metas.clear()

    def cleanup(self, expired_only: bool = True) -> int:
        """Remove expired (or all) entries. Returns count removed.

        Args:
            expired_only: If True (default), only remove expired entries.
                          If False, remove everything (same as clear()).
        """
        if not expired_only:
            count = len(self._store)
            self.clear()
            return count

        expired_keys = []
        now = datetime.now()
        for key, meta in self._metas.items():
            if meta.ttl and (now - meta.created_at) > meta.ttl:
                expired_keys.append(key)
        for k in expired_keys:
            del self._store[k]
            del self._metas[k]
        return len(expired_keys)

    def stats(self) -> CacheStats:
        """Return aggregate cache statistics."""
        total_size = sum(m.size for m in self._metas.values())
        expired_count = 0
        now = datetime.now()
        for meta in self._metas.values():
            if meta.ttl and (now - meta.created_at) > meta.ttl:
                expired_count += 1
        return CacheStats(
            total_entries=len(self._store),
            total_size_bytes=total_size,
            hit_count=self._hit_count,
            miss_count=self._miss_count,
            expired_count=expired_count,
        )
