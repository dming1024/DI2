"""Tests for DockingPlugin."""
from core.models import PluginInput
from plugins.docking.vina import DockingPlugin


def test_docking_plugin_metadata():
    plugin = DockingPlugin()
    assert plugin.plugin_id == "vina"
    assert plugin.plugin_type == "docking"
    assert "DockingResult" in plugin.supported_outputs


def test_docking_plugin_initialize():
    plugin = DockingPlugin()
    plugin.initialize({"exhaustiveness": 16, "top_n": 50})
    assert plugin._exhaustiveness == 16
    assert plugin._top_n == 50


def test_docking_plugin_validate_empty():
    plugin = DockingPlugin()
    pi = PluginInput(workflow_id="wf-1", stage="docking", target={}, parameters={}, metadata={})
    assert plugin.validate(pi) is False
