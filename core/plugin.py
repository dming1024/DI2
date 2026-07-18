"""BasePlugin — the abstract base class all plugins must implement.

PluginMeta carries discovery-time metadata without instantiating the plugin.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Type

from core.models import PluginInput, PluginResult


@dataclass(frozen=True)
class PluginMeta:
    """Discovery-time metadata for a plugin — no instantiation needed."""

    plugin_id: str
    plugin_name: str
    plugin_version: str
    plugin_type: str  # "screening" | "docking" | "admet" | ...
    supported_inputs: list[str]
    supported_outputs: list[str]
    cls: Type["BasePlugin"]


class BasePlugin(ABC):
    """Abstract base class for all DI-2 plugins.

    Subclasses must declare class-level metadata and implement
    the full lifecycle: initialize → validate → run → postprocess.
    cleanup() defaults to a no-op.

    Rules:
    - Plugins never call other plugins.
    - All input comes from PluginInput.target.
    - All output goes into PluginResult as typed Artifacts.
    """

    # --- Metadata (class attributes, must be set on subclasses) ---
    plugin_id: str = ""
    plugin_name: str = ""
    plugin_version: str = ""
    plugin_type: str = ""
    supported_inputs: list[str] = []
    supported_outputs: list[str] = []

    # --- Lifecycle ---

    @abstractmethod
    def initialize(self, config: dict[str, Any]) -> None:
        """Called once before validate/run. Receives plugin-level config."""
        ...

    @abstractmethod
    def validate(self, input: PluginInput) -> bool:
        """Check that the plugin can accept this input. Return False to skip."""
        ...

    @abstractmethod
    def run(self, input: PluginInput) -> PluginResult:
        """Execute the plugin's algorithm. Must not mutate input."""
        ...

    @abstractmethod
    def postprocess(self, result: PluginResult) -> PluginResult:
        """Post-process the result (normalization, enrichment, etc.)."""
        ...

    def cleanup(self) -> None:
        """Release resources. Called once after the workflow completes.

        Default no-op. Subclasses that allocate resources (file handles,
        GPU memory, subprocesses) should override this.
        """
        pass
