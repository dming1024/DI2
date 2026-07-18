"""ReportPlugin — generates HTML/JSON pipeline report."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
import json
import logging

from core.plugin import BasePlugin
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta
from core.contracts import ReportResult

logger = logging.getLogger(__name__)


class ReportPlugin(BasePlugin):
    plugin_id = "html"
    plugin_name = "HTML/JSON Report Generator"
    plugin_version = "1.0.0"
    plugin_type = "report"
    supported_inputs = [
        "AssessmentResult", "ProteinStructure", "PocketResult",
        "ScreeningResult", "DockingResult", "ADMETResult", "RankingResult"
    ]
    supported_outputs = ["ReportResult"]

    def initialize(self, config: dict) -> None:
        self._format = config.get("format", "html")
        self._output_dir = config.get("output_dir", "./output")

    def validate(self, input: PluginInput) -> bool:
        return True

    def run(self, input: PluginInput) -> PluginResult:
        output_dir = Path(self._output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        report_data = {
            "workflow_id": input.workflow_id,
            "stages": {},
        }

        for stage_name, stage_result in input.target.items():
            stage_data = {
                "status": stage_result.status,
                "metrics": stage_result.metrics,
                "errors": stage_result.errors,
            }
            for art_type, art in stage_result.outputs.items():
                try:
                    stage_data[art_type] = _serialize_artifact_data(art.data)
                except Exception:
                    stage_data[art_type] = str(art.data)
            report_data["stages"][stage_name] = stage_data

        # Write JSON report
        report_path = output_dir / f"report_{input.workflow_id}.json"
        with open(report_path, "w") as f:
            json.dump(report_data, f, indent=2, default=str)

        # Generate simple HTML
        html_path = output_dir / f"report_{input.workflow_id}.html"
        html_content = _generate_html_report(report_data)
        with open(html_path, "w") as f:
            f.write(html_content)

        result = ReportResult(report_json=report_path, report_html=html_path)

        meta = ArtifactMeta(
            artifact_id=f"report-{input.workflow_id}",
            produced_by=self.plugin_id,
            plugin_version=self.plugin_version,
            created_at=datetime.now(),
            checksum="report-" + str(report_path.stat().st_size),
        )

        return PluginResult(
            status="SUCCESS",
            outputs={"ReportResult": Artifact("ReportResult", meta=meta, data=result)},
            metrics={"report_size_bytes": report_path.stat().st_size},
            logs=[f"Report written to {report_path}"],
        )

    def postprocess(self, result: PluginResult) -> PluginResult:
        return result


def _serialize_artifact_data(data) -> dict:
    """Convert contract dataclass to JSON-serializable dict."""
    if hasattr(data, "__dataclass_fields__"):
        result = {}
        for field_name in data.__dataclass_fields__:
            value = getattr(data, field_name)
            if isinstance(value, Path):
                result[field_name] = str(value)
            elif isinstance(value, list):
                result[field_name] = [
                    _serialize_artifact_data(item)
                    if hasattr(item, "__dataclass_fields__") else str(item)
                    for item in value
                ]
            else:
                result[field_name] = str(value)
        return result
    return {"value": str(data)}


def _generate_html_report(report_data: dict) -> str:
    """Generate a simple HTML report from pipeline data."""
    stages_html = ""
    for stage, data in report_data.get("stages", {}).items():
        status = data.get("status", "")
        color = {"SUCCESS": "green", "FAILED": "red", "SKIPPED": "gray"}.get(status, "black")
        stages_html += f"""
        <tr>
            <td>{stage}</td>
            <td style="color:{color}">{status}</td>
            <td>{data.get("metrics", {})}</td>
        </tr>"""

    return f"""<!DOCTYPE html>
<html>
<head><title>DI-2 Pipeline Report</title></head>
<body>
    <h1>DI-2 Pipeline Report</h1>
    <p>Workflow ID: {report_data.get("workflow_id")}</p>
    <table border="1">
        <tr><th>Stage</th><th>Status</th><th>Metrics</th></tr>
        {stages_html}
    </table>
</body>
</html>"""
