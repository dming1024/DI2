"""Null screening plugin — no-op for framework testing."""
from __future__ import annotations
from datetime import datetime
from core.plugin import BasePlugin
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta


class NullScreeningPlugin(BasePlugin):
    plugin_id = "null"
    plugin_name = "Null Screening"
    plugin_version = "0.1.0"
    plugin_type = "screening"
    supported_inputs = []
    supported_outputs = ["ScreeningResult"]

    def initialize(self, config: dict) -> None:
        pass

    def validate(self, input: PluginInput) -> bool:
        return True

    def run(self, input: PluginInput) -> PluginResult:
        meta = ArtifactMeta(
            artifact_id=f"null-screening-{input.workflow_id}",
            produced_by=self.plugin_id,
            plugin_version=self.plugin_version,
            created_at=datetime.now(),
            checksum="null",
        )
        return PluginResult(
            status="SUCCESS",
            outputs={"ScreeningResult": Artifact("ScreeningResult", meta=meta, data={"ranked": []})},
            metrics={"count": 0},
            logs=["Null screening completed"],
        )

    def postprocess(self, result: PluginResult) -> PluginResult:
        return result
