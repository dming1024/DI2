"""Tests for RankingPlugin."""
from core.models import PluginInput
from plugins.ranking.weighted import RankingPlugin


def test_ranking_plugin_metadata():
    plugin = RankingPlugin()
    assert plugin.plugin_id == "weighted"
    assert plugin.plugin_type == "ranking"
    assert "RankingResult" in plugin.supported_outputs


def test_ranking_plugin_initialize():
    plugin = RankingPlugin()
    plugin.initialize({"weights": {"ai_score": 0.5, "dock_score": 0.5}})
    assert plugin._weights["ai_score"] == 0.5


def test_ranking_plugin_validate_empty():
    plugin = RankingPlugin()
    pi = PluginInput(workflow_id="wf-1", stage="ranking", target={}, parameters={}, metadata={})
    assert plugin.validate(pi) is False
