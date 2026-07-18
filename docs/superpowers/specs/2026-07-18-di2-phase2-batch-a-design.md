# DI2 Phase 2 Batch A — Plugin Migration Design v1.0

**Status:** Design Approved
**Date:** 2026-07-18
**Project:** Discovery Intelligence 2 (DI-2) — Phase 2 Batch A Plugin Migration

This document defines the migration of DI1 (Target2Drug) algorithm modules
into DI-2 BasePlugin implementations, plus a new simplified ADMET plugin.

------------------------------------------------------------------------

# 1. Scope

## Batch A — Four Real Plugins + One New Simplified Plugin

| Plugin | plugin_id | Source | Key Dependencies |
|--------|-----------|--------|------------------|
| StructurePlugin | `pdb` | DI1 structure/ (resolver.py, preparation.py) | Bio.PDB, requests |
| PocketPlugin | `fpocket` | DI1 pocket/ (fpocket.py) | fPocket executable |
| ScreeningPlugin | `graphdta` | DI1 screening/ + GraphDTA models/ | PyTorch, transformers |
| ADMETPlugin | `simple` | New (simplified) | RDKit only |
| ReportPlugin | `html` | DI1 report/ + annotation/ | Jinja2 |

## Out of Scope (Batch B)

- assessment (10+ sub-modules, offline DB)
- docking (AutoDock Vina binary dependency)
- admet full AI version (ADMET-AI)
- ranking (requires all upstream outputs)

------------------------------------------------------------------------

# 2. Artifact Contracts

## 2.1 Source

Contracts are copied directly from DI1 `workflow/contracts.py` into
DI2 `core/contracts.py`. All dataclasses remain frozen (immutable).

## 2.2 Contract Types

```python
@dataclass(frozen=True)
class StructureResult:
    pdb_path: Path
    protein_sequence: str
    source: Literal["pdb", "alphafold"]
    resolution: Optional[float] = None
    uniprot_id: Optional[str] = None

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

@dataclass(frozen=True)
class ScreeningConfig:
    mode: Literal["zero_shot", "mlp"] = "zero_shot"
    protein_model: str = "esm2_t30_150M_UR50D"
    ligand_model: str = "ChemBERTa-77M-MLM"
    mlp_weights: Optional[Path] = None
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

@dataclass(frozen=True)
class ADMETResult:
    admet_profile: dict[str, Any]     # {model_name: result_dict}
    risk_flags: list[str]              # Flagged risks
    summary: str                       # One-line summary

@dataclass(frozen=True)
class ReportResult:
    report_json: Path
    report_html: Optional[Path] = None
```

Note: `CompoundLibrary` and its `Compound` dataclass (from DI1
`screening/compound_library.py`) are moved into DI2 as internal
implementation details of the screening plugin — not shared contracts.

------------------------------------------------------------------------

# 3. Plugin Designs

## 3.1 StructurePlugin (`plugins/structure/pdb/`)

```python
class StructurePlugin(BasePlugin):
    plugin_id = "pdb"
    plugin_name = "PDB/AlphaFold Structure Resolver"
    plugin_version = "1.0.0"
    plugin_type = "structure"
    supported_inputs = ["AssessmentResult"]
    supported_outputs = ["ProteinStructure"]

    # Lifecycle:
    initialize(config) → store prefer_experimental, max_resolution
    validate(input) → check gene_symbol in input.metadata
    run(input) → resolve_uniprot() → search_pdb() or download_from_alphafold() → clean_pdb()
        Returns PluginResult with Artifact(type="ProteinStructure", data=StructureResult(...))
    postprocess(result) → pass-through
```

**Migration:** Copy `structure/resolver.py` and `structure/preparation.py` as-is.
The `run()` method replaces `__init__.py`'s adapter logic.

**Key functions retained:**
- `resolve_uniprot(gene_symbol: str) → str`
- `search_pdb(uniprot_id: str, max_resolution: float) → Optional[dict]`
- `download_structure(info, uniprot_id) → Tuple[Path, str]`
- `download_from_alphafold(uniprot_id: str) → Path`
- `clean_pdb(pdb_path: Path) → Tuple[Path, str]`

## 3.2 PocketPlugin (`plugins/pocket/fpocket/`)

```python
class PocketPlugin(BasePlugin):
    plugin_id = "fpocket"
    plugin_name = "fPocket Binding Site Detector"
    plugin_version = "1.0.0"
    plugin_type = "pocket"
    supported_inputs = ["ProteinStructure"]
    supported_outputs = ["PocketResult"]

    # Lifecycle:
    run(input) → get pdb_path from input.target["structure"].outputs["ProteinStructure"].data
        → subprocess.run(["fpocket", "-f", pdb_path]) → parse *_info.txt
        → return PluginResult with PocketResult artifact
```

**Migration:** Copy `pocket/fpocket.py` as-is. `run_fpocket(pdb_path, top_n) → List[Pocket]`
is the core function.

**Fallback:** If fPocket is not installed, return a single default Pocket
(same as DI1 behavior).

## 3.3 ScreeningPlugin (`plugins/screening/graphdta/`)

```python
class ScreeningPlugin(BasePlugin):
    plugin_id = "graphdta"
    plugin_name = "GraphDTA Zero-Shot Screening"
    plugin_version = "1.0.0"
    plugin_type = "screening"
    supported_inputs = ["ProteinStructure"]
    supported_outputs = ["ScreeningResult"]

    # Lifecycle:
    initialize(config) → build ScreeningConfig from config dict
    validate(input) → check that ProteinStructure artifact has protein_sequence
    run(input) → 1. Load compound library (from DI1)
                 2. Encode protein sequence with ESM2
                 3. Encode all ligands with ChemBERTa
                 4. Compute cosine similarity
                 5. Return top-N ranked compounds
                 → PluginResult with ScreeningResult artifact
    postprocess(result) → pass-through
    cleanup() → release GPU memory (torch.cuda.empty_cache())
```

**Migration:**
- Copy `screening/compound_library.py` — CompoundLibrary, Compound
- Copy `screening/protein_encoder.py` — ProteinEncoder (ESM2)
- Copy `screening/ligand_encoder.py` — LigandEncoder (ChemBERTa)
- Copy `screening/zero_shot.py` — run_zero_shot_screening()
- Use model weights from DI1 `models/` directory

**Dependency check:** The DI1 `_check_dependencies()` pattern is retained in
`initialize()` — raises `PluginError` if torch/transformers not available.

## 3.4 ADMETPlugin (`plugins/admet/simple/`)

```python
class ADMETPlugin(BasePlugin):
    plugin_id = "simple"
    plugin_name = "Simple Rule-Based ADMET Filter"
    plugin_version = "1.0.0"
    plugin_type = "admet"
    supported_inputs = ["ScreeningResult"]
    supported_outputs = ["ADMETResult"]

    # Lifecycle:
    run(input) → for each compound in ScreeningResult.ranked_compounds:
        - QED (Quantitative Estimate of Drug-likeness) via RDKit
        - SA Score (Synthetic Accessibility) via RDKit
        - Lipinski Rule of 5 (MW, LogP, HBD, HBA) via RDKit
        - PAINS filter check via RDKit
        → return ADMETResult artifact with per-compound profiles and risk flags
```

**Implementation (pure RDKit):**
- `compute_qed(smiles) → float` — via `rdkit.Chem.QED.qed()`
- `compute_sa_score(smiles) → float` — via `rdkit.Chem.rdMolDescriptors`
- `check_lipinski(smiles) → dict` — MW≤500, LogP≤5, HBD≤5, HBA≤10
- `check_pains(smiles) → bool` — PAINS substructure filter

Reuses DI1 `ranking/filters.py` functions where applicable
(compute_drug_likeness, check_pains, compute_sa_score).

Configurable via plugins.yaml: `models: [qed, sa_score, lipinski, pains]`
to selectively enable/disable filters.

## 3.5 ReportPlugin (`plugins/report/html/`)

```python
class ReportPlugin(BasePlugin):
    plugin_id = "html"
    plugin_name = "HTML/JSON Report Generator"
    plugin_version = "1.0.0"
    plugin_type = "report"
    supported_inputs = ["AssessmentResult", "ProteinStructure", "PocketResult",
                        "ScreeningResult", "DockingResult", "ADMETResult",
                        "RankingResult"]
    supported_outputs = ["ReportResult"]

    # Lifecycle:
    run(input) → 1. Collect all upstream artifacts from input.target
                 2. Annotate top-N compounds (PubChem/ChEMBL — from DI1 annotation/)
                 3. Build JSON report from all stage results
                 4. Render HTML via Jinja2 (or fallback inline HTML)
                 5. Write report files to output_dir
                 → PluginResult with ReportResult artifact
```

**Migration:**
- Copy DI1 `report/generator.py` — core report logic
- Copy DI1 `annotation/fetcher.py` — PubChem/ChEMBL annotation (merged into this plugin)
- Merge annotation module's functionality into report plugin (simplifies structure)

------------------------------------------------------------------------

# 4. Plugin Migration Pattern

Every DI1 module follows the same transformation:

```
DI1 (adapter pattern):               DI2 (BasePlugin pattern):
──────────────────────                ──────────────────────────
__init__.py:                          __init__.py:
  def run(ctx) → ctx                    class XxxPlugin(BasePlugin):
  - reads ctx.previous["X"]            - reads input.target["X"].outputs
  - reads ctx.config["X"]              - reads input.parameters
  - creates new PipelineContext        - returns PluginResult
```

**Key mapping:**
- `ctx.previous["upstream"]` → `input.target["upstream"].outputs["ArtifactType"].data`
- `ctx.config["section"]["key"]` → `input.parameters["key"]`
- `PipelineContext(...)` return → `PluginResult(status="SUCCESS", outputs={...})`
- Exception → `PluginResult(status="FAILED", errors=[str(e)])`

------------------------------------------------------------------------

# 5. plugins.yaml (Updated)

```yaml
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
```

------------------------------------------------------------------------

# 6. Directory Structure (Phase 2 Additions)

```
di2/
├── plugins/
│   ├── structure/pdb/__init__.py       ← StructurePlugin
│   ├── pocket/fpocket/__init__.py      ← PocketPlugin
│   ├── screening/graphdta/             ← ScreeningPlugin
│   │   ├── __init__.py
│   │   ├── compound_library.py         ← from DI1
│   │   ├── protein_encoder.py          ← from DI1
│   │   ├── ligand_encoder.py           ← from DI1
│   │   └── zero_shot.py               ← from DI1
│   ├── admet/simple/__init__.py        ← ADMETPlugin (new)
│   └── report/html/                    ← ReportPlugin
│       ├── __init__.py
│       └── generator.py               ← from DI1 report/ + annotation/
├── core/
│   └── contracts.py                    ← Artifact contract dataclasses
├── models/                             ← ML model weights (symlink or copy from DI1)
│   ├── esm2_t30_150M_UR50D/
│   └── ChemBERTa-77M-MLM/
└── configs/
    └── plugins.yaml                    ← Updated plugin_id assignments
```

------------------------------------------------------------------------

# 7. Testing Strategy

| Test Type | Scope |
|-----------|-------|
| Unit tests | Each plugin's core functions tested independently |
| Plugin contract tests | Each plugin tested against BasePlugin interface |
| Integration tests | Adjacent plugin pairs (structure→pocket, screening→admet) |
| End-to-end | Full pipeline with all 5 real plugins + remaining nulls |

Where DI1 has existing test files (`test_structure.py`, `test_pocket.py`,
`test_screening.py`, `test_ranking.py`, `test_report.py`), adapt them to
work with the new PluginInput/PluginResult interface.

------------------------------------------------------------------------

# 8. Acceptance Criteria

1. `StructurePlugin` resolves PDB/AlphaFold for a given gene symbol
2. `PocketPlugin` detects binding pockets from PDB structure (or returns default)
3. `ScreeningPlugin` ranks a compound library against a target protein sequence
4. `ADMETPlugin` computes QED, SA Score, Lipinski, and PAINS for each compound
5. `ReportPlugin` generates JSON + HTML report from all upstream artifacts
6. Full pipeline: `python scripts/run_pipeline.py --gene EGFR` completes
   with structure, pocket, screening, admet, and report stages producing real output
7. All unit and integration tests pass

------------------------------------------------------------------------

# 9. Dependencies

Install for Batch A:

```bash
pip install biopython requests            # structure
# fpocket must be installed separately    # pocket (system package)
pip install torch transformers            # screening
# RDKit already installed                 # admet
pip install jinja2                        # report
```

------------------------------------------------------------------------

End of DI2 Phase 2 Batch A Design v1.0.
