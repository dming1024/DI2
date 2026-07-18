"""Tests for ADMETPlugin."""
from datetime import datetime
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta
from core.contracts import ScreeningResult, ScoredCompound
from plugins.admet.simple import ADMETPlugin, _compute_qed, _check_lipinski
from rdkit import Chem


def test_admet_plugin_metadata():
    plugin = ADMETPlugin()
    assert plugin.plugin_id == "simple"
    assert plugin.plugin_type == "admet"


def test_qed_computation():
    mol = Chem.MolFromSmiles("CCO")
    qed = _compute_qed(mol)
    assert 0.0 <= qed <= 1.0


def test_lipinski_pass():
    mol = Chem.MolFromSmiles("CCO")
    lp_pass, violations, details = _check_lipinski(mol)
    assert lp_pass is True
    assert violations == 0


def test_lipinski_fail_high_mw():
    mol = Chem.MolFromSmiles("C" * 80 + "O")
    lp_pass, violations, details = _check_lipinski(mol)
    assert violations >= 1


def test_admet_run_with_mock_screening():
    plugin = ADMETPlugin()
    plugin.initialize({"models": ["qed", "lipinski"]})

    compounds = [
        ScoredCompound(compound_id="C001", smiles="CCO", ai_score=0.9),
        ScoredCompound(compound_id="C002", smiles="CCN", ai_score=0.8),
    ]
    screening = ScreeningResult(ranked_compounds=compounds)
    mock_artifact = Artifact(
        "ScreeningResult",
        ArtifactMeta("id", "graphdta", "1.0", datetime.now(), "hash"),
        screening,
    )
    upstream = PluginResult(status="SUCCESS", outputs={"ScreeningResult": mock_artifact})
    pi = PluginInput(
        workflow_id="wf-1", stage="admet",
        target={"screening": upstream},
        parameters={}, metadata={},
    )

    result = plugin.run(pi)
    assert result.status == "SUCCESS"
    admet_artifact = result.outputs.get("ADMETResult")
    assert admet_artifact is not None
    assert len(admet_artifact.data.profiles) == 2
