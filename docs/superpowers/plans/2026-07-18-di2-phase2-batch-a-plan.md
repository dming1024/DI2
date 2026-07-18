# DI2 Phase 2 Batch A — Plugin Migration Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Migrate 5 DI1 algorithm modules into DI2 BasePlugin implementations + create simplified ADMET plugin.

**Architecture:** Each plugin wraps DI1 code behind the BasePlugin interface. DI1's `run(ctx) → ctx` pattern becomes `class Plugin(BasePlugin)` reading `input.target` and returning `PluginResult`. Artifact contracts are copied from DI1 `contracts.py`.

**Tech Stack:** Python 3.11+, Bio.PDB, requests, fPocket (system), PyTorch, transformers, RDKit, Jinja2.

## Global Constraints

- Python 3.11+, PEP8, type hints on all public interfaces, docstrings on all public classes/methods
- snake_case files, PascalCase classes, lowercase-hyphen plugin_ids
- All data objects frozen (immutable) by default
- DI1 source at `/home/dongl/drug_discovery/DI1/Target2Drug`
- DI2 project at `/home/dongl/drug_discovery/DI2`
- Python env: `/home/dongl/miniconda3/envs/geometric/bin/python`
- Model weights: copy/symlink from DI1 `models/` directory

---

### Task 1: Artifact Contracts

**Files:**
- Create: `core/contracts.py`
- Create: `tests/test_contracts.py`

**Interfaces:**
- Produces: `StructureResult`, `Pocket`, `PocketResult`, `ScoredCompound`, `ScreeningResult`, `ADMETResult`, `ReportResult` — all frozen dataclasses

- [ ] **Step 1: Copy contracts from DI1**

Read DI1 contracts at `/home/dongl/drug_discovery/DI1/Target2Drug/workflow/contracts.py` and copy the relevant dataclasses to `core/contracts.py`. Add `ADMETResult` (new, not in DI1).

```python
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
    hbd: int = 0  # Hydrogen bond donors
    hba: int = 0  # Hydrogen bond acceptors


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
```

- [ ] **Step 2: Write contract tests**

```python
"""Tests for artifact contract dataclasses."""
from pathlib import Path
import numpy as np
from core.contracts import (
    StructureResult, Pocket, PocketResult,
    ScoredCompound, ScreeningResult,
    ADMETCompoundProfile, ADMETResult,
    ReportResult,
)


def test_structure_result_creation():
    sr = StructureResult(
        pdb_path=Path("/tmp/test.pdb"),
        protein_sequence="MKFLILFNILV",
        source="pdb",
        resolution=2.5,
        uniprot_id="P00533",
    )
    assert sr.source == "pdb"
    assert sr.resolution == 2.5


def test_pocket_creation():
    p = Pocket(rank=1, center=(10.0, 20.0, 30.0), size=(5.0, 5.0, 5.0),
               druggability_score=0.85, volume=125.0)
    assert p.rank == 1
    assert p.druggability_score == 0.85


def test_pocket_result_creation():
    pockets = [Pocket(rank=i, center=(0.0, 0.0, 0.0), size=(1.0, 1.0, 1.0),
                      druggability_score=0.5, volume=1.0) for i in range(3)]
    pr = PocketResult(pockets=pockets)
    assert len(pr.pockets) == 3


def test_screening_result_creation():
    compounds = [
        ScoredCompound(compound_id="C001", smiles="CCO", ai_score=0.95),
        ScoredCompound(compound_id="C002", smiles="CCN", ai_score=0.87),
    ]
    sr = ScreeningResult(ranked_compounds=compounds, elapsed_seconds=45.2)
    assert len(sr.ranked_compounds) == 2
    assert sr.ranked_compounds[0].ai_score == 0.95


def test_admet_profile_creation():
    p = ADMETCompoundProfile(
        compound_id="C001", smiles="CCO",
        qed=0.72, sa_score=2.5, lipinski_pass=True,
        molecular_weight=180.0, logp=1.2, hbd=1, hba=2,
    )
    assert p.qed == 0.72
    assert p.lipinski_pass is True


def test_admet_result_creation():
    profiles = [
        ADMETCompoundProfile(compound_id="C001", smiles="CCO", pains_flag=False),
        ADMETCompoundProfile(compound_id="C002", smiles="CCN", pains_flag=True),
    ]
    result = ADMETResult(
        profiles=profiles,
        risk_flags=["C002: PAINS filter hit"],
        summary="2 compounds tested, 1 with risk flags",
    )
    assert len(result.profiles) == 2
    assert len(result.risk_flags) == 1


def test_report_result_creation():
    rr = ReportResult(
        report_json=Path("/tmp/report.json"),
        report_html=Path("/tmp/report.html"),
    )
    assert rr.report_json == Path("/tmp/report.json")


def test_all_contracts_are_frozen():
    """Verify all contract types are immutable."""
    from dataclasses import FrozenInstanceError
    sr = StructureResult(pdb_path=Path("t.pdb"), protein_sequence="A", source="pdb")
    try:
        sr.source = "alphafold"
        assert False, "Should be frozen"
    except FrozenInstanceError:
        pass
```

- [ ] **Step 3: Run tests**

```bash
cd /home/dongl/drug_discovery/DI2 && /home/dongl/miniconda3/envs/geometric/bin/python -m pytest tests/test_contracts.py -v
```
Expected: 8 passed

---

### Task 2: StructurePlugin (pdb)

**Files:**
- Create: `plugins/structure/pdb/__init__.py`
- Create: `plugins/structure/pdb/resolver.py` (copied from DI1)
- Create: `plugins/structure/pdb/preparation.py` (copied from DI1)
- Create: `tests/test_structure_plugin.py`

**Interfaces:**
- Consumes: `BasePlugin` from `core.plugin`, `PluginInput/PluginResult` from `core.models`, `Artifact/ArtifactMeta` from `core.artifact`, `StructureResult` from `core.contracts`
- Produces: `StructurePlugin` class

- [ ] **Step 1: Copy DI1 structure module files**

Copy `structure/resolver.py` and `structure/preparation.py` from DI1 to `plugins/structure/pdb/`:
```bash
cp /home/dongl/drug_discovery/DI1/Target2Drug/structure/resolver.py /home/dongl/drug_discovery/DI2/plugins/structure/pdb/
cp /home/dongl/drug_discovery/DI1/Target2Drug/structure/preparation.py /home/dongl/drug_discovery/DI2/plugins/structure/pdb/
```

Update imports in resolved files: change `from workflow.contracts import StructureResult` to `from core.contracts import StructureResult`.

- [ ] **Step 2: Write StructurePlugin**

```python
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
        gene = input.metadata.get("gene")
        if not gene:
            # Try from init_params via metadata
            gene = input.parameters.get("gene")
        return gene is not None

    def run(self, input: PluginInput) -> PluginResult:
        gene = input.metadata.get("gene") or input.parameters.get("gene", "EGFR")
        errors = []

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
            errors.append(f"Structure download failed: {e}")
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
            checksum="TODO-structure-checksum",
        )

        return PluginResult(
            status="SUCCESS",
            outputs={"ProteinStructure": Artifact("ProteinStructure", meta=meta, data=struct_result)},
            metrics={},
            logs=[f"Resolved {gene} → {uniprot_id} → {source} ({clean_path})"],
        )

    def postprocess(self, result: PluginResult) -> PluginResult:
        return result
```

- [ ] **Step 3: Write test**

```python
"""Tests for StructurePlugin."""
import pytest
from unittest.mock import patch, MagicMock
from pathlib import Path
from datetime import datetime
from core.models import PluginInput
from core.contracts import StructureResult
from plugins.structure.pdb import StructurePlugin


def test_structure_plugin_metadata():
    plugin = StructurePlugin()
    assert plugin.plugin_id == "pdb"
    assert plugin.plugin_type == "structure"
    assert "ProteinStructure" in plugin.supported_outputs


def test_structure_plugin_initialize():
    plugin = StructurePlugin()
    plugin.initialize({"prefer_experimental": False, "max_resolution": 2.0})
    assert plugin._prefer_experimental is False
    assert plugin._max_resolution == 2.0


def test_structure_plugin_validate():
    plugin = StructurePlugin()
    pi = PluginInput(workflow_id="wf-1", stage="structure", target={}, parameters={}, metadata={"gene": "EGFR"})
    assert plugin.validate(pi) is True


def test_structure_plugin_validate_no_gene():
    plugin = StructurePlugin()
    pi = PluginInput(workflow_id="wf-1", stage="structure", target={}, parameters={}, metadata={})
    assert plugin.validate(pi) is False
```

- [ ] **Step 4: Run tests**

```bash
cd /home/dongl/drug_discovery/DI2 && /home/dongl/miniconda3/envs/geometric/bin/python -m pytest tests/test_structure_plugin.py -v
```
Expected: 4 passed

---

### Task 3: PocketPlugin (fpocket)

**Files:**
- Create: `plugins/pocket/fpocket/__init__.py`
- Create: `plugins/pocket/fpocket/fpocket_runner.py` (adapted from DI1 pocket/fpocket.py)
- Create: `tests/test_pocket_plugin.py`

- [ ] **Step 1: Copy DI1 fpocket module**

```bash
cp /home/dongl/drug_discovery/DI1/Target2Drug/pocket/fpocket.py /home/dongl/drug_discovery/DI2/plugins/pocket/fpocket/fpocket_runner.py
```

Update imports in `fpocket_runner.py`: change `from workflow.contracts import Pocket` to `from core.contracts import Pocket`.

- [ ] **Step 2: Write PocketPlugin**

```python
"""PocketPlugin — binding pocket detection via fPocket."""
from __future__ import annotations

from datetime import datetime
import logging

from core.plugin import BasePlugin
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta
from core.contracts import Pocket, PocketResult, StructureResult

from .fpocket_runner import run_fpocket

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
        struct_artifact = None
        if "structure" in input.target:
            struct_result = input.target["structure"]
            struct_artifact = struct_result.outputs.get("ProteinStructure")
        return struct_artifact is not None

    def run(self, input: PluginInput) -> PluginResult:
        struct_artifact = input.target["structure"].outputs["ProteinStructure"]
        struct_data: StructureResult = struct_artifact.data
        pdb_path = struct_data.pdb_path

        try:
            pockets = run_fpocket(pdb_path, self._top_pockets)
        except Exception as e:
            logger.warning(f"fPocket failed: {e}. Using default pocket.")
            # Fallback to default pocket (same as DI1 behavior)
            pockets = [
                Pocket(
                    rank=1,
                    center=(0.0, 0.0, 0.0),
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
            checksum="TODO-pocket-checksum",
        )

        return PluginResult(
            status="SUCCESS",
            outputs={"PocketResult": Artifact("PocketResult", meta=meta, data=pocket_result)},
            metrics={"num_pockets": len(pockets)},
            logs=[f"Detected {len(pockets)} pocket(s)"],
        )

    def postprocess(self, result: PluginResult) -> PluginResult:
        return result
```

- [ ] **Step 3: Write test**

```python
"""Tests for PocketPlugin."""
from unittest.mock import patch, MagicMock
from pathlib import Path
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta
from core.contracts import StructureResult
from plugins.pocket.fpocket import PocketPlugin


def test_pocket_plugin_metadata():
    plugin = PocketPlugin()
    assert plugin.plugin_id == "fpocket"
    assert plugin.plugin_type == "pocket"


def test_pocket_plugin_fallback_default_pocket():
    """When fpocket fails, returns a default pocket."""
    plugin = PocketPlugin()
    plugin.initialize({"top_pockets": 3})

    # Build a mock upstream StructureResult
    struct_data = StructureResult(
        pdb_path=Path("/nonexistent/test.pdb"),
        protein_sequence="MKFLILFNILV",
        source="pdb",
    )
    mock_artifact = Artifact(
        artifact_type="ProteinStructure",
        meta=ArtifactMeta("id", "pdb", "1.0", datetime.now(), "hash"),
        data=struct_data,
    )
    upstream = PluginResult(status="SUCCESS", outputs={"ProteinStructure": mock_artifact})
    pi = PluginInput(
        workflow_id="wf-1", stage="pocket",
        target={"structure": upstream},
        parameters={}, metadata={},
    )

    result = plugin.run(pi)
    assert result.status == "SUCCESS"
    pocket_artifact = result.outputs.get("PocketResult")
    assert pocket_artifact is not None
```

- [ ] **Step 4: Install fPocket if available — or note skip**

```bash
which fpocket 2>/dev/null || echo "fPocket not installed — tests will use fallback"
```

- [ ] **Step 5: Run tests**

```bash
cd /home/dongl/drug_discovery/DI2 && /home/dongl/miniconda3/envs/geometric/bin/python -m pytest tests/test_pocket_plugin.py -v
```
Expected: 2 passed

---

### Task 4: ScreeningPlugin (graphdta)

**Files:**
- Create: `plugins/screening/graphdta/__init__.py`
- Create: `plugins/screening/graphdta/compound_library.py` (from DI1)
- Create: `plugins/screening/graphdta/protein_encoder.py` (from DI1)
- Create: `plugins/screening/graphdta/ligand_encoder.py` (from DI1)
- Create: `plugins/screening/graphdta/zero_shot.py` (from DI1)
- Create: `tests/test_screening_plugin.py`

- [ ] **Step 1: Copy DI1 screening modules**

```bash
cp /home/dongl/drug_discovery/DI1/Target2Drug/screening/compound_library.py /home/dongl/drug_discovery/DI2/plugins/screening/graphdta/
cp /home/dongl/drug_discovery/DI1/Target2Drug/screening/protein_encoder.py /home/dongl/drug_discovery/DI2/plugins/screening/graphdta/
cp /home/dongl/drug_discovery/DI1/Target2Drug/screening/ligand_encoder.py /home/dongl/drug_discovery/DI2/plugins/screening/graphdta/
cp /home/dongl/drug_discovery/DI1/Target2Drug/screening/zero_shot.py /home/dongl/drug_discovery/DI2/plugins/screening/graphdta/
```

Update imports in all copied files:
- `from workflow.contracts import ...` → `from core.contracts import ...`
- `from screening.compound_library import ...` → `from .compound_library import ...`
- `from screening.protein_encoder import ...` → `from .protein_encoder import ...`
- `from screening.ligand_encoder import ...` → `from .ligand_encoder import ...`

- [ ] **Step 2: Symlink model weights from DI1**

```bash
ln -sf /home/dongl/drug_discovery/DI1/Target2Drug/models /home/dongl/drug_discovery/DI2/models
```

- [ ] **Step 3: Write ScreeningPlugin**

```python
"""ScreeningPlugin — AI virtual screening via GraphDTA zero-shot."""
from __future__ import annotations

from datetime import datetime
import logging

from core.plugin import BasePlugin
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta
from core.contracts import ScreeningResult, ScoredCompound

from .compound_library import CompoundLibrary
from .zero_shot import run_zero_shot_screening

logger = logging.getLogger(__name__)


class ScreeningPlugin(BasePlugin):
    plugin_id = "graphdta"
    plugin_name = "GraphDTA Zero-Shot Screening"
    plugin_version = "1.0.0"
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
        # Check GPU availability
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
            )

            library = CompoundLibrary(max_compounds=100000)
            library.load_sample()

            if self._mode == "zero_shot":
                result: ScreeningResult = run_zero_shot_screening(protein_seq, library, config)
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
                checksum="TODO-screen-checksum",
            )

            return PluginResult(
                status="SUCCESS",
                outputs={"ScreeningResult": Artifact("ScreeningResult", meta=meta, data=result)},
                metrics={
                    "num_compounds": len(result.ranked_compounds),
                    "elapsed_seconds": result.elapsed_seconds,
                },
                logs=[f"Screened {len(result.ranked_compounds)} compounds in {result.elapsed_seconds:.1f}s"],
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
```

- [ ] **Step 4: Write test**

```python
"""Tests for ScreeningPlugin."""
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta
from core.contracts import StructureResult
from plugins.screening.graphdta import ScreeningPlugin
from pathlib import Path
from datetime import datetime


def test_screening_plugin_metadata():
    plugin = ScreeningPlugin()
    assert plugin.plugin_id == "graphdta"
    assert plugin.plugin_type == "screening"
    assert "ScreeningResult" in plugin.supported_outputs


def test_screening_plugin_initialize():
    plugin = ScreeningPlugin()
    plugin.initialize({"mode": "zero_shot", "top_n": 100, "batch_size": 128})
    assert plugin._top_n == 100
    assert plugin._batch_size == 128


def test_screening_plugin_validate_no_structure():
    plugin = ScreeningPlugin()
    pi = PluginInput(workflow_id="wf-1", stage="screening", target={}, parameters={}, metadata={})
    assert plugin.validate(pi) is False


def test_screening_plugin_validate_with_structure():
    plugin = ScreeningPlugin()
    struct_data = StructureResult(
        pdb_path=Path("/tmp/test.pdb"),
        protein_sequence="MKFLILFNILV",
        source="pdb",
    )
    mock_artifact = Artifact(
        "ProteinStructure",
        ArtifactMeta("id", "pdb", "1.0", datetime.now(), "hash"),
        struct_data,
    )
    upstream = PluginResult(status="SUCCESS", outputs={"ProteinStructure": mock_artifact})
    pi = PluginInput(
        workflow_id="wf-1", stage="screening",
        target={"structure": upstream},
        parameters={}, metadata={},
    )
    # Should validate (has ProteinStructure) — but may fail on lazy import of model deps
    assert plugin.validate(pi) is True
```

- [ ] **Step 5: Run tests**

```bash
cd /home/dongl/drug_discovery/DI2 && /home/dongl/miniconda3/envs/geometric/bin/python -m pytest tests/test_screening_plugin.py -v
```
Expected: 4 passed

---

### Task 5: ADMETPlugin (simple)

**Files:**
- Create: `plugins/admet/simple/__init__.py`
- Create: `tests/test_admet_plugin.py`

- [ ] **Step 1: Write ADMETPlugin**

```python
"""ADMETPlugin — simplified rule-based ADMET filtering via RDKit."""
from __future__ import annotations

from datetime import datetime
import logging

from rdkit import Chem
from rdkit.Chem import Descriptors, QED, rdMolDescriptors

from core.plugin import BasePlugin
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta
from core.contracts import ADMETResult, ADMETCompoundProfile

logger = logging.getLogger(__name__)

# PAINS substructure SMARTS patterns (simplified subset)
_PAINS_SMARTS = [
    "O=C(NN=Cc1ccccc1)c2ccccc2",      # acyl hydrazone
    "O=C1C(=O)N(c2ccccc2)c3ccccc13",  # quinone
    "C=C(C=O)c1ccccc1",               # cinnamaldehyde
    "C1=CC=C(C=C1)S(=O)(=O)N",        # sulfonamide
    "O=C(Nc1ccccc1)c2ccc(N)cc2",      # amino-benzamide
]


def _compute_qed(mol: Chem.Mol) -> float:
    """Quantitative Estimate of Drug-likeness."""
    return float(QED.qed(mol))


def _compute_sa_score(mol: Chem.Mol) -> float:
    """Simplified Synthetic Accessibility score (1=easy, 10=hard).

    Based on fragment contributions and complexity markers.
    """
    mw = Descriptors.MolWt(mol)
    rot_bonds = rdMolDescriptors.CalcNumRotatableBonds(mol)
    rings = rdMolDescriptors.CalcNumRings(mol)
    # Simplified SA score formula
    sa = (mw / 100.0) + rot_bonds * 0.5 + rings * 0.3
    return round(min(max(sa, 1.0), 10.0), 1)


def _check_lipinski(mol: Chem.Mol) -> tuple[bool, int, dict]:
    """Lipinski Rule of 5. Returns (pass, violations, details)."""
    mw = Descriptors.MolWt(mol)
    logp = Descriptors.MolLogP(mol)
    hbd = rdMolDescriptors.CalcNumHBD(mol)
    hba = rdMolDescriptors.CalcNumHBA(mol)

    violations = 0
    details = {"molecular_weight": mw, "logp": logp, "hbd": hbd, "hba": hba}

    if mw > 500:
        violations += 1
    if logp > 5:
        violations += 1
    if hbd > 5:
        violations += 1
    if hba > 10:
        violations += 1

    return violations <= 1, violations, details


def _check_pains(mol: Chem.Mol) -> bool:
    """Check for PAINS (Pan-Assay Interference Compounds) substructures."""
    for pattern in _PAINS_SMARTS:
        pat = Chem.MolFromSmarts(pattern)
        if pat and mol.HasSubstructMatch(pat):
            return True
    return False


class ADMETPlugin(BasePlugin):
    plugin_id = "simple"
    plugin_name = "Simple Rule-Based ADMET Filter"
    plugin_version = "1.0.0"
    plugin_type = "admet"
    supported_inputs = ["ScreeningResult"]
    supported_outputs = ["ADMETResult"]

    def initialize(self, config: dict) -> None:
        self._models = config.get("models", ["qed", "sa_score", "lipinski", "pains"])

    def validate(self, input: PluginInput) -> bool:
        if "screening" not in input.target:
            return False
        return "ScreeningResult" in input.target["screening"].outputs

    def run(self, input: PluginInput) -> PluginResult:
        screening_artifact = input.target["screening"].outputs["ScreeningResult"]
        screening_data = screening_artifact.data
        compounds = screening_data.ranked_compounds

        profiles = []
        risk_flags = []

        for c in compounds:
            mol = Chem.MolFromSmiles(c.smiles)
            if mol is None:
                continue

            profile = ADMETCompoundProfile(compound_id=c.compound_id, smiles=c.smiles)

            if "qed" in self._models:
                profile = ADMETCompoundProfile(
                    **{**profile.__dict__, "qed": _compute_qed(mol)}
                )

            if "sa_score" in self._models:
                profile = ADMETCompoundProfile(
                    **{**profile.__dict__, "sa_score": _compute_sa_score(mol)}
                )

            if "lipinski" in self._models:
                lp_pass, lp_violations, lp_details = _check_lipinski(mol)
                profile = ADMETCompoundProfile(
                    **{**profile.__dict__,
                       "lipinski_pass": lp_pass,
                       "lipinski_violations": lp_violations,
                       "molecular_weight": lp_details["molecular_weight"],
                       "logp": lp_details["logp"],
                       "hbd": lp_details["hbd"],
                       "hba": lp_details["hba"]}
                )
                if not lp_pass:
                    risk_flags.append(f"{c.compound_id}: Lipinski violations ({lp_violations})")

            if "pains" in self._models:
                is_pains = _check_pains(mol)
                profile = ADMETCompoundProfile(
                    **{**profile.__dict__, "pains_flag": is_pains}
                )
                if is_pains:
                    risk_flags.append(f"{c.compound_id}: PAINS filter hit")

            profiles.append(profile)

        result = ADMETResult(
            profiles=profiles,
            risk_flags=risk_flags,
            summary=f"{len(profiles)} compounds tested, {len(risk_flags)} risk flags",
        )

        meta = ArtifactMeta(
            artifact_id=f"admet-{input.workflow_id}",
            produced_by=self.plugin_id,
            plugin_version=self.plugin_version,
            created_at=datetime.now(),
            checksum="TODO-admet-checksum",
        )

        return PluginResult(
            status="SUCCESS",
            outputs={"ADMETResult": Artifact("ADMETResult", meta=meta, data=result)},
            metrics={"compounds_tested": len(profiles), "risk_flags": len(risk_flags)},
            logs=[result.summary],
        )

    def postprocess(self, result: PluginResult) -> PluginResult:
        return result
```

- [ ] **Step 2: Write test**

```python
"""Tests for ADMETPlugin."""
from datetime import datetime
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta
from core.contracts import ScreeningResult, ScoredCompound
from plugins.admet.simple import ADMETPlugin, _compute_qed, _check_lipinski
from rdkit import Chem


def test_admet_plugin_metadata():
    plugin = ADMETPlugin()
    assert plugin.plugin_id == "simple"
    assert plugin.plugin_type == "admet"


def test_qed_computation():
    mol = Chem.MolFromSmiles("CCO")
    qed = _compute_qed(mol)
    assert 0.0 <= qed <= 1.0


def test_lipinski_pass():
    mol = Chem.MolFromSmiles("CCO")  # ethanol — small, passes easily
    lp_pass, violations, details = _check_lipinski(mol)
    assert lp_pass is True
    assert violations == 0


def test_lipinski_fail_high_mw():
    # PEG-2000 approximate — high MW should violate
    mol = Chem.MolFromSmiles("C" * 80 + "O")  # large alkane
    lp_pass, violations, details = _check_lipinski(mol)
    # Should have violations due to high MW and LogP
    assert violations >= 1


def test_admet_run_with_mock_screening():
    plugin = ADMETPlugin()
    plugin.initialize({"models": ["qed", "lipinski"]})

    compounds = [
        ScoredCompound(compound_id="C001", smiles="CCO", ai_score=0.9),
        ScoredCompound(compound_id="C002", smiles="CCN", ai_score=0.8),
    ]
    screening = ScreeningResult(ranked_compounds=compounds)
    mock_artifact = Artifact(
        "ScreeningResult",
        ArtifactMeta("id", "graphdta", "1.0", datetime.now(), "hash"),
        screening,
    )
    upstream = PluginResult(status="SUCCESS", outputs={"ScreeningResult": mock_artifact})
    pi = PluginInput(
        workflow_id="wf-1", stage="admet",
        target={"screening": upstream},
        parameters={}, metadata={},
    )

    result = plugin.run(pi)
    assert result.status == "SUCCESS"
    admet_artifact = result.outputs.get("ADMETResult")
    assert admet_artifact is not None
    assert len(admet_artifact.data.profiles) == 2
```

- [ ] **Step 3: Run tests**

```bash
cd /home/dongl/drug_discovery/DI2 && /home/dongl/miniconda3/envs/geometric/bin/python -m pytest tests/test_admet_plugin.py -v
```
Expected: 5 passed

---

### Task 6: ReportPlugin (html)

**Files:**
- Create: `plugins/report/html/__init__.py`
- Create: `plugins/report/html/generator.py` (adapted from DI1)
- Create: `tests/test_report_plugin.py`

- [ ] **Step 1: Copy DI1 report generator and adapt**

```bash
cp /home/dongl/drug_discovery/DI1/Target2Drug/report/generator.py /home/dongl/drug_discovery/DI2/plugins/report/html/generator.py
```

Update imports in generator.py:
- `from workflow.contracts import ReportResult` → `from core.contracts import ReportResult`
- `from annotation.fetcher import fetch_pubchem, fetch_chembl` → inline these in the report plugin or simplify

- [ ] **Step 2: Write ReportPlugin**

```python
"""ReportPlugin — generates HTML/JSON pipeline report."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
import json
import logging

from core.plugin import BasePlugin
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta
from core.contracts import ReportResult

logger = logging.getLogger(__name__)


class ReportPlugin(BasePlugin):
    plugin_id = "html"
    plugin_name = "HTML/JSON Report Generator"
    plugin_version = "1.0.0"
    plugin_type = "report"
    supported_inputs = [
        "AssessmentResult", "ProteinStructure", "PocketResult",
        "ScreeningResult", "DockingResult", "ADMETResult", "RankingResult"
    ]
    supported_outputs = ["ReportResult"]

    def initialize(self, config: dict) -> None:
        self._format = config.get("format", "html")
        self._output_dir = config.get("output_dir", "./output")

    def validate(self, input: PluginInput) -> bool:
        # Report always runs — it aggregates whatever is available
        return True

    def run(self, input: PluginInput) -> PluginResult:
        output_dir = Path(self._output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        report_data = {
            "workflow_id": input.workflow_id,
            "stages": {},
        }

        for stage_name, stage_result in input.target.items():
            stage_data = {
                "status": stage_result.status,
                "metrics": stage_result.metrics,
                "errors": stage_result.errors,
            }
            # Serialize artifact data if available
            for art_type, art in stage_result.outputs.items():
                try:
                    stage_data[art_type] = _serialize_artifact_data(art.data)
                except Exception:
                    stage_data[art_type] = str(art.data)
            report_data["stages"][stage_name] = stage_data

        # Write JSON report
        report_path = output_dir / f"report_{input.workflow_id}.json"
        with open(report_path, "w") as f:
            json.dump(report_data, f, indent=2, default=str)

        # Generate simple HTML
        html_path = output_dir / f"report_{input.workflow_id}.html"
        html_content = _generate_html_report(report_data)
        with open(html_path, "w") as f:
            f.write(html_content)

        result = ReportResult(report_json=report_path, report_html=html_path)

        meta = ArtifactMeta(
            artifact_id=f"report-{input.workflow_id}",
            produced_by=self.plugin_id,
            plugin_version=self.plugin_version,
            created_at=datetime.now(),
            checksum="TODO-report-checksum",
        )

        return PluginResult(
            status="SUCCESS",
            outputs={"ReportResult": Artifact("ReportResult", meta=meta, data=result)},
            metrics={"report_size_bytes": report_path.stat().st_size},
            logs=[f"Report written to {report_path}"],
        )

    def postprocess(self, result: PluginResult) -> PluginResult:
        return result


def _serialize_artifact_data(data) -> dict:
    """Convert contract dataclass to JSON-serializable dict."""
    if hasattr(data, "__dataclass_fields__"):
        result = {}
        for field_name in data.__dataclass_fields__:
            value = getattr(data, field_name)
            if isinstance(value, Path):
                result[field_name] = str(value)
            elif isinstance(value, list):
                result[field_name] = [
                    _serialize_artifact_data(item)
                    if hasattr(item, "__dataclass_fields__") else str(item)
                    for item in value
                ]
            else:
                result[field_name] = str(value)
        return result
    return {"value": str(data)}


def _generate_html_report(report_data: dict) -> str:
    """Generate a simple HTML report from pipeline data."""
    stages_html = ""
    for stage, data in report_data.get("stages", {}).items():
        status_color = {"SUCCESS": "green", "FAILED": "red", "SKIPPED": "gray"}.get(
            data.get("status", ""), "black"
        )
        stages_html += f"""
        <tr>
            <td>{stage}</td>
            <td style="color:{status_color}">{data.get("status")}</td>
            <td>{data.get("metrics", {})}</td>
        </tr>"""

    return f"""<!DOCTYPE html>
<html>
<head><title>DI-2 Pipeline Report</title></head>
<body>
    <h1>DI-2 Pipeline Report</h1>
    <p>Workflow ID: {report_data.get("workflow_id")}</p>
    <table border="1">
        <tr><th>Stage</th><th>Status</th><th>Metrics</th></tr>
        {stages_html}
    </table>
</body>
</html>"""
```

- [ ] **Step 3: Write test**

```python
"""Tests for ReportPlugin."""
from datetime import datetime
from pathlib import Path
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta
from core.contracts import ScreeningResult, ScoredCompound, StructureResult
from plugins.report.html import ReportPlugin


def test_report_plugin_metadata():
    plugin = ReportPlugin()
    assert plugin.plugin_id == "html"
    assert plugin.plugin_type == "report"


def test_report_plugin_always_validates():
    plugin = ReportPlugin()
    pi = PluginInput(workflow_id="wf-1", stage="report", target={}, parameters={}, metadata={})
    assert plugin.validate(pi) is True


def test_report_generates_json_and_html():
    plugin = ReportPlugin()
    plugin.initialize({"output_dir": "/tmp/di2-test-report"})

    compounds = [ScoredCompound("C001", "CCO", 0.9)]
    screening = ScreeningResult(ranked_compounds=compounds)
    mock_artifact = Artifact(
        "ScreeningResult",
        ArtifactMeta("id", "graphdta", "1.0", datetime.now(), "hash"),
        screening,
    )
    upstream = {"screening": PluginResult(status="SUCCESS", outputs={"ScreeningResult": mock_artifact})}
    pi = PluginInput(workflow_id="wf-test-rpt", stage="report", target=upstream, parameters={}, metadata={})

    result = plugin.run(pi)
    assert result.status == "SUCCESS"
    rpt_artifact = result.outputs["ReportResult"]
    assert rpt_artifact.data.report_json.exists()
    assert rpt_artifact.data.report_html.exists()
```

- [ ] **Step 4: Run tests**

```bash
cd /home/dongl/drug_discovery/DI2 && /home/dongl/miniconda3/envs/geometric/bin/python -m pytest tests/test_report_plugin.py -v
```
Expected: 3 passed

---

### Task 7: Update plugins.yaml + Full E2E Test

**Files:**
- Modify: `configs/plugins.yaml`
- Modify: `tests/test_e2e.py` (add real pipeline test)

- [ ] **Step 1: Update plugins.yaml**

Replace the existing content:
```yaml
# Plugin configuration — plugin_id per stage + plugin-level parameters
stages:
  assessment:
    plugin_id: null
    config: {}
  structure:
    plugin_id: pdb
    config:
      prefer_experimental: true
      max_resolution: 3.0
  pocket:
    plugin_id: fpocket
    config:
      top_pockets: 3
  screening:
    plugin_id: graphdta
    config:
      mode: zero_shot
      protein_model: esm2_t30_150M_UR50D
      ligand_model: ChemBERTa-77M-MLM
      mlp_weights: null
      projection_dim: 256
      batch_size: 256
      top_n: 500
      device: auto
  docking:
    plugin_id: null
    config: {}
  admet:
    plugin_id: simple
    config:
      models: [qed, sa_score, lipinski, pains]
  ranking:
    plugin_id: null
    config: {}
  report:
    plugin_id: html
    config:
      format: html
      output_dir: ./output
```

- [ ] **Step 2: Add E2E test for real plugins**

Append to `tests/test_e2e.py`:
```python
def test_real_plugins_discovered():
    """Verify the 5 real plugins are discovered alongside null plugins."""
    from pathlib import Path
    from core.plugin_manager import PluginManager
    pm = PluginManager()
    metas = pm.discover(Path(__file__).parent.parent / "plugins")
    plugin_ids = {m.plugin_id for m in metas}
    # Real plugins
    assert "pdb" in plugin_ids, "StructurePlugin not discovered"
    assert "fpocket" in plugin_ids, "PocketPlugin not discovered"
    assert "graphdta" in plugin_ids, "ScreeningPlugin not discovered"
    assert "simple" in plugin_ids, "ADMETPlugin not discovered"
    assert "html" in plugin_ids, "ReportPlugin not discovered"
    # Null plugins still present
    assert "null" in plugin_ids


def test_real_plugins_are_registered():
    """Verify all plugins can be registered without conflicts."""
    from pathlib import Path
    from core.plugin_manager import PluginManager
    pm = PluginManager()
    metas = pm.discover(Path(__file__).parent.parent / "plugins")
    for meta in metas:
        pm.register(meta.cls)
    assert len(pm.list_by_type("structure")) >= 2  # null + pdb
    assert len(pm.list_by_type("admet")) >= 2      # null + simple


def test_admet_plugin_run_standalone():
    """Run ADMETPlugin standalone with mock screening input."""
    from datetime import datetime
    from core.models import PluginInput, PluginResult
    from core.artifact import Artifact, ArtifactMeta
    from core.contracts import ScreeningResult, ScoredCompound
    from plugins.admet.simple import ADMETPlugin

    plugin = ADMETPlugin()
    plugin.initialize({"models": ["qed", "lipinski"]})

    compounds = [ScoredCompound("C001", "CCO", 0.9)]
    screening = ScreeningResult(ranked_compounds=compounds)
    mock_artifact = Artifact(
        "ScreeningResult",
        ArtifactMeta("id", "graphdta", "1.0", datetime.now(), "hash"),
        screening,
    )
    upstream = {"screening": PluginResult(status="SUCCESS", outputs={"ScreeningResult": mock_artifact})}
    pi = PluginInput(workflow_id="wf-admet-test", stage="admet", target=upstream, parameters={}, metadata={})

    result = plugin.run(pi)
    assert result.status == "SUCCESS"
    assert len(result.outputs["ADMETResult"].data.profiles) == 1
```

- [ ] **Step 3: Run all tests**

```bash
cd /home/dongl/drug_discovery/DI2 && /home/dongl/miniconda3/envs/geometric/bin/python -m pytest tests/ -v --tb=short
```
Expected: All tests pass (Phase 1 52 + Phase 2 additions ≈ 80 tests)

---

## Implementation Order

```
Task 1 → Contracts (foundation)
Task 2 → StructurePlugin (lightest dependency)
Task 3 → PocketPlugin (light dependency)
Task 4 → ScreeningPlugin (heaviest — PyTorch/transformers)
Task 5 → ADMETPlugin (RDKit only, fast)
Task 6 → ReportPlugin (aggregates upstream)
Task 7 → plugins.yaml update + E2E
```
