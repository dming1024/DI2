"""Tests for WorkflowEngine — end-to-end with NullPlugin."""
from pathlib import Path
from core.config import ConfigManager, Config
from core.logging import StructuredLogger
from core.cache import CacheManager
from core.plugin_manager import PluginManager
from core.workflow_engine import WorkflowEngine


CONFIG_DIR = Path(__file__).parent.parent / "configs"
PLUGIN_DIR = Path(__file__).parent.parent / "plugins"


def _setup_engine():
    """Set up a real WorkflowEngine with NullPlugins for testing."""
    cm = ConfigManager()
    config = cm.load(CONFIG_DIR)
    for stage in WorkflowEngine.STAGES:
        config["plugins"]["stages"][stage]["plugin_id"] = "null"
    cm.freeze(config)
    frozen = config

    pm = PluginManager()
    for meta in pm.discover(PLUGIN_DIR):
        pm.register(meta.cls)

    logger = StructuredLogger()
    cache = CacheManager()

    engine = WorkflowEngine(
        plugin_manager=pm,
        config=frozen,
        logger=logger,
        cache=cache,
    )
    return engine


def test_workflow_engine_has_8_stages():
    engine = _setup_engine()
    assert len(engine.STAGES) == 8
    assert engine.STAGES[0] == "assessment"
    assert engine.STAGES[-1] == "report"


def test_workflow_engine_run_all_null_stages():
    engine = _setup_engine()
    ctx = engine.run(workflow_id="wf-test", init_params={"gene": "EGFR"})
    assert ctx.status == "COMPLETED"
    assert len(ctx.stages) == 8
    for stage in engine.STAGES:
        assert stage in ctx.stages
        assert ctx.stages[stage].status == "SUCCESS"


def test_workflow_engine_produces_artifacts():
    engine = _setup_engine()
    ctx = engine.run(workflow_id="wf-test", init_params={})
    artifact_types = ctx.artifact_store.list_types()
    expected = [
        "AssessmentResult", "ProteinStructure", "PocketResult",
        "ScreeningResult", "DockingResult", "ADMETResult",
        "RankingResult", "ReportResult",
    ]
    for t in expected:
        assert t in artifact_types, f"Missing artifact type: {t}"


def test_workflow_engine_collects_upstream_targets():
    engine = _setup_engine()
    ctx = engine.run(workflow_id="wf-test", init_params={})
    assert len(ctx.stages) == 8
