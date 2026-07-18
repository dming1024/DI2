"""End-to-end test: full pipeline with 8 NullPlugin stages."""
from pathlib import Path
import io
from core.config import ConfigManager, Config
from core.logging import StructuredLogger
from core.cache import CacheManager
from core.plugin_manager import PluginManager
from core.workflow_engine import WorkflowEngine


CONFIG_DIR = Path(__file__).parent.parent / "configs"
PLUGIN_DIR = (Path(__file__).parent.parent / "plugins").resolve()


def _setup_engine():
    cm = ConfigManager()
    config = cm.load(CONFIG_DIR)
    for stage in WorkflowEngine.STAGES:
        config["plugins"]["stages"][stage]["plugin_id"] = "null"

    pm = PluginManager()
    for meta in pm.discover(PLUGIN_DIR):
        pm.register(meta.cls)

    # Resolve and freeze config properly
    resolved = cm.resolve(config, pm)
    cm.validate(resolved)
    frozen = cm.freeze(resolved)

    # Use a buffer to suppress log noise in tests
    buffer = io.StringIO()
    logger = StructuredLogger(output=buffer)

    return WorkflowEngine(
        plugin_manager=pm,
        config=frozen,
        logger=logger,
        cache=CacheManager(),
    )


def test_full_pipeline_8_stages_all_succeed():
    engine = _setup_engine()
    ctx = engine.run(workflow_id="e2e-test", init_params={"gene": "EGFR", "disease": "NSCLC"})
    assert ctx.status == "COMPLETED"
    assert len(ctx.stages) == 8
    for stage in WorkflowEngine.STAGES:
        assert stage in ctx.stages, f"Missing stage: {stage}"
        assert ctx.stages[stage].status == "SUCCESS", f"Stage {stage} status: {ctx.stages[stage].status}"


def test_all_artifact_types_produced():
    engine = _setup_engine()
    ctx = engine.run(workflow_id="e2e-artifacts", init_params={})
    types = ctx.artifact_store.list_types()
    expected = [
        "AssessmentResult", "ProteinStructure", "PocketResult",
        "ScreeningResult", "DockingResult", "ADMETResult",
        "RankingResult", "ReportResult",
    ]
    for t in expected:
        assert t in types, f"Missing artifact type: {t}"


def test_workflow_context_has_required_fields():
    engine = _setup_engine()
    ctx = engine.run(workflow_id="e2e-context", init_params={})
    assert ctx.workflow_id == "e2e-context"
    assert ctx.run_id
    assert ctx.status == "COMPLETED"
    assert ctx.started_at is not None
    assert ctx.updated_at is not None
    assert isinstance(ctx.config, Config)


def test_two_workflows_produce_different_run_ids():
    engine = _setup_engine()
    ctx1 = engine.run(workflow_id="wf-a", init_params={})
    ctx2 = engine.run(workflow_id="wf-b", init_params={})
    assert ctx1.run_id != ctx2.run_id


def test_cache_stats_accessible():
    engine = _setup_engine()
    engine.run(workflow_id="wf-cache-1", init_params={})
    engine.run(workflow_id="wf-cache-2", init_params={})
    stats = engine._cache.stats()
    assert stats.total_entries >= 0


# -- Phase 2: Real plugin discovery tests --

def test_real_plugins_discovered():
    """Verify the 5 real plugins are discovered alongside null plugins."""
    from pathlib import Path
    from core.plugin_manager import PluginManager
    pm = PluginManager()
    metas = pm.discover(Path(__file__).parent.parent / "plugins")
    plugin_ids = {m.plugin_id for m in metas}
    assert "pdb" in plugin_ids, "StructurePlugin not discovered"
    assert "fpocket" in plugin_ids, "PocketPlugin not discovered"
    assert "graphdta" in plugin_ids, "ScreeningPlugin not discovered"
    assert "simple" in plugin_ids, "ADMETPlugin not discovered"
    assert "html" in plugin_ids, "ReportPlugin not discovered"
    assert "null" in plugin_ids, "NullPlugins not discovered"


def test_real_plugins_are_registered():
    """Verify all plugins can be registered without conflicts."""
    from pathlib import Path
    from core.plugin_manager import PluginManager
    pm = PluginManager()
    metas = pm.discover(Path(__file__).parent.parent / "plugins")
    for meta in metas:
        pm.register(meta.cls)
    assert len(pm.list_by_type("structure")) >= 2  # null + pdb
    assert len(pm.list_by_type("admet")) >= 2      # null + simple


def test_admet_plugin_run_standalone():
    """Run ADMETPlugin standalone with mock screening input."""
    from datetime import datetime
    from core.models import PluginInput, PluginResult
    from core.artifact import Artifact, ArtifactMeta
    from core.contracts import ScreeningResult, ScoredCompound
    from plugins.admet.simple import ADMETPlugin

    plugin = ADMETPlugin()
    plugin.initialize({"models": ["qed", "lipinski"]})

    compounds = [ScoredCompound("C001", "CCO", 0.9)]
    screening = ScreeningResult(ranked_compounds=compounds)
    mock_artifact = Artifact(
        "ScreeningResult",
        ArtifactMeta("id", "graphdta", "1.0", datetime.now(), "hash"),
        screening,
    )
    upstream = {"screening": PluginResult(status="SUCCESS", outputs={"ScreeningResult": mock_artifact})}
    pi = PluginInput(workflow_id="wf-admet-test", stage="admet", target=upstream, parameters={}, metadata={})

    result = plugin.run(pi)
    assert result.status == "SUCCESS"
    assert len(result.outputs["ADMETResult"].data.profiles) == 1
