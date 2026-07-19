"""Tests for ReportPlugin (v2.0 professional report)."""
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
    assert plugin.plugin_version == "2.0.0"


def test_report_plugin_always_validates():
    plugin = ReportPlugin()
    pi = PluginInput(workflow_id="wf-1", stage="report", target={}, parameters={}, metadata={})
    assert plugin.validate(pi) is True


def test_report_generates_output_structure():
    plugin = ReportPlugin()
    plugin.initialize({"output_dir": "/tmp/di2-test-report-v2"})

    compounds = [ScoredCompound("C001", "CCO", 0.9)]
    screening = ScreeningResult(ranked_compounds=compounds)
    mock_artifact = Artifact(
        "ScreeningResult",
        ArtifactMeta("id", "graphdta", "1.0", datetime.now(), "hash"),
        screening,
    )
    upstream = {"screening": PluginResult(status="SUCCESS", outputs={"ScreeningResult": mock_artifact})}
    pi = PluginInput(workflow_id="wf-test-v2", stage="report", target=upstream, parameters={}, metadata={"gene": "EGFR"})

    result = plugin.run(pi)
    assert result.status == "SUCCESS"
    rpt_artifact = result.outputs["ReportResult"]
    assert rpt_artifact.data.report_json.exists()
    assert rpt_artifact.data.report_html.exists()

    # Check full directory structure
    base = Path("/tmp/di2-test-report-v2/wf-test-v2")
    assert (base / "report" / "Discovery_Report.html").exists()
    assert (base / "report" / "report.json").exists()
    assert (base / "artifacts").exists()
    assert (base / "metadata" / "provenance.json").exists()
    assert (base / "metadata" / "manifest.json").exists()
    assert (base / "metadata" / "metrics.json").exists()
    assert (base / "config").exists()
