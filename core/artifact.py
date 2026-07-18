"""Artifact model — the sole data currency flowing between plugins.

Every Artifact carries provenance metadata: who produced it, when,
with which plugin version, and a checksum for integrity validation.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Optional


@dataclass(frozen=True)
class ArtifactMeta:
    """Provenance metadata for an Artifact."""

    artifact_id: str
    produced_by: str  # plugin_id of the producing plugin
    plugin_version: str
    created_at: datetime
    checksum: str  # SHA256 of serialized data
    ttl: Optional[timedelta] = None  # Expiration hint


@dataclass(frozen=True)
class Artifact:
    """An immutable, typed data object produced by a plugin.

    Plugins consume artifacts by artifact_type, never by knowing
    which plugin produced them.
    """

    artifact_type: str  # "ProteinStructure" | "ScreeningResult" | ...
    meta: ArtifactMeta
    data: Any  # Typed business data


class ArtifactStore:
    """In-memory registry of all artifacts produced during a workflow run.

    Keyed by stage name and artifact_type for fast lookup.
    """

    def __init__(self) -> None:
        self._by_stage: dict[str, dict[str, Artifact]] = {}
        self._by_type: dict[str, Artifact] = {}

    def put(self, stage: str, artifact: Artifact) -> None:
        """Register an artifact produced by a stage."""
        self._by_stage.setdefault(stage, {})[artifact.artifact_type] = artifact
        self._by_type[artifact.artifact_type] = artifact

    def get(self, artifact_type: str) -> Optional[Artifact]:
        """Retrieve an artifact by its type."""
        return self._by_type.get(artifact_type)

    def get_by_stage(self, stage: str) -> dict[str, Artifact]:
        """Return all artifacts produced by a given stage."""
        return dict(self._by_stage.get(stage, {}))

    def list_types(self) -> list[str]:
        """List all artifact types currently stored."""
        return list(self._by_type.keys())
