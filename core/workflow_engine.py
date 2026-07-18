"""WorkflowEngine — executes the fixed 8-stage pipeline.

The engine orchestrates plugin execution: for each stage, it resolves
the configured plugin_id, instantiates the plugin, runs the full
lifecycle, and collects PluginResults into WorkflowContext.

The engine contains zero algorithm-specific code — it only knows
about Plugin Interface, Plugin Input/Output, and Artifacts.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from core.artifact import ArtifactStore
from core.cache import CacheManager
from core.config import Config
from core.logging import StructuredLogger
from core.models import PluginInput, PluginResult
from core.plugin import BasePlugin
from core.plugin_manager import PluginManager
from core.workflow_context import WorkflowContext


class WorkflowEngine:
    """Orchestrates the 8-stage drug discovery pipeline.

    Each stage is executed sequentially. For each stage:
    1. Resolve plugin_id from plugins.yaml
    2. Instantiate plugin via PluginManager
    3. Assemble PluginInput from upstream stage results
    4. Run full lifecycle: initialize -> validate -> run -> postprocess
    5. Store result in WorkflowContext

    On failure, applies the configured policy from workflow.yaml
    (abort, skip, or retry).
    """

    STAGES: tuple[str, ...] = (
        "assessment",
        "structure",
        "pocket",
        "screening",
        "docking",
        "admet",
        "ranking",
        "report",
    )

    def __init__(
        self,
        plugin_manager: PluginManager,
        config: Config,
        logger: StructuredLogger,
        cache: CacheManager,
    ) -> None:
        self._pm = plugin_manager
        self._config = config
        self._logger = logger
        self._cache = cache

    def run(
        self, workflow_id: str, init_params: dict[str, Any]
    ) -> WorkflowContext:
        """Execute the full 8-stage workflow.

        Args:
            workflow_id: User-provided workflow identifier.
            init_params: Initial parameters (gene_symbol, disease, etc.).

        Returns:
            WorkflowContext with all stage results and artifacts.
        """
        run_id = str(uuid.uuid4())[:8]
        artifact_store = ArtifactStore()

        ctx = WorkflowContext(
            workflow_id=workflow_id,
            run_id=run_id,
            config=self._config,
            logger=self._logger,
            cache=self._cache,
            artifact_store=artifact_store,
        )

        self._logger.info(
            "WORKFLOW_STARTED",
            stage="__workflow__",
            plugin_id="__engine__",
            payload={"workflow_id": workflow_id, "run_id": run_id},
        )

        plugins_cfg = self._config.get("plugins", {}).get("stages", {})
        failure_policy = self._config.get("workflow", {}).get("failure_policy", {})

        for stage in self.STAGES:
            ctx.updated_at = datetime.now()
            stage_cfg = plugins_cfg.get(stage, {})
            plugin_id = stage_cfg.get("plugin_id")

            if not plugin_id:
                self._logger.warning(
                    "STAGE_SKIPPED",
                    stage=stage,
                    plugin_id="null",
                    payload={"reason": "no_plugin_configured"},
                )
                continue

            self._logger.info(
                "STAGE_STARTED",
                stage=stage,
                plugin_id=plugin_id,
            )

            try:
                plugin = self._pm.get(self._resolve_plugin_type(stage), plugin_id)
                self._logger.info(
                    "PLUGIN_INITIALIZED",
                    stage=stage,
                    plugin_id=plugin_id,
                    plugin_version=plugin.plugin_version,
                )

                plugin.initialize(stage_cfg.get("config", {}))

                # Assemble input: collect all upstream PluginResults
                input_target = dict(ctx.stages)
                plugin_input = PluginInput(
                    workflow_id=workflow_id,
                    stage=stage,
                    target=input_target,
                    parameters=stage_cfg.get("config", {}),
                    metadata={"run_id": run_id, **init_params},
                )

                if not plugin.validate(plugin_input):
                    self._logger.warning(
                        "STAGE_SKIPPED",
                        stage=stage,
                        plugin_id=plugin_id,
                        payload={"reason": "plugin_validate_returned_false"},
                    )
                    continue

                result = plugin.run(plugin_input)
                result = plugin.postprocess(result)

                ctx.stages[stage] = result
                # Register artifacts
                for artifact_type, artifact in result.outputs.items():
                    artifact_store.put(stage, artifact)

                self._logger.info(
                    "PLUGIN_FINISHED",
                    stage=stage,
                    plugin_id=plugin_id,
                    plugin_version=plugin.plugin_version,
                    payload={
                        "status": result.status,
                        "metrics": result.metrics,
                    },
                )

                if result.status == "FAILED":
                    policy = failure_policy.get(
                        stage,
                        self._config.get("global", {}).get("default_policy", "abort"),
                    )
                    self._logger.error(
                        "PLUGIN_ERROR",
                        stage=stage,
                        plugin_id=plugin_id,
                        payload={
                            "errors": result.errors,
                            "policy": policy,
                        },
                    )
                    if policy == "abort":
                        ctx.status = "FAILED"
                        self._logger.error(
                            "WORKFLOW_FAILED",
                            stage="__workflow__",
                            plugin_id="__engine__",
                            payload={
                                "failed_stage": stage,
                                "workflow_id": workflow_id,
                            },
                        )
                        return ctx
                    elif policy == "skip":
                        continue

            except Exception as e:
                policy = failure_policy.get(stage, "abort")
                self._logger.error(
                    "PLUGIN_ERROR",
                    stage=stage,
                    plugin_id=plugin_id,
                    payload={"error": str(e), "policy": policy},
                )
                if policy == "abort":
                    ctx.status = "FAILED"
                    self._logger.error(
                        "WORKFLOW_FAILED",
                        stage="__workflow__",
                        plugin_id="__engine__",
                        payload={"failed_stage": stage},
                    )
                    return ctx

        ctx.status = "COMPLETED"
        ctx.updated_at = datetime.now()
        self._logger.info(
            "WORKFLOW_COMPLETED",
            stage="__workflow__",
            plugin_id="__engine__",
            payload={
                "workflow_id": workflow_id,
                "completed_stages": len(ctx.stages),
            },
        )
        return ctx

    def _resolve_plugin_type(self, stage: str) -> str:
        """Map a stage name to its plugin_type."""
        return stage
