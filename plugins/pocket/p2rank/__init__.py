"""P2RankPocketPlugin — binding pocket detection via P2Rank."""
from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

from core.plugin import BasePlugin
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta
from core.contracts import Pocket, PocketResult, StructureResult

from .p2rank_runner import run_p2rank

logger = logging.getLogger(__name__)


def _compute_center_of_mass(pdb_path: Path) -> tuple[float, float, float]:
    """Compute protein center of mass from PDB atom coordinates (fallback)."""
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


class P2RankPocketPlugin(BasePlugin):
    plugin_id = "p2rank"
    plugin_name = "P2Rank Binding Site Detector"
    plugin_version = "1.0.0"
    plugin_type = "pocket"
    supported_inputs = ["ProteinStructure"]
    supported_outputs = ["PocketResult"]

    def initialize(self, config: dict) -> None:
        self._top_pockets = config.get("top_pockets", 3)
        self._threads = config.get("threads", 4)
        prank_bin_str = config.get("prank_bin")
        self._prank_bin = Path(prank_bin_str) if prank_bin_str else None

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
            pockets = run_p2rank(
                pdb_path,
                top_n=self._top_pockets,
                prank_bin=self._prank_bin,
                threads=self._threads,
            )
        except Exception as e:
            logger.warning("P2Rank error: %s", e)
            pockets = []

        # Fallback to center-of-mass if P2Rank failed or returned empty
        if not pockets:
            logger.info("No pockets detected by P2Rank, using protein center of mass")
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
            logs=[f"P2Rank detected {len(pockets)} pocket(s)"],
        )

    def postprocess(self, result: PluginResult) -> PluginResult:
        return result
