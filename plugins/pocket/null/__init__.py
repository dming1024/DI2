"""Null pocket plugin — no-op for framework testing."""
from __future__ import annotations
from datetime import datetime
from core.plugin import BasePlugin
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta


class NullPocketPlugin(BasePlugin):
    plugin_id = "null"
    plugin_name = "Null Pocket"
    plugin_version = "0.1.0"
    plugin_type = "pocket"
    supported_inputs = []
    supported_outputs = ["PocketResult"]

    def initialize(self, config: dict) -> None:
        pass

    def validate(self, input: PluginInput) -> bool:
        return True

    def run(self, input: PluginInput) -> PluginResult:
        meta = ArtifactMeta(
            artifact_id=f"null-pocket-{input.workflow_id}",
            produced_by=self.plugin_id,
            plugin_version=self.plugin_version,
            created_at=datetime.now(),
            checksum="null",
        )
        return PluginResult(
            status="SUCCESS",
            outputs={"PocketResult": Artifact("PocketResult", meta=meta, data={"pockets": []})},
            metrics={"count": 0},
            logs=["Null pocket completed"],
        )

    def postprocess(self, result: PluginResult) -> PluginResult:
        return result
