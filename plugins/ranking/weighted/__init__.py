"""RankingPlugin — consensus ranking from screening, docking, and ADMET."""
from __future__ import annotations

from datetime import datetime
import logging

from core.plugin import BasePlugin
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta
from core.contracts import RankingResult

from .scorer import consensus_score
from .filters import compute_drug_likeness, check_pains, compute_sa_score, compute_novelty

logger = logging.getLogger(__name__)


class RankingPlugin(BasePlugin):
    plugin_id = "weighted"
    plugin_name = "Weighted Consensus Ranking"
    plugin_version = "1.0.0"
    plugin_type = "ranking"
    supported_inputs = ["ScreeningResult", "DockingResult", "ADMETResult"]
    supported_outputs = ["RankingResult"]

    def initialize(self, config: dict) -> None:
        self._weights = config.get("weights", {
            "ai_score": 0.30,
            "dock_score": 0.30,
            "drug_likeness": 0.15,
            "novelty": 0.10,
            "sa_penalty": 0.10,
            "pains_penalty": 0.05,
        })

    def validate(self, input: PluginInput) -> bool:
        required = ["screening", "docking", "admet"]
        return all(s in input.target for s in required)

    def run(self, input: PluginInput) -> PluginResult:
        try:
            screening_data = input.target["screening"].outputs["ScreeningResult"].data
            docking_data = input.target["docking"].outputs["DockingResult"].data
            # ADMET is optional — use empty profiles if not available
            admet_data = None
            if "admet" in input.target:
                admet_artifact = input.target["admet"].outputs.get("ADMETResult")
                if admet_artifact:
                    admet_data = admet_artifact.data

            hits = consensus_score(
                screening_data.ranked_compounds,
                docking_data.poses,
                self._weights,
            )

            result = RankingResult(hits=hits)

            meta = ArtifactMeta(
                artifact_id=f"rank-{input.workflow_id}",
                produced_by=self.plugin_id,
                plugin_version=self.plugin_version,
                created_at=datetime.now(),
                checksum="rank-" + str(len(hits)),
            )

            return PluginResult(
                status="SUCCESS",
                outputs={"RankingResult": Artifact("RankingResult", meta=meta, data=result)},
                metrics={"num_hits": len(hits), "top_score": hits[0].final_score if hits else 0.0},
                logs=[f"Ranked {len(hits)} hits, top: {hits[0].compound_id if hits else 'N/A'}"],
            )

        except Exception as e:
            logger.exception("Ranking failed")
            return PluginResult(
                status="FAILED",
                errors=[str(e)],
                logs=[f"Ranking failed: {e}"],
            )

    def postprocess(self, result: PluginResult) -> PluginResult:
        return result
