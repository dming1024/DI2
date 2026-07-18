"""Tests for PluginInput and PluginResult."""
import pytest
from datetime import datetime
from core.artifact import Artifact, ArtifactMeta
from core.models import PluginInput, PluginResult


def _make_artifact(artifact_type, data=None):
    meta = ArtifactMeta(
        artifact_id="art-test",
        produced_by="test-plugin",
        plugin_version="1.0.0",
        created_at=datetime(2026, 7, 18, 10, 0, 0),
        checksum="abc",
    )
    return Artifact(artifact_type=artifact_type, meta=meta, data=data or {})


def test_plugin_input_creation():
    target = {
        "screening": PluginResult(
            status="SUCCESS",
            outputs={"ScreeningResult": _make_artifact("ScreeningResult", {"scores": [0.9]})},
            metrics={"duration": 45.2},
            metadata={},
            logs=[],
        ),
    }
    pi = PluginInput(
        workflow_id="wf-001",
        stage="docking",
        target=target,
        parameters={"exhaustiveness": 8},
        metadata={"run_id": "run-001"},
    )
    assert pi.workflow_id == "wf-001"
    assert pi.stage == "docking"
    assert pi.parameters["exhaustiveness"] == 8
    assert "screening" in pi.target


def test_plugin_result_success():
    result = PluginResult(
        status="SUCCESS",
        outputs={"DockingResult": _make_artifact("DockingResult", {"poses": []})},
        metrics={"avg_binding_energy": -8.5},
        metadata={},
        logs=["Docking completed"],
    )
    assert result.status == "SUCCESS"
    assert len(result.errors) == 0


def test_plugin_result_failed():
    result = PluginResult(
        status="FAILED",
        outputs={},
        metrics={},
        errors=["Vina executable not found"],
        metadata={},
        logs=["Docking failed"],
    )
    assert result.status == "FAILED"
    assert len(result.errors) == 1


def test_plugin_result_skipped():
    result = PluginResult(
        status="SKIPPED",
        outputs={},
        metrics={},
        errors=[],
        metadata={"reason": "cache_hit"},
        logs=[],
    )
    assert result.status == "SKIPPED"


def test_plugin_input_is_frozen():
    from dataclasses import FrozenInstanceError
    pi = PluginInput(workflow_id="wf-001", stage="test", target={}, parameters={}, metadata={})
    with pytest.raises(FrozenInstanceError):
        pi.stage = "changed"
