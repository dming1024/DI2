"""ADMET-AIPlugin — deep learning ADMET prediction via ADMET-AI."""
from __future__ import annotations

from datetime import datetime
import logging

from core.plugin import BasePlugin
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta
from core.contracts import ADMETResult, ADMETCompoundProfile

logger = logging.getLogger(__name__)


class ADMETAIPlugin(BasePlugin):
    plugin_id = "admet-ai"
    plugin_name = "ADMET-AI Deep Learning Predictor"
    plugin_version = "1.0.0"
    plugin_type = "admet"
    supported_inputs = ["ScreeningResult"]
    supported_outputs = ["ADMETResult"]

    def initialize(self, config: dict) -> None:
        self._models = config.get("models", ["hERG", "CYP2D6", "BBB", "CYP3A4", "CYP2C9"])
        try:
            from admet_ai import ADMETModel
            self._model = ADMETModel()
        except Exception as e:
            raise RuntimeError(f"Failed to load ADMET-AI model: {e}")

    def validate(self, input: PluginInput) -> bool:
        if "screening" not in input.target:
            return False
        return "ScreeningResult" in input.target["screening"].outputs

    def run(self, input: PluginInput) -> PluginResult:
        try:
            screening_artifact = input.target["screening"].outputs["ScreeningResult"]
            screening_data = screening_artifact.data
            compounds = screening_data.ranked_compounds

            smiles_list = [c.smiles for c in compounds]
            predictions = self._model.predict(smiles_list)

            profiles = []
            risk_flags = []

            for i, c in enumerate(compounds):
                pred = predictions.iloc[i] if hasattr(predictions, 'iloc') else predictions[i]
                profile = ADMETCompoundProfile(
                    compound_id=c.compound_id,
                    smiles=c.smiles,
                )

                # Check each model's prediction
                for model_name in self._models:
                    if model_name in pred:
                        value = float(pred[model_name])
                        if hasattr(self._model, 'is_toxic'):
                            try:
                                if self._model.is_toxic(model_name, value):
                                    risk_flags.append(f"{c.compound_id}: {model_name} risk ({value:.2f})")
                            except Exception:
                                pass

                profiles.append(profile)

            result = ADMETResult(
                profiles=profiles,
                risk_flags=risk_flags,
                summary=f"ADMET-AI: {len(profiles)} compounds tested, {len(risk_flags)} risk flags",
            )

            meta = ArtifactMeta(
                artifact_id=f"admet-ai-{input.workflow_id}",
                produced_by=self.plugin_id,
                plugin_version=self.plugin_version,
                created_at=datetime.now(),
                checksum="admet-ai-" + str(len(profiles)),
            )

            return PluginResult(
                status="SUCCESS",
                outputs={"ADMETResult": Artifact("ADMETResult", meta=meta, data=result)},
                metrics={"compounds_tested": len(profiles), "risk_flags": len(risk_flags)},
                logs=[result.summary],
            )

        except Exception as e:
            logger.exception("ADMET-AI prediction failed")
            return PluginResult(
                status="FAILED",
                errors=[str(e)],
                logs=[f"ADMET-AI failed: {e}"],
            )

    def postprocess(self, result: PluginResult) -> PluginResult:
        return result
