"""Tests for CacheManager."""
from datetime import datetime, timedelta
from core.cache import CacheManager, CacheEntryMeta


def _make_meta():
    return CacheEntryMeta(
        created_at=datetime(2026, 7, 18, 10, 0, 0),
        plugin_version="1.0.0",
        ttl=timedelta(hours=24),
        size=1024,
        checksum="abc123",
    )


def test_put_and_get():
    cm = CacheManager()
    key = "wf-001:screening:graphdta:hash1:hash2"
    cm.put(key, {"status": "SUCCESS", "outputs": {}}, _make_meta())
    result = cm.get(key)
    assert result is not None
    assert result["status"] == "SUCCESS"


def test_get_missing_key_returns_none():
    cm = CacheManager()
    assert cm.get("does-not-exist") is None


def test_exists():
    cm = CacheManager()
    key = "wf-001:screening:graphdta:hash1:hash2"
    assert cm.exists(key) is False
    cm.put(key, {"status": "SUCCESS"}, _make_meta())
    assert cm.exists(key) is True


def test_invalidate_by_workflow_id():
    cm = CacheManager()
    cm.put("wf-001:screening:g1:h1:h2", {"status": "SUCCESS"}, _make_meta())
    cm.put("wf-001:docking:v1:h1:h2", {"status": "SUCCESS"}, _make_meta())
    cm.put("wf-002:screening:g1:h1:h2", {"status": "SUCCESS"}, _make_meta())

    cm.invalidate("wf-001")
    assert cm.exists("wf-001:screening:g1:h1:h2") is False
    assert cm.exists("wf-001:docking:v1:h1:h2") is False
    assert cm.exists("wf-002:screening:g1:h1:h2") is True


def test_clear():
    cm = CacheManager()
    cm.put("k1", {"status": "SUCCESS"}, _make_meta())
    cm.put("k2", {"status": "SUCCESS"}, _make_meta())
    cm.clear()
    assert cm.exists("k1") is False
    assert cm.exists("k2") is False


def test_cleanup_expired():
    cm = CacheManager()
    expired_meta = CacheEntryMeta(
        created_at=datetime(2026, 7, 17, 10, 0, 0),
        plugin_version="1.0.0",
        ttl=timedelta(seconds=1),
        size=100,
        checksum="abc",
    )
    cm.put("expired-key", {"status": "SUCCESS"}, expired_meta)
    removed = cm.cleanup(expired_only=True)
    assert removed == 1
    assert cm.exists("expired-key") is False


def test_stats():
    cm = CacheManager()
    cm.put("k1", {"status": "SUCCESS"}, _make_meta())
    cm.get("k1")  # hit
    cm.get("missing")  # miss
    stats = cm.stats()
    assert stats.total_entries == 1
    assert stats.hit_count == 1
    assert stats.miss_count == 1


def test_cache_key_composition():
    """Verify compound key format."""
    workflow_id = "wf-001"
    stage = "screening"
    plugin_id = "graphdta"
    config_hash = "c123"
    artifact_hash = "a456"
    key = f"{workflow_id}:{stage}:{plugin_id}:{config_hash}:{artifact_hash}"
    cm = CacheManager()
    cm.put(key, {"status": "SUCCESS"}, _make_meta())
    assert cm.exists(key) is True
