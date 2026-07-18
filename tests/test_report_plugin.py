"""Tests for ReportPlugin."""
from datetime import datetime
from pathlib import Path
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta
from core.contracts import ScreeningResult, ScoredCompound
from plugins.report.html import ReportPlugin


def test_report_plugin_metadata():
    plugin = ReportPlugin()
    assert plugin.plugin_id == "html"
    assert plugin.plugin_type == "report"


def test_report_plugin_always_validates():
    plugin = ReportPlugin()
    pi = PluginInput(workflow_id="wf-1", stage="report", target={}, parameters={}, metadata={})
    assert plugin.validate(pi) is True


def test_report_generates_json_and_html():
    plugin = ReportPlugin()
    plugin.initialize({"output_dir": "/tmp/di2-test-report"})

    compounds = [ScoredCompound("C001", "CCO", 0.9)]
    screening = ScreeningResult(ranked_compounds=compounds)
    mock_artifact = Artifact(
        "ScreeningResult",
        ArtifactMeta("id", "graphdta", "1.0", datetime.now(), "hash"),
        screening,
    )
    upstream = {"screening": PluginResult(status="SUCCESS", outputs={"ScreeningResult": mock_artifact})}
    pi = PluginInput(workflow_id="wf-test-rpt", stage="report", target=upstream, parameters={}, metadata={})

    result = plugin.run(pi)
    assert result.status == "SUCCESS"
    rpt_artifact = result.outputs["ReportResult"]
    assert rpt_artifact.data.report_json.exists()
    assert rpt_artifact.data.report_html.exists()
