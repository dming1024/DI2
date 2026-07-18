"""ADMETPlugin — simplified rule-based ADMET filtering via RDKit."""
from __future__ import annotations

from datetime import datetime
import logging

from rdkit import Chem
from rdkit.Chem import Descriptors, QED, rdMolDescriptors

from core.plugin import BasePlugin
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta
from core.contracts import ADMETResult, ADMETCompoundProfile

logger = logging.getLogger(__name__)

# PAINS substructure SMARTS patterns (simplified subset)
_PAINS_SMARTS = [
    "O=C(NN=Cc1ccccc1)c2ccccc2",
    "O=C1C(=O)N(c2ccccc2)c3ccccc13",
    "C=C(C=O)c1ccccc1",
    "C1=CC=C(C=C1)S(=O)(=O)N",
    "O=C(Nc1ccccc1)c2ccc(N)cc2",
]


def _compute_qed(mol: Chem.Mol) -> float:
    return float(QED.qed(mol))


def _compute_sa_score(mol: Chem.Mol) -> float:
    mw = Descriptors.MolWt(mol)
    rot_bonds = rdMolDescriptors.CalcNumRotatableBonds(mol)
    rings = rdMolDescriptors.CalcNumRings(mol)
    sa = (mw / 100.0) + rot_bonds * 0.5 + rings * 0.3
    return round(min(max(sa, 1.0), 10.0), 1)


def _check_lipinski(mol: Chem.Mol) -> tuple:
    mw = Descriptors.MolWt(mol)
    logp = Descriptors.MolLogP(mol)
    hbd = rdMolDescriptors.CalcNumHBD(mol)
    hba = rdMolDescriptors.CalcNumHBA(mol)
    violations = 0
    if mw > 500: violations += 1
    if logp > 5: violations += 1
    if hbd > 5: violations += 1
    if hba > 10: violations += 1
    details = {"molecular_weight": mw, "logp": logp, "hbd": hbd, "hba": hba}
    return (violations <= 1, violations, details)


def _check_pains(mol: Chem.Mol) -> bool:
    for pattern in _PAINS_SMARTS:
        pat = Chem.MolFromSmarts(pattern)
        if pat and mol.HasSubstructMatch(pat):
            return True
    return False


class ADMETPlugin(BasePlugin):
    plugin_id = "simple"
    plugin_name = "Simple Rule-Based ADMET Filter"
    plugin_version = "1.0.0"
    plugin_type = "admet"
    supported_inputs = ["ScreeningResult"]
    supported_outputs = ["ADMETResult"]

    def initialize(self, config: dict) -> None:
        self._models = config.get("models", ["qed", "sa_score", "lipinski", "pains"])

    def validate(self, input: PluginInput) -> bool:
        if "screening" not in input.target:
            return False
        return "ScreeningResult" in input.target["screening"].outputs

    def run(self, input: PluginInput) -> PluginResult:
        screening_artifact = input.target["screening"].outputs["ScreeningResult"]
        screening_data = screening_artifact.data
        compounds = screening_data.ranked_compounds

        profiles = []
        risk_flags = []

        for c in compounds:
            mol = Chem.MolFromSmiles(c.smiles)
            if mol is None:
                continue

            qed_val = _compute_qed(mol) if "qed" in self._models else 0.0
            sa_val = _compute_sa_score(mol) if "sa_score" in self._models else 0.0
            lp_pass, lp_viol, lp_det = (True, 0, {}) if "lipinski" not in self._models else _check_lipinski(mol)
            pains = _check_pains(mol) if "pains" in self._models else False

            profile = ADMETCompoundProfile(
                compound_id=c.compound_id,
                smiles=c.smiles,
                qed=qed_val,
                sa_score=sa_val,
                lipinski_pass=lp_pass,
                lipinski_violations=lp_viol,
                pains_flag=pains,
                molecular_weight=lp_det.get("molecular_weight", 0.0),
                logp=lp_det.get("logp", 0.0),
                hbd=lp_det.get("hbd", 0),
                hba=lp_det.get("hba", 0),
            )
            profiles.append(profile)

            if not lp_pass:
                risk_flags.append(f"{c.compound_id}: Lipinski violations ({lp_viol})")
            if pains:
                risk_flags.append(f"{c.compound_id}: PAINS filter hit")

        result = ADMETResult(
            profiles=profiles,
            risk_flags=risk_flags,
            summary=f"{len(profiles)} compounds tested, {len(risk_flags)} risk flags",
        )

        meta = ArtifactMeta(
            artifact_id=f"admet-{input.workflow_id}",
            produced_by=self.plugin_id,
            plugin_version=self.plugin_version,
            created_at=datetime.now(),
            checksum="admet-" + str(len(profiles)),
        )

        return PluginResult(
            status="SUCCESS",
            outputs={"ADMETResult": Artifact("ADMETResult", meta=meta, data=result)},
            metrics={"compounds_tested": len(profiles), "risk_flags": len(risk_flags)},
            logs=[result.summary],
        )

    def postprocess(self, result: PluginResult) -> PluginResult:
        return result
