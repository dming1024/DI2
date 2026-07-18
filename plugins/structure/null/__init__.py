"""Null structure plugin — no-op for framework testing."""
from __future__ import annotations
from datetime import datetime
from core.plugin import BasePlugin
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta


class NullStructurePlugin(BasePlugin):
    plugin_id = "null"
    plugin_name = "Null Structure"
    plugin_version = "0.1.0"
    plugin_type = "structure"
    supported_inputs = []
    supported_outputs = ["ProteinStructure"]

    def initialize(self, config: dict) -> None:
        pass

    def validate(self, input: PluginInput) -> bool:
        return True

    def run(self, input: PluginInput) -> PluginResult:
        meta = ArtifactMeta(
            artifact_id=f"null-structure-{input.workflow_id}",
            produced_by=self.plugin_id,
            plugin_version=self.plugin_version,
            created_at=datetime.now(),
            checksum="null",
        )
        return PluginResult(
            status="SUCCESS",
            outputs={"ProteinStructure": Artifact("ProteinStructure", meta=meta, data={"pdb_id": "NULL"})},
            metrics={"score": 0.0},
            logs=["Null structure completed"],
        )

    def postprocess(self, result: PluginResult) -> PluginResult:
        return result
