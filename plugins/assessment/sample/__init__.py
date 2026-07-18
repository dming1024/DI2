"""AssessmentPlugin — target druggability assessment via sample data."""
from __future__ import annotations

from datetime import datetime
import logging

from core.plugin import BasePlugin
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta

from .sample_data import SAMPLE_DATA
from .scoring_engine import ScoringEngine
from .gene_resolver import GeneResolver

logger = logging.getLogger(__name__)


class AssessmentPlugin(BasePlugin):
    plugin_id = "sample"
    plugin_name = "Sample Data Target Assessment"
    plugin_version = "1.0.0"
    plugin_type = "assessment"
    supported_inputs = []
    supported_outputs = ["AssessmentResult"]

    def initialize(self, config: dict) -> None:
        self._scenario = config.get("scenario", "general")
        self._resolver = GeneResolver()

    def validate(self, input: PluginInput) -> bool:
        gene = input.metadata.get("gene") or input.parameters.get("gene")
        return gene is not None

    def run(self, input: PluginInput) -> PluginResult:
        gene = input.metadata.get("gene") or input.parameters.get("gene", "EGFR")
        disease = input.metadata.get("disease") or input.parameters.get("disease", "pan-cancer")

        try:
            gene_info = self._resolver.resolve(gene)
        except Exception:
            gene_info = type("GeneInfo", (), {"symbol": gene, "ensembl_id": None})()

        evidence = SAMPLE_DATA.get(gene, SAMPLE_DATA.get("EGFR", {}))
        if not evidence:
            # Try case-insensitive
            for k, v in SAMPLE_DATA.items():
                if k.upper() == gene.upper():
                    evidence = v
                    break

        engine = ScoringEngine(scenario=self._scenario)
        scores = engine.score(evidence) if evidence else {"total_score": 50, "grade": "C"}

        meta = ArtifactMeta(
            artifact_id=f"assess-{input.workflow_id}",
            produced_by=self.plugin_id,
            plugin_version=self.plugin_version,
            created_at=datetime.now(),
            checksum="assess-" + gene,
        )

        return PluginResult(
            status="SUCCESS",
            outputs={"AssessmentResult": Artifact("AssessmentResult", meta=meta, data=scores)},
            metrics={"total_score": scores.get("total_score", 0)},
            logs=[f"Assessment: {gene} = {scores.get('grade', 'N/A')} (score={scores.get('total_score', 'N/A')})"],
        )

    def postprocess(self, result: PluginResult) -> PluginResult:
        return result

    def cleanup(self) -> None:
        try:
            self._resolver.close()
        except Exception:
            pass
