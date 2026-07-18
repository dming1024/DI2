"""Tests for WorkflowContext."""
from core.config import Config
from core.logging import StructuredLogger
from core.cache import CacheManager
from core.artifact import ArtifactStore
from core.models import PluginResult
from core.workflow_context import WorkflowContext


def test_workflow_context_creation():
    ctx = WorkflowContext(
        workflow_id="wf-001",
        run_id="run-001",
        config=Config({"global": {"work_dir": "/tmp"}}),
        logger=StructuredLogger(),
        cache=CacheManager(),
        artifact_store=ArtifactStore(),
    )
    assert ctx.workflow_id == "wf-001"
    assert ctx.run_id == "run-001"
    assert ctx.status == "RUNNING"
    assert ctx.stages == {}


def test_workflow_context_default_status():
    ctx = WorkflowContext(
        workflow_id="wf-001", run_id="run-001",
        config=Config({}), logger=StructuredLogger(),
        cache=CacheManager(), artifact_store=ArtifactStore(),
    )
    assert ctx.status == "RUNNING"


def test_workflow_context_records_stage_result():
    ctx = WorkflowContext(
        workflow_id="wf-001", run_id="run-001",
        config=Config({}), logger=StructuredLogger(),
        cache=CacheManager(), artifact_store=ArtifactStore(),
    )
    result = PluginResult(status="SUCCESS", outputs={}, metrics={}, logs=[])
    ctx.stages["screening"] = result
    assert "screening" in ctx.stages
    assert ctx.stages["screening"].status == "SUCCESS"
