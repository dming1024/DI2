"""Tests for StructuredLogger."""
import io
import json
from core.logging import StructuredLogger


def test_log_emits_json_with_event_field():
    buffer = io.StringIO()
    logger = StructuredLogger(
        output=buffer,
        workflow_id="wf-test",
        run_id="run-test",
        default_stage="assessment",
        default_plugin_id="null",
    )
    logger.info("STAGE_STARTED", payload={"stage": "assessment"})
    output = buffer.getvalue().strip()
    entry = json.loads(output)
    assert entry["event"] == "STAGE_STARTED"
    assert entry["workflow_id"] == "wf-test"
    assert entry["run_id"] == "run-test"
    assert entry["stage"] == "assessment"
    assert entry["plugin_id"] == "null"
    assert entry["level"] == "INFO"
    assert entry["payload"] == {"stage": "assessment"}


def test_log_includes_timestamp():
    buffer = io.StringIO()
    logger = StructuredLogger(
        output=buffer,
        workflow_id="wf-test",
        run_id="run-test",
        default_stage="screening",
        default_plugin_id="graphdta",
    )
    logger.error("PLUGIN_ERROR", payload={"error": "OOM"})
    entry = json.loads(buffer.getvalue().strip())
    assert "timestamp" in entry
    assert entry["level"] == "ERROR"
    assert entry["event"] == "PLUGIN_ERROR"


def test_log_override_stage_and_plugin():
    buffer = io.StringIO()
    logger = StructuredLogger(
        output=buffer,
        workflow_id="wf-test",
        run_id="run-test",
        default_stage="assessment",
        default_plugin_id="null",
    )
    logger.info("PLUGIN_FINISHED", stage="docking", plugin_id="vina", payload={"duration": 10.5})
    entry = json.loads(buffer.getvalue().strip())
    assert entry["stage"] == "docking"
    assert entry["plugin_id"] == "vina"
    assert entry["payload"]["duration"] == 10.5


def test_debug_warning_convenience_methods():
    buffer = io.StringIO()
    logger = StructuredLogger(
        output=buffer, workflow_id="wf-test", run_id="run-test",
        default_stage="", default_plugin_id="",
    )
    logger.debug("CACHE_HIT")
    logger.warning("CACHE_MISS")

    lines = buffer.getvalue().strip().split("\n")
    assert json.loads(lines[0])["level"] == "DEBUG"
    assert json.loads(lines[1])["level"] == "WARNING"
