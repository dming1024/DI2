"""Tests for ScreeningPlugin."""
from pathlib import Path
from datetime import datetime
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta
from core.contracts import StructureResult, ScreeningConfig
from plugins.screening.graphdta import ScreeningPlugin


def test_screening_plugin_metadata():
    plugin = ScreeningPlugin()
    assert plugin.plugin_id == "graphdta"
    assert plugin.plugin_type == "screening"
    assert "ScreeningResult" in plugin.supported_outputs


def test_screening_plugin_initialize():
    plugin = ScreeningPlugin()
    plugin.initialize({"mode": "zero_shot", "top_n": 100, "batch_size": 128})
    assert plugin._top_n == 100
    assert plugin._batch_size == 128


def test_screening_plugin_validate_no_structure():
    plugin = ScreeningPlugin()
    plugin.initialize({})
    pi = PluginInput(workflow_id="wf-1", stage="screening", target={}, parameters={}, metadata={})
    assert plugin.validate(pi) is False


def test_screening_plugin_validate_with_structure():
    plugin = ScreeningPlugin()
    plugin.initialize({})
    struct_data = StructureResult(
        pdb_path=Path("/tmp/test.pdb"),
        protein_sequence="MKFLILFNILV",
        source="pdb",
    )
    mock_artifact = Artifact(
        "ProteinStructure",
        ArtifactMeta("id", "pdb", "1.0", datetime.now(), "hash"),
        struct_data,
    )
    upstream = PluginResult(status="SUCCESS", outputs={"ProteinStructure": mock_artifact})
    pi = PluginInput(
        workflow_id="wf-1", stage="screening",
        target={"structure": upstream},
        parameters={}, metadata={},
    )
    assert plugin.validate(pi) is True


def test_screening_config_defaults():
    config = ScreeningConfig(mode="zero_shot")
    assert config.top_n == 500
    assert config.projection_dim == 256
