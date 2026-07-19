"""ScreeningPlugin — AI virtual screening via GraphDTA / zero-shot."""
from __future__ import annotations

from datetime import datetime
import logging

from core.plugin import BasePlugin
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta
from core.contracts import ScreeningResult, ScoredCompound

from .compound_library import CompoundLibrary
from .zero_shot import run_zero_shot_screening
from .graphdta_inference import run_graphdta_screening

logger = logging.getLogger(__name__)


class ScreeningPlugin(BasePlugin):
    plugin_id = "graphdta"
    plugin_name = "GraphDTA Screening"
    plugin_version = "1.1.0"
    plugin_type = "screening"
    supported_inputs = ["ProteinStructure"]
    supported_outputs = ["ScreeningResult"]

    def initialize(self, config: dict) -> None:
        self._mode = config.get("mode", "zero_shot")
        self._protein_model = config.get("protein_model", "esm2_t30_150M_UR50D")
        self._ligand_model = config.get("ligand_model", "ChemBERTa-77M-MLM")
        self._batch_size = config.get("batch_size", 256)
        self._top_n = config.get("top_n", 500)
        self._device = config.get("device", "auto")
        self._projection_dim = config.get("projection_dim", 256)
        self._model_weights = config.get("model_weights", None)
        self._check_dependencies()

    def _check_dependencies(self):
        missing = []
        try:
            import torch
        except ImportError:
            missing.append("torch")
        try:
            import transformers
        except ImportError:
            missing.append("transformers")
        if missing:
            raise RuntimeError(
                f"Screening plugin requires: {', '.join(missing)}"
            )

    def validate(self, input: PluginInput) -> bool:
        if "structure" not in input.target:
            return False
        struct_result = input.target["structure"]
        return "ProteinStructure" in struct_result.outputs

    def run(self, input: PluginInput) -> PluginResult:
        try:
            from core.contracts import ScreeningConfig

            struct_data = input.target["structure"].outputs["ProteinStructure"].data
            protein_seq = struct_data.protein_sequence

            config = ScreeningConfig(
                mode=self._mode,
                protein_model=self._protein_model,
                ligand_model=self._ligand_model,
                batch_size=self._batch_size,
                top_n=self._top_n,
                device=self._device,
                projection_dim=self._projection_dim,
                model_weights=self._model_weights,
            )

            library = CompoundLibrary(max_compounds=self._top_n * 10)

            # Load from file if specified, otherwise use built-in sample
            library_file = (
                input.metadata.get("library_file")
                or input.parameters.get("library_file")
            )
            if library_file:
                library.load_from_smiles_file(library_file)
            else:
                library.load_sample()

            if self._mode == "zero_shot":
                result: ScreeningResult = run_zero_shot_screening(protein_seq, library, config)
            elif self._mode == "graphdta":
                result: ScreeningResult = run_graphdta_screening(protein_seq, library, config)
            else:
                return PluginResult(
                    status="FAILED",
                    errors=[f"Unsupported screening mode: {self._mode}"],
                    logs=[],
                )

            meta = ArtifactMeta(
                artifact_id=f"screen-{input.workflow_id}",
                produced_by=self.plugin_id,
                plugin_version=self.plugin_version,
                created_at=datetime.now(),
                checksum="screen-" + str(len(result.ranked_compounds)),
            )

            return PluginResult(
                status="SUCCESS",
                outputs={"ScreeningResult": Artifact("ScreeningResult", meta=meta, data=result)},
                metrics={
                    "num_compounds": len(result.ranked_compounds),
                    "elapsed_seconds": result.elapsed_seconds,
                    "mode": self._mode,
                },
                logs=[f"Screened {len(result.ranked_compounds)} compounds via {self._mode} in {result.elapsed_seconds:.1f}s"],
            )

        except Exception as e:
            logger.exception("Screening failed")
            return PluginResult(
                status="FAILED",
                errors=[str(e)],
                logs=[f"Screening failed: {e}"],
            )

    def postprocess(self, result: PluginResult) -> PluginResult:
        return result

    def cleanup(self) -> None:
        try:
            import torch
            torch.cuda.empty_cache()
        except Exception:
            pass
