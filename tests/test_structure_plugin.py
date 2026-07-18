"""Tests for StructurePlugin."""
import pytest
from pathlib import Path
from datetime import datetime
from core.models import PluginInput
from core.contracts import StructureResult
from plugins.structure.pdb import StructurePlugin


def test_structure_plugin_metadata():
    plugin = StructurePlugin()
    assert plugin.plugin_id == "pdb"
    assert plugin.plugin_type == "structure"
    assert "ProteinStructure" in plugin.supported_outputs


def test_structure_plugin_initialize():
    plugin = StructurePlugin()
    plugin.initialize({"prefer_experimental": False, "max_resolution": 2.0})
    assert plugin._prefer_experimental is False
    assert plugin._max_resolution == 2.0


def test_structure_plugin_validate_with_gene():
    plugin = StructurePlugin()
    pi = PluginInput(workflow_id="wf-1", stage="structure", target={}, parameters={}, metadata={"gene": "EGFR"})
    assert plugin.validate(pi) is True


def test_structure_plugin_validate_no_gene():
    plugin = StructurePlugin()
    pi = PluginInput(workflow_id="wf-1", stage="structure", target={}, parameters={}, metadata={})
    assert plugin.validate(pi) is False
