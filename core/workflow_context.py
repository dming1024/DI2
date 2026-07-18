"""WorkflowContext — the single runtime object for a workflow execution.

Plugins receive PluginInput (a view), not WorkflowContext directly.
Only the WorkflowEngine writes to WorkflowContext.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

from core.artifact import ArtifactStore
from core.cache import CacheManager
from core.config import Config
from core.logging import StructuredLogger
from core.models import PluginResult


@dataclass
class WorkflowContext:
    """Runtime state for one workflow execution.

    Holds all cross-cutting services (config, logger, cache, artifacts)
    and the accumulated stage results.

    Attributes:
        workflow_id: User-provided workflow identifier.
        run_id: Unique run identifier (UUID).
        status: RUNNING -> COMPLETED or FAILED.
        config: Frozen immutable configuration.
        logger: Event-based structured logger.
        cache: Compound-key cache for intermediate results.
        artifact_store: Registry of all produced artifacts.
        stages: Per-stage PluginResults, populated during execution.
        started_at: When the workflow began.
        updated_at: Last modification timestamp.
        metadata: Free-form runtime metadata.
    """

    workflow_id: str
    run_id: str
    config: Config
    logger: StructuredLogger
    cache: CacheManager
    artifact_store: ArtifactStore
    status: Literal["RUNNING", "COMPLETED", "FAILED"] = "RUNNING"
    stages: dict[str, PluginResult] = field(default_factory=dict)
    started_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    metadata: dict[str, Any] = field(default_factory=dict)
