"""Plugin I/O models — PluginInput and PluginResult.

These are the only data types that flow between the WorkflowEngine
and Plugin implementations. All plugin data is carried as typed
Artifact objects inside PluginResult.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from core.artifact import Artifact


@dataclass(frozen=True)
class PluginInput:
    """Input provided to a plugin by the WorkflowEngine.

    Attributes:
        workflow_id: Unique identifier for the workflow run.
        stage: Current stage name (e.g., "screening").
        target: All upstream stage results, keyed by stage name.
        parameters: Plugin-level configuration from plugins.yaml.
        metadata: Runtime context (run_id, timestamps, etc.).
    """

    workflow_id: str
    stage: str
    target: dict[str, "PluginResult"]  # Forward ref for circular import
    parameters: dict[str, Any]
    metadata: dict[str, Any]


@dataclass(frozen=True)
class PluginResult:
    """Result returned by a plugin after executing a stage.

    Attributes:
        status: SUCCESS, FAILED, or SKIPPED.
        outputs: Produced artifacts, keyed by artifact_type.
        metrics: Performance/quality measurements.
        errors: Error messages when status is FAILED.
        metadata: Plugin-added context (version, timing, etc.).
        logs: Human-readable log lines from plugin execution.
    """

    status: Literal["SUCCESS", "FAILED", "SKIPPED"]
    outputs: dict[str, Artifact] = field(default_factory=dict)
    metrics: dict[str, float] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    logs: list[str] = field(default_factory=list)
