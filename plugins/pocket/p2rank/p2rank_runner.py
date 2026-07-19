"""P2Rank wrapper for pocket detection."""
from __future__ import annotations

import csv
import logging
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import List

from core.contracts import Pocket

logger = logging.getLogger(__name__)

# P2Rank distro base directory
_PRANK_DISTRO = Path("/home/dongl/drug_discovery/p2rank/distro")


def _resolve_java_home() -> str:
    """Resolve JAVA_HOME from conda environment prefix."""
    prefix = getattr(sys, "exec_prefix", "") or sys.prefix
    java_bin = Path(prefix) / "bin" / "java"
    if java_bin.is_file():
        return str(Path(prefix))
    return os.environ.get("JAVA_HOME", "")


def run_p2rank(
    pdb_path: Path,
    top_n: int = 3,
    prank_bin: Path | None = None,
    threads: int = 4,
) -> List[Pocket]:
    """Run P2Rank on a PDB file and return top N pockets.

    Args:
        pdb_path: Path to input PDB file.
        top_n: Maximum number of top-scoring pockets to return.
        prank_bin: Path to P2Rank launcher (prank or prank_burst).
                   Defaults to distro/prank_burst for fast single-PDB runs.
        threads: Number of worker threads.

    Returns:
        List of Pocket dataclass instances, sorted by score descending.
    """
    if prank_bin is None:
        prank_bin = _PRANK_DISTRO / "prank_burst"

    java_home = _resolve_java_home()

    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        work_pdb = tmpdir / pdb_path.name
        shutil.copy(pdb_path, work_pdb)
        out_dir = tmpdir / "p2rank_out"

        env = os.environ.copy()
        if java_home:
            env["JAVA_HOME"] = java_home

        try:
            result = subprocess.run(
                [
                    str(prank_bin),
                    "predict",
                    "-f", str(work_pdb),
                    "-o", str(out_dir),
                    "-threads", str(threads),
                    "-visualizations", "0",
                ],
                capture_output=True,
                text=True,
                timeout=600,
                cwd=str(_PRANK_DISTRO),
                env=env,
            )
            if result.returncode != 0:
                logger.warning(
                    "P2Rank returned non-zero exit code %d: %s",
                    result.returncode, result.stderr[:500],
                )
        except FileNotFoundError:
            logger.warning("P2Rank binary not found at %s", prank_bin)
            return []
        except subprocess.TimeoutExpired:
            logger.warning("P2Rank timed out after 600s on %s", pdb_path.name)
            return []

        # Locate predictions CSV — P2Rank uses full filename (e.g. "1fbl.pdb_predictions.csv")
        csv_name = f"{pdb_path.name}_predictions.csv"
        csv_path = out_dir / csv_name
        if not csv_path.is_file():
            logger.warning("P2Rank output CSV not found at %s", csv_path)
            return []

        pockets = _parse_predictions_csv(csv_path, top_n)
        return pockets


def _parse_predictions_csv(csv_path: Path, top_n: int) -> List[Pocket]:
    """Parse P2Rank predictions CSV into Pocket dataclass instances.

    CSV columns:
      name, rank, score, probability, sas_points, surf_atoms,
      center_x, center_y, center_z, residue_ids, surf_atom_ids
    """
    pockets: List[Pocket] = []
    with open(csv_path, newline="") as f:
        reader = csv.DictReader(f, skipinitialspace=True)
        for row in reader:
            try:
                rank = int(row["rank"])
                center = (
                    float(row["center_x"]),
                    float(row["center_y"]),
                    float(row["center_z"]),
                )
                score = float(row["score"])
                surf_atoms = int(row.get("surf_atoms", 0))
                # Use score as druggability_score, surf_atoms as volume surrogate
                pocket = Pocket(
                    rank=rank,
                    center=center,
                    size=(20.0, 20.0, 20.0),
                    druggability_score=score,
                    volume=float(surf_atoms),
                )
                pockets.append(pocket)
            except (KeyError, ValueError) as e:
                logger.warning("Failed to parse P2Rank row: %s", e)
                continue

    pockets.sort(key=lambda p: p.druggability_score, reverse=True)
    return pockets[:top_n]
