"""Artifact contract types — all plugin I/O dataclasses.

Copied from DI-1 workflow/contracts.py with additions for ADMET.
All dataclasses are frozen (immutable). Plugins communicate only through
these typed objects, carried inside Artifact.data.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Tuple

import numpy as np


# ---------------------------------------------------------------------------
# Structure
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class StructureResult:
    pdb_path: Path
    protein_sequence: str
    source: Literal["pdb", "alphafold"]
    resolution: Optional[float] = None
    uniprot_id: Optional[str] = None


# ---------------------------------------------------------------------------
# Pocket
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Pocket:
    rank: int
    center: Tuple[float, float, float]
    size: Tuple[float, float, float]
    druggability_score: float
    volume: float


@dataclass(frozen=True)
class PocketResult:
    pockets: List[Pocket]


# ---------------------------------------------------------------------------
# Screening
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ScreeningConfig:
    mode: Literal["zero_shot", "graphdta"] = "zero_shot"
    protein_model: str = "esm2_t30_150M_UR50D"
    ligand_model: str = "ChemBERTa-77M-MLM"
    mlp_weights: Optional[Path] = None
    model_weights: Optional[str] = None
    projection_dim: int = 256
    batch_size: int = 256
    top_n: int = 500
    device: str = "auto"


@dataclass(frozen=True)
class ScoredCompound:
    compound_id: str
    smiles: str
    ai_score: float
    embedding: Optional[np.ndarray] = None


@dataclass(frozen=True)
class ScreeningResult:
    ranked_compounds: List[ScoredCompound]
    protein_embedding: Optional[np.ndarray] = None
    elapsed_seconds: float = 0.0


# ---------------------------------------------------------------------------
# ADMET (new — not in DI1)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ADMETCompoundProfile:
    compound_id: str
    smiles: str
    qed: float = 0.0
    sa_score: float = 0.0
    lipinski_pass: bool = True
    lipinski_violations: int = 0
    pains_flag: bool = False
    molecular_weight: float = 0.0
    logp: float = 0.0
    hbd: int = 0
    hba: int = 0


@dataclass(frozen=True)
class ADMETResult:
    profiles: List[ADMETCompoundProfile]
    risk_flags: List[str] = field(default_factory=list)
    summary: str = ""


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ReportResult:
    report_json: Path
    report_html: Optional[Path] = None


# ---------------------------------------------------------------------------
# Docking
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class DockedPose:
    compound_id: str
    binding_energy: float  # kcal/mol
    pose_file: Path        # PDBQT output


@dataclass(frozen=True)
class DockingResult:
    poses: List[DockedPose]
    elapsed_seconds: float = 0.0


# ---------------------------------------------------------------------------
# Ranking
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class RankedHit:
    rank: int
    compound_id: str
    smiles: str
    final_score: float
    ai_score: float
    dock_score: float
    drug_likeness: float
    sa_score: float
    pains_flag: bool
    novelty: float = 0.0


@dataclass(frozen=True)
class RankingResult:
    hits: List[RankedHit]
