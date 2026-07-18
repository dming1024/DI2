"""Null assessment plugin — no-op for framework testing."""
from __future__ import annotations
from datetime import datetime
from core.plugin import BasePlugin
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta


class NullAssessmentPlugin(BasePlugin):
    plugin_id = "null"
    plugin_name = "Null Assessment"
    plugin_version = "0.1.0"
    plugin_type = "assessment"
    supported_inputs = []
    supported_outputs = ["AssessmentResult"]

    def initialize(self, config: dict) -> None:
        pass

    def validate(self, input: PluginInput) -> bool:
        return True

    def run(self, input: PluginInput) -> PluginResult:
        meta = ArtifactMeta(
            artifact_id=f"null-assess-{input.workflow_id}",
            produced_by=self.plugin_id,
            plugin_version=self.plugin_version,
            created_at=datetime.now(),
            checksum="null",
        )
        return PluginResult(
            status="SUCCESS",
            outputs={"AssessmentResult": Artifact("AssessmentResult", meta=meta, data={"grade": "A"})},
            metrics={"score": 85.0},
            logs=["Null assessment completed"],
        )

    def postprocess(self, result: PluginResult) -> PluginResult:
        return result
