"""Tests for PocketPlugin."""
from unittest.mock import patch, MagicMock
from pathlib import Path
from datetime import datetime
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta
from core.contracts import StructureResult, Pocket, PocketResult
from plugins.pocket.fpocket import PocketPlugin


def test_pocket_plugin_metadata():
    plugin = PocketPlugin()
    assert plugin.plugin_id == "fpocket"
    assert plugin.plugin_type == "pocket"


def test_pocket_plugin_initialize():
    plugin = PocketPlugin()
    plugin.initialize({"top_pockets": 5})
    assert plugin._top_pockets == 5


def test_pocket_plugin_fallback_default_pocket():
    """When fpocket fails, returns a default pocket."""
    plugin = PocketPlugin()
    plugin.initialize({"top_pockets": 3})

    struct_data = StructureResult(
        pdb_path=Path("/nonexistent/test.pdb"),
        protein_sequence="MKFLILFNILV",
        source="pdb",
    )
    mock_artifact = Artifact(
        artifact_type="ProteinStructure",
        meta=ArtifactMeta("id", "pdb", "1.0", datetime.now(), "hash"),
        data=struct_data,
    )
    upstream = PluginResult(status="SUCCESS", outputs={"ProteinStructure": mock_artifact})
    pi = PluginInput(
        workflow_id="wf-1", stage="pocket",
        target={"structure": upstream},
        parameters={}, metadata={},
    )

    result = plugin.run(pi)
    assert result.status == "SUCCESS"
    pocket_artifact = result.outputs.get("PocketResult")
    assert pocket_artifact is not None
    assert len(pocket_artifact.data.pockets) >= 1
