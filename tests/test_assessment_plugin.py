"""Tests for AssessmentPlugin."""
from core.models import PluginInput
from plugins.assessment.sample import AssessmentPlugin


def test_assessment_plugin_metadata():
    plugin = AssessmentPlugin()
    assert plugin.plugin_id == "sample"
    assert plugin.plugin_type == "assessment"


def test_assessment_plugin_validate():
    plugin = AssessmentPlugin()
    plugin.initialize({})
    pi = PluginInput(workflow_id="wf-1", stage="assessment", target={}, parameters={}, metadata={"gene": "EGFR"})
    assert plugin.validate(pi) is True


def test_assessment_run_egfr():
    plugin = AssessmentPlugin()
    plugin.initialize({})
    pi = PluginInput(workflow_id="wf-1", stage="assessment", target={}, parameters={}, metadata={"gene": "EGFR", "disease": "NSCLC"})
    result = plugin.run(pi)
    assert result.status == "SUCCESS"
    art = result.outputs.get("AssessmentResult")
    assert art is not None
