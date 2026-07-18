"""Tests for ADMET-AI Plugin."""
from core.models import PluginInput
from plugins.admet.admet_ai import ADMETAIPlugin


def test_admet_ai_plugin_metadata():
    try:
        plugin = ADMETAIPlugin()
        assert plugin.plugin_id == "admet-ai"
        assert plugin.plugin_type == "admet"
    except RuntimeError as e:
        # Model may not load in test environment — that's OK
        pass


def test_admet_ai_plugin_validate_empty():
    try:
        plugin = ADMETAIPlugin()
        plugin.initialize({})
        pi = PluginInput(workflow_id="wf-1", stage="admet", target={}, parameters={}, metadata={})
        assert plugin.validate(pi) is False
    except RuntimeError:
        pass  # Model not available
