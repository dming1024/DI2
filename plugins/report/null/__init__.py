"""Null report plugin — no-op for framework testing."""
from __future__ import annotations
from datetime import datetime
from core.plugin import BasePlugin
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta


class NullReportPlugin(BasePlugin):
    plugin_id = "null"
    plugin_name = "Null Report"
    plugin_version = "0.1.0"
    plugin_type = "report"
    supported_inputs = []
    supported_outputs = ["ReportResult"]

    def initialize(self, config: dict) -> None:
        pass

    def validate(self, input: PluginInput) -> bool:
        return True

    def run(self, input: PluginInput) -> PluginResult:
        meta = ArtifactMeta(
            artifact_id=f"null-report-{input.workflow_id}",
            produced_by=self.plugin_id,
            plugin_version=self.plugin_version,
            created_at=datetime.now(),
            checksum="null",
        )
        return PluginResult(
            status="SUCCESS",
            outputs={"ReportResult": Artifact("ReportResult", meta=meta, data={"summary": "null report"})},
            metrics={"score": 0.0},
            logs=["Null report completed"],
        )

    def postprocess(self, result: PluginResult) -> PluginResult:
        return result
