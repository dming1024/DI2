"""DockingPlugin — molecular docking via AutoDock Vina."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
import tempfile
import logging

from core.plugin import BasePlugin
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta
from core.contracts import DockingResult, DockedPose, Pocket

from .vina import prepare_receptor
from .ligand_prep import prepare_ligand
from .parallel import dock_parallel

logger = logging.getLogger(__name__)


class DockingPlugin(BasePlugin):
    plugin_id = "vina"
    plugin_name = "AutoDock Vina Molecular Docking"
    plugin_version = "1.0.0"
    plugin_type = "docking"
    supported_inputs = ["ProteinStructure", "PocketResult", "ScreeningResult"]
    supported_outputs = ["DockingResult"]

    def initialize(self, config: dict) -> None:
        self._exhaustiveness = config.get("exhaustiveness", 8)
        self._num_cpus = config.get("num_cpus", 4)
        self._box_padding = config.get("box_padding", 4.0)
        self._top_n = config.get("top_n", 100)

    def validate(self, input: PluginInput) -> bool:
        required = ["structure", "pocket", "screening"]
        for stage in required:
            if stage not in input.target:
                return False
        return True

    def run(self, input: PluginInput) -> PluginResult:
        try:
            struct = input.target["structure"].outputs["ProteinStructure"].data
            pocket_data = input.target["pocket"].outputs["PocketResult"].data
            screening_data = input.target["screening"].outputs["ScreeningResult"].data

            pocket: Pocket = pocket_data.pockets[0] if pocket_data.pockets else Pocket(
                rank=1, center=(0.0, 0.0, 0.0), size=(20.0, 20.0, 20.0),
                druggability_score=0.5, volume=8000.0,
            )
            top_compounds = screening_data.ranked_compounds[:self._top_n]

            work_dir = Path(tempfile.mkdtemp(prefix="docking_"))
            receptor_pdbqt = prepare_receptor(struct.pdb_path, work_dir)

            ligand_pdbqts = []
            for c in top_compounds:
                try:
                    lp = prepare_ligand(c.smiles, c.compound_id, work_dir / "ligands")
                    ligand_pdbqts.append(lp)
                except Exception as e:
                    logger.warning(f"Failed to prepare {c.compound_id}: {e}")

            poses = dock_parallel(
                receptor_pdbqt=receptor_pdbqt,
                ligand_pdbqts=ligand_pdbqts,
                pocket=pocket,
                exhaustiveness=self._exhaustiveness,
                box_padding=self._box_padding,
                num_workers=self._num_cpus,
            )

            result = DockingResult(poses=poses)

            meta = ArtifactMeta(
                artifact_id=f"dock-{input.workflow_id}",
                produced_by=self.plugin_id,
                plugin_version=self.plugin_version,
                created_at=datetime.now(),
                checksum="dock-" + str(len(poses)),
            )

            return PluginResult(
                status="SUCCESS",
                outputs={"DockingResult": Artifact("DockingResult", meta=meta, data=result)},
                metrics={"num_poses": len(poses)},
                logs=[f"Docked {len(poses)} poses"],
            )

        except Exception as e:
            logger.exception("Docking failed")
            return PluginResult(
                status="FAILED",
                errors=[str(e)],
                logs=[f"Docking failed: {e}"],
            )

    def postprocess(self, result: PluginResult) -> PluginResult:
        return result
