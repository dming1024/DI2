"""StructurePlugin — resolves protein structure from PDB or AlphaFold."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
import logging

from core.plugin import BasePlugin
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta
from core.contracts import StructureResult

from .resolver import resolve_uniprot, search_pdb, download_structure, download_from_alphafold
from .preparation import clean_pdb

logger = logging.getLogger(__name__)


class StructurePlugin(BasePlugin):
    plugin_id = "pdb"
    plugin_name = "PDB/AlphaFold Structure Resolver"
    plugin_version = "1.0.0"
    plugin_type = "structure"
    supported_inputs = ["AssessmentResult"]
    supported_outputs = ["ProteinStructure"]

    def initialize(self, config: dict) -> None:
        self._prefer_experimental = config.get("prefer_experimental", True)
        self._max_resolution = config.get("max_resolution", 3.0)

    def validate(self, input: PluginInput) -> bool:
        gene = input.metadata.get("gene") or input.parameters.get("gene")
        return gene is not None

    def run(self, input: PluginInput) -> PluginResult:
        gene = input.metadata.get("gene") or input.parameters.get("gene", "EGFR")

        try:
            uniprot_id = resolve_uniprot(gene)
        except Exception as e:
            return PluginResult(
                status="FAILED",
                errors=[f"Gene resolution failed: {e}"],
                logs=[f"Failed to resolve {gene}"],
            )

        try:
            struct_info = search_pdb(uniprot_id, self._max_resolution)
            if struct_info and self._prefer_experimental:
                pdb_path, source = download_structure(struct_info, uniprot_id)
            else:
                pdb_path = download_from_alphafold(uniprot_id)
                source = "alphafold"
        except Exception as e:
            try:
                pdb_path = download_from_alphafold(uniprot_id)
                source = "alphafold"
            except Exception as e2:
                return PluginResult(
                    status="FAILED",
                    errors=[f"Both PDB and AlphaFold download failed: {e}, {e2}"],
                    logs=[f"Failed to get structure for {gene} ({uniprot_id})"],
                )

        try:
            clean_path, sequence = clean_pdb(pdb_path)
        except Exception as e:
            return PluginResult(
                status="FAILED",
                errors=[f"PDB cleaning failed: {e}"],
                logs=[f"Failed to clean structure for {gene}"],
            )

        resolution = struct_info.get("resolution") if struct_info else None
        struct_result = StructureResult(
            pdb_path=clean_path,
            protein_sequence=sequence,
            source=source,
            resolution=resolution,
            uniprot_id=uniprot_id,
        )

        meta = ArtifactMeta(
            artifact_id=f"struct-{input.workflow_id}",
            produced_by=self.plugin_id,
            plugin_version=self.plugin_version,
            created_at=datetime.now(),
            checksum="struct-" + str(hash(sequence))[:8],
        )

        return PluginResult(
            status="SUCCESS",
            outputs={"ProteinStructure": Artifact("ProteinStructure", meta=meta, data=struct_result)},
            metrics={"sequence_length": len(sequence)},
            logs=[f"Resolved {gene} -> {uniprot_id} -> {source} ({clean_path})"],
        )

    def postprocess(self, result: PluginResult) -> PluginResult:
        return result
