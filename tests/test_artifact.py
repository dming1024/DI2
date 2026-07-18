"""Tests for Artifact model."""
from datetime import datetime, timedelta
from core.artifact import ArtifactMeta, Artifact, ArtifactStore


def test_artifact_meta_creation():
    meta = ArtifactMeta(
        artifact_id="art-001",
        produced_by="graphdta",
        plugin_version="1.0.0",
        created_at=datetime(2026, 7, 18, 10, 0, 0),
        checksum="abc123",
        ttl=timedelta(hours=24),
    )
    assert meta.artifact_id == "art-001"
    assert meta.produced_by == "graphdta"
    assert meta.plugin_version == "1.0.0"
    assert meta.ttl == timedelta(hours=24)


def test_artifact_creation():
    meta = ArtifactMeta(
        artifact_id="art-001",
        produced_by="graphdta",
        plugin_version="1.0.0",
        created_at=datetime(2026, 7, 18, 10, 0, 0),
        checksum="abc123",
    )
    artifact = Artifact(
        artifact_type="ScreeningResult",
        meta=meta,
        data={"ranked_compounds": [], "protein_embedding": None},
    )
    assert artifact.artifact_type == "ScreeningResult"
    assert artifact.meta.produced_by == "graphdta"


def test_artifact_store_put_and_get():
    store = ArtifactStore()
    meta = ArtifactMeta(
        artifact_id="art-001",
        produced_by="graphdta",
        plugin_version="1.0.0",
        created_at=datetime(2026, 7, 18, 10, 0, 0),
        checksum="abc123",
    )
    artifact = Artifact(artifact_type="ScreeningResult", meta=meta, data={"scores": [0.9, 0.8]})
    store.put("screening", artifact)

    retrieved = store.get("ScreeningResult")
    assert retrieved is not None
    assert retrieved.artifact_type == "ScreeningResult"
    assert retrieved.data == {"scores": [0.9, 0.8]}


def test_artifact_store_get_by_stage():
    store = ArtifactStore()
    meta1 = ArtifactMeta("art-001", "graphdta", "1.0.0", datetime(2026, 7, 18, 10, 0, 0), "abc123")
    meta2 = ArtifactMeta("art-002", "graphdta", "1.0.0", datetime(2026, 7, 18, 10, 0, 0), "abc123")
    store.put("screening", Artifact("ScreeningResult", meta1, {"scores": [0.9]}))
    store.put("screening", Artifact("ProteinEmbedding", meta2, {"embedding": [0.5]}))

    results = store.get_by_stage("screening")
    assert "ScreeningResult" in results
    assert "ProteinEmbedding" in results


def test_artifact_store_list_types():
    store = ArtifactStore()
    meta = ArtifactMeta("art-001", "graphdta", "1.0.0", datetime(2026, 7, 18, 10, 0, 0), "abc123")
    store.put("screening", Artifact("ScreeningResult", meta, {"scores": []}))
    store.put("docking", Artifact("DockingResult", meta, {"poses": []}))

    types = store.list_types()
    assert "ScreeningResult" in types
    assert "DockingResult" in types


def test_artifact_is_frozen():
    import pytest
    from dataclasses import FrozenInstanceError
    meta = ArtifactMeta("art-001", "graphdta", "1.0.0", datetime(2026, 7, 18, 10, 0, 0), "abc123")
    artifact = Artifact(artifact_type="Test", meta=meta, data={})
    try:
        artifact.artifact_type = "Changed"
        assert False, "Should have raised FrozenInstanceError"
    except FrozenInstanceError:
        pass
