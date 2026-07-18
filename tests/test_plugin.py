"""Tests for BasePlugin and PluginMeta."""
import pytest
from datetime import datetime
from core.artifact import Artifact, ArtifactMeta
from core.models import PluginInput, PluginResult
from core.plugin import BasePlugin, PluginMeta


class NullPlugin(BasePlugin):
    """Concrete plugin for testing — does nothing, returns success."""
    plugin_id: str = "null"
    plugin_name: str = "Null Plugin"
    plugin_version: str = "0.1.0"
    plugin_type: str = "test"
    supported_inputs: list[str] = []
    supported_outputs: list[str] = ["NullResult"]

    def initialize(self, config: dict) -> None:
        self._initialized = True

    def validate(self, input: PluginInput) -> bool:
        return True

    def run(self, input: PluginInput) -> PluginResult:
        meta = ArtifactMeta(
            artifact_id="null-001",
            produced_by=self.plugin_id,
            plugin_version=self.plugin_version,
            created_at=datetime.now(),
            checksum="null",
        )
        return PluginResult(
            status="SUCCESS",
            outputs={"NullResult": Artifact("NullResult", meta=meta, data={"ok": True})},
            metrics={"elapsed": 0.0},
            logs=["null plugin executed"],
        )

    def postprocess(self, result: PluginResult) -> PluginResult:
        return result


def test_base_plugin_cannot_be_instantiated():
    with pytest.raises(TypeError):
        BasePlugin()


def test_concrete_plugin_instantiation():
    plugin = NullPlugin()
    assert plugin.plugin_id == "null"
    assert plugin.plugin_name == "Null Plugin"
    assert plugin.plugin_version == "0.1.0"
    assert plugin.plugin_type == "test"


def test_plugin_lifecycle():
    plugin = NullPlugin()
    plugin.initialize({})
    assert plugin._initialized is True

    pi = PluginInput(workflow_id="wf-1", stage="test", target={}, parameters={}, metadata={})
    assert plugin.validate(pi) is True

    result = plugin.run(pi)
    assert result.status == "SUCCESS"
    assert "NullResult" in result.outputs

    post = plugin.postprocess(result)
    assert post.status == "SUCCESS"

    plugin.cleanup()  # Should not raise


def test_plugin_meta_creation():
    meta = PluginMeta(
        plugin_id="null",
        plugin_name="Null Plugin",
        plugin_version="0.1.0",
        plugin_type="test",
        supported_inputs=[],
        supported_outputs=["NullResult"],
        cls=NullPlugin,
    )
    assert meta.plugin_id == "null"
    assert meta.cls is NullPlugin


def test_plugin_meta_is_frozen():
    from dataclasses import FrozenInstanceError
    meta = PluginMeta(
        plugin_id="null", plugin_name="N", plugin_version="1.0",
        plugin_type="test", supported_inputs=[], supported_outputs=[], cls=NullPlugin,
    )
    with pytest.raises(FrozenInstanceError):
        meta.plugin_id = "changed"
