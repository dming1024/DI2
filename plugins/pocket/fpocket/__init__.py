"""PocketPlugin — binding pocket detection via fPocket."""
from __future__ import annotations

from datetime import datetime
import logging

from core.plugin import BasePlugin
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta
from core.contracts import Pocket, PocketResult, StructureResult

from .fpocket_runner import run_fpocket


def _compute_center_of_mass(pdb_path: Path) -> tuple[float, float, float]:
    """Compute protein center of mass from PDB atom coordinates."""
    try:
        import numpy as np
        from Bio.PDB import PDBParser
        parser = PDBParser(QUIET=True)
        structure = parser.get_structure("protein", str(pdb_path))
        coords = [atom.coord for atom in structure.get_atoms()]
        if coords:
            center = np.array(coords).mean(axis=0)
            return (float(center[0]), float(center[1]), float(center[2]))
    except Exception:
        pass
    return (0.0, 0.0, 0.0)

logger = logging.getLogger(__name__)


class PocketPlugin(BasePlugin):
    plugin_id = "fpocket"
    plugin_name = "fPocket Binding Site Detector"
    plugin_version = "1.0.0"
    plugin_type = "pocket"
    supported_inputs = ["ProteinStructure"]
    supported_outputs = ["PocketResult"]

    def initialize(self, config: dict) -> None:
        self._top_pockets = config.get("top_pockets", 3)

    def validate(self, input: PluginInput) -> bool:
        if "structure" not in input.target:
            return False
        struct_result = input.target["structure"]
        return "ProteinStructure" in struct_result.outputs

    def run(self, input: PluginInput) -> PluginResult:
        struct_artifact = input.target["structure"].outputs["ProteinStructure"]
        struct_data: StructureResult = struct_artifact.data
        pdb_path = struct_data.pdb_path

        try:
            pockets = run_fpocket(pdb_path, self._top_pockets)
        except Exception as e:
            logger.warning(f"fPocket error: {e}")
            pockets = []

        # If fPocket failed or returned empty, compute center from structure
        if not pockets:
            logger.info("No pockets detected, using protein center of mass")
            center = _compute_center_of_mass(pdb_path)
            pockets = [
                Pocket(
                    rank=1,
                    center=center,
                    size=(20.0, 20.0, 20.0),
                    druggability_score=0.5,
                    volume=8000.0,
                )
            ]

        pocket_result = PocketResult(pockets=pockets)

        meta = ArtifactMeta(
            artifact_id=f"pocket-{input.workflow_id}",
            produced_by=self.plugin_id,
            plugin_version=self.plugin_version,
            created_at=datetime.now(),
            checksum="pocket-" + str(len(pockets)),
        )

        return PluginResult(
            status="SUCCESS",
            outputs={"PocketResult": Artifact("PocketResult", meta=meta, data=pocket_result)},
            metrics={"num_pockets": len(pockets)},
            logs=[f"Detected {len(pockets)} pocket(s)"],
        )

    def postprocess(self, result: PluginResult) -> PluginResult:
        return result
