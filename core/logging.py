"""StructuredLogger — event-based JSON logging.

Every log entry is a JSON object with: event, timestamp, workflow_id,
run_id, stage, plugin_id, level, and an optional payload dict.
The `event` field carries semantic meaning (e.g., "PLUGIN_FINISHED").
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from typing import Any, Optional, TextIO


class StructuredLogger:
    """Event-based structured JSON logger for DI-2 workflows.

    Use the `log()` method directly, or convenience methods:
    debug(), info(), warning(), error().
    """

    def __init__(
        self,
        output: TextIO = sys.stdout,
        workflow_id: str = "",
        run_id: str = "",
        default_stage: str = "",
        default_plugin_id: str = "",
    ) -> None:
        self._output = output
        self._workflow_id = workflow_id
        self._run_id = run_id
        self._default_stage = default_stage
        self._default_plugin_id = default_plugin_id

    # -- Convenience methods --

    def debug(self, event: str, **kwargs: Any) -> None:
        self.log(event, "DEBUG", **kwargs)

    def info(self, event: str, **kwargs: Any) -> None:
        self.log(event, "INFO", **kwargs)

    def warning(self, event: str, **kwargs: Any) -> None:
        self.log(event, "WARNING", **kwargs)

    def error(self, event: str, **kwargs: Any) -> None:
        self.log(event, "ERROR", **kwargs)

    # -- Core log method --

    def log(
        self,
        event: str,
        level: str,
        payload: Optional[dict[str, Any]] = None,
        stage: Optional[str] = None,
        plugin_id: Optional[str] = None,
        plugin_version: Optional[str] = None,
        **extra: Any,
    ) -> None:
        """Emit a structured log entry as a JSON line.

        Args:
            event: Semantic event name (e.g., "STAGE_STARTED").
            level: One of DEBUG, INFO, WARNING, ERROR.
            payload: Optional structured data for the event.
            stage: Override default stage.
            plugin_id: Override default plugin_id.
            plugin_version: Plugin version string.
            **extra: Additional fields merged into the log entry.
        """
        entry: dict[str, Any] = {
            "event": event,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "workflow_id": self._workflow_id,
            "run_id": self._run_id,
            "stage": stage if stage is not None else self._default_stage,
            "plugin_id": plugin_id if plugin_id is not None else self._default_plugin_id,
            "level": level,
        }
        if plugin_version:
            entry["plugin_version"] = plugin_version
        if payload:
            entry["payload"] = payload
        entry.update(extra)
        self._output.write(json.dumps(entry, default=str) + "\n")
