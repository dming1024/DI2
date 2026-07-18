# DI-2: Discovery Intelligence Platform v2.0

A plugin-based, configuration-driven drug discovery pipeline framework.
DI-2 refactors the DI-1 (Target2Drug) monolithic workflow into replaceable
plugins with a standardized lifecycle, typed artifact contracts, and
event-based structured logging.

---

## Architecture

```text
                    WorkflowContext
                    (config, logger, cache, artifact_store)
                           │
                    Workflow Engine
                    (8 fixed stages, depends only on Plugin Interface)
                           │
                    Plugin Manager
                    (discover, register, get, validate)
                           │
                    BasePlugin (ABC)
                    (initialize → validate → run → postprocess → cleanup)
                           │
              ┌────────┬──────┼──────┬────────┐
           Artifact  Artifact  Artifact  Artifact  Artifact
```

**Core principles:**
- Workflow never calls algorithm implementations directly
- Plugins never call each other
- Plugin selection is configuration-driven (YAML)
- All inter-plugin data flows through typed, immutable Artifacts
- Plugins are discovered, registered, and validated by PluginManager

---

## Project Structure

```
DI2/
├── core/                          # Framework (10 modules)
│   ├── plugin.py                  #   BasePlugin (ABC) + PluginMeta
│   ├── plugin_manager.py          #   PluginManager (discovery, registry)
│   ├── workflow_engine.py         #   WorkflowEngine (8-stage pipeline)
│   ├── workflow_context.py        #   WorkflowContext (runtime state)
│   ├── artifact.py                #   Artifact, ArtifactMeta, ArtifactStore
│   ├── models.py                  #   PluginInput, PluginResult
│   ├── contracts.py               #   13 frozen dataclass contract types
│   ├── config.py                  #   ConfigManager (Load→Merge→Resolve→Validate→Freeze)
│   ├── logging.py                 #   StructuredLogger (event-based JSON)
│   └── cache.py                   #   CacheManager (compound key + TTL + stats)
├── plugins/                       # Plugin implementations (13 real + 5 null)
│   ├── assessment/
│   │   ├── null/                  #   No-op demo plugin
│   │   └── sample/                #   Target Assessment (sample_data + scoring)
│   ├── structure/
│   │   ├── null/
│   │   └── pdb/                   #   PDB/AlphaFold Structure Resolver
│   ├── pocket/
│   │   ├── null/
│   │   └── fpocket/              #   fPocket Binding Site Detector
│   ├── screening/
│   │   ├── null/
│   │   └── graphdta/             #   GraphDTA Zero-Shot AI Screening
│   ├── docking/
│   │   ├── null/
│   │   └── vina/                  #   AutoDock Vina Molecular Docking
│   ├── admet/
│   │   ├── null/
│   │   ├── simple/               #   Rule-based ADMET (QED/Lipinski/PAINS)
│   │   └── admet_ai/             #   ADMET-AI Deep Learning Predictor
│   ├── ranking/
│   │   ├── null/
│   │   └── weighted/             #   Weighted Consensus Ranking
│   └── report/
│       ├── null/
│       └── html/                  #   HTML/JSON Report Generator
├── configs/                       # YAML configuration (3-layer)
│   ├── global.yaml                #   Framework: paths, runtime
│   ├── workflow.yaml              #   Workflow: stages, failure policy, retry
│   ├── plugins.yaml               #   Plugins: plugin_id per stage + parameters
│   ├── logging.yaml               #   Logging: level, output, format
│   └── cache.yaml                 #   Cache: TTL, backend, limits
├── workflow/                      # Workflow definitions
├── scripts/
│   └── run_pipeline.py            # CLI entry point
├── tests/                         # 17 test files (96 tests)
├── models →                       # Symlink to ML model weights
├── output/                        # Generated reports (JSON + HTML)
├── cache/
└── logs/
```

---

## Quick Start

### Prerequisites

- Python 3.10+ (conda environment `geometric`)
- PyTorch 2.11+cu128 (GPU) or 2.6+cu124 (CPU)
- RDKit
- PyTorch Geometric

### Installation

```bash
# Activate the conda environment
conda activate geometric

# Core dependencies
pip install pyyaml pytest

# ML dependencies (for screening plugin)
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu128
pip install torch-geometric transformers biopython requests

# Docking dependency
pip install vina

# ADMET (uses built-in RDKit, no extra install needed)

# Model weights (symlink from DI1)
ln -sf ../DI1/Target2Drug/models models
```

### Run the Pipeline

```bash
# Full 8-stage pipeline (all real plugins, 100-compound built-in library)
python scripts/run_pipeline.py --gene EGFR --disease NSCLC

# With custom compound library (CSV file)
python scripts/run_pipeline.py --gene EGFR --library data/compounds.csv

# Custom config directory
python scripts/run_pipeline.py --gene BRCA1 --config ./configs --output ./my-results

# Help
python scripts/run_pipeline.py --help
```

### Compound Library

The screening stage needs a compound library to screen against the target protein.
Three loading methods are supported:

```bash
# 1. CSV file (recommended for dynamic libraries)
python scripts/run_pipeline.py --gene EGFR --library data/compounds.csv

# 2. TSV file
python scripts/run_pipeline.py --gene EGFR --library my_library.tsv

# 3. No file specified — uses built-in 100-compound sample set
python scripts/run_pipeline.py --gene EGFR
```

**File format** (CSV or TSV, first row is header):

```csv
compound_id,smiles
ASPIRIN,CC(=O)OC1=CC=CC=C1C(=O)O
IBUPROFEN,CC(C)CC1=CC=C(C=C1)C(C)C(=O)O
CAFFEINE,CN1C=NC2=C1C(=O)N(C(=O)N2C)C
```

Column order is flexible — the `load_from_smiles_file()` method accepts
optional `id_col` and `smiles_col` parameters (default: column 0 and 1).

**How it flows through the pipeline:**

```text
--library data/compounds.csv
       │
       ▼
  CLI → init_params["library_file"]
       │
       ▼
  WorkflowEngine → PluginInput.metadata["library_file"]
       │
       ▼
  ScreeningPlugin.run() → CompoundLibrary.load_from_smiles_file(path)
```

To update the compound library, simply replace or edit `data/compounds.csv`
and re-run the pipeline — no code changes needed.

### Run Tests

```bash
pytest tests/ -v
# 96 passed, 0 failed
```

---

## Workflow Stages

| # | Stage       | Active Plugin  | Input Artifacts                        | Output Artifact    |
|---|-------------|----------------|----------------------------------------|--------------------|
| 1 | assessment  | `sample`       | (gene symbol)                          | AssessmentResult   |
| 2 | structure   | `pdb`          | AssessmentResult                       | ProteinStructure   |
| 3 | pocket      | `fpocket`      | ProteinStructure                       | PocketResult       |
| 4 | screening   | `graphdta`     | ProteinStructure                       | ScreeningResult    |
| 5 | docking     | `vina`         | Structure + Pocket + Screening         | DockingResult      |
| 6 | admet       | `simple`       | ScreeningResult                        | ADMETResult        |
| 7 | ranking     | `weighted`     | Screening + Docking + ADMET            | RankingResult      |
| 8 | report      | `html`         | All upstream results                   | ReportResult       |

---

## Configuration System

DI-2 uses a 3-layer YAML configuration:

| Layer            | Files                          | Scope                     |
|------------------|--------------------------------|---------------------------|
| Framework Config | `global.yaml`, `logging.yaml`, `cache.yaml` | Runtime infrastructure |
| Workflow Config  | `workflow.yaml`                | Stages, failure policy, timeout, retry |
| Plugin Config    | `plugins.yaml`                 | `plugin_id` per stage + plugin parameters |

### Example: Switching Screening Models

Edit `configs/plugins.yaml`:

```yaml
stages:
  screening:
    plugin_id: drugban       # Switch from graphdta to DrugBAN
    config:
      batch_size: 256
      top_n: 500
```

No code changes needed — the PluginManager resolves the new plugin at runtime.

---

## Plugin Development

### Creating a New Plugin

```python
from core.plugin import BasePlugin
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta
from core.contracts import YourResultType

class MyNewPlugin(BasePlugin):
    plugin_id = "my-plugin"
    plugin_name = "My New Plugin"
    plugin_version = "1.0.0"
    plugin_type = "screening"     # Must match a stage name
    supported_inputs = ["ProteinStructure"]
    supported_outputs = ["ScreeningResult"]

    def initialize(self, config: dict) -> None:
        self._param = config.get("key", "default")

    def validate(self, input: PluginInput) -> bool:
        return "structure" in input.target

    def run(self, input: PluginInput) -> PluginResult:
        # 1. Read upstream artifact
        struct = input.target["structure"].outputs["ProteinStructure"].data
        # 2. Compute
        result = YourResultType(...)
        # 3. Wrap in Artifact + PluginResult
        meta = ArtifactMeta(...)
        return PluginResult(
            status="SUCCESS",
            outputs={"ScreeningResult": Artifact("ScreeningResult", meta, result)},
        )

    def postprocess(self, result: PluginResult) -> PluginResult:
        return result
```

Place the plugin at `plugins/<stage>/<plugin_id>/__init__.py`.
The PluginManager auto-discovers it at startup.

---

## Artifact Contracts

All data flowing between plugins is typed via frozen dataclasses in `core/contracts.py`:

```python
StructureResult     # pdb_path, protein_sequence, source, resolution
PocketResult        # pockets: List[Pocket]
ScreeningResult     # ranked_compounds: List[ScoredCompound]
DockingResult       # poses: List[DockedPose]
ADMETResult         # profiles: List[ADMETCompoundProfile]
RankingResult       # hits: List[RankedHit]
ReportResult        # report_json, report_html
```

Every Artifact carries provenance metadata (producer, version, timestamp, checksum).

---

## Logging

All events are emitted as structured JSON:

```json
{
  "event": "PLUGIN_FINISHED",
  "timestamp": "2026-07-18T09:30:00Z",
  "workflow_id": "2babbf6e",
  "run_id": "c00f8a2f",
  "stage": "screening",
  "plugin_id": "graphdta",
  "plugin_version": "1.0.0",
  "level": "INFO",
  "payload": {
    "status": "SUCCESS",
    "metrics": {"num_compounds": 100, "elapsed_seconds": 1.9}
  }
}
```

Standard events: `WORKFLOW_STARTED`, `STAGE_STARTED`, `PLUGIN_INITIALIZED`,
`PLUGIN_FINISHED`, `PLUGIN_ERROR`, `STAGE_SKIPPED`, `WORKFLOW_COMPLETED`, `WORKFLOW_FAILED`.

---

## Cache System

Cache keys are compound to prevent false hits:

```text
workflow_id + stage + plugin_id + config_hash + artifact_hash
```

Changing any of these — plugin, config, or input data — produces a different cache key.

CacheManager API: `get`, `put`, `exists`, `invalidate`, `clear`, `cleanup`, `stats`.

---

## DI-1 vs DI-2 Comparison

| Aspect               | DI-1                          | DI-2                            |
|----------------------|-------------------------------|---------------------------------|
| Stage implementation | Hard-coded                    | Plugin (replaceable via config) |
| Algorithm coupling   | Workflow imports algorithms   | Workflow depends on Plugin Interface |
| Module selection     | Code-level imports            | Configuration-driven (YAML)     |
| Plugin lifecycle     | `run()` only                   | init → validate → run → postprocess → cleanup |
| Data flow            | `dict` via `ctx.previous`      | Typed `Artifact` with provenance |
| Plugin management    | None                          | PluginManager (discovery, registry, version) |
| Logging              | Ad-hoc `print` / `logging`     | Structured JSON events           |
| Caching              | None                          | Compound-key with TTL and stats  |

---

## Testing

```bash
pytest tests/ -v          # 96 tests, 0 failures
pytest tests/ -q          # Quiet mode
pytest tests/test_e2e.py  # End-to-end pipeline
```

Test categories:
- **Unit tests** — Each core component tested in isolation
- **Plugin tests** — Each plugin tested for metadata + lifecycle
- **Integration tests** — PluginManager + WorkflowEngine + ConfigManager
- **E2E test** — Full 8-stage pipeline with real plugins

---

## Known Limitations

| Issue        | Status | Detail |
|-------------|--------|--------|
| **GPU (RTX 5060)** | ✅ Working | PyTorch 2.11+cu128 supports sm_120 Blackwell |
| **Compound Library** | ✅ 100 compounds | FDA-approved drug-like molecules; also supports CSV/TSV loading |
| **Pocket Detection** | ⚠️ Protein center-of-mass | fPocket not installed. P2Rank integration in progress. Fallback computes center from Bio.PDB |
| **ADMET-AI** | ⚠️ Simple default | Requires `torch==2.5.0` (conflicts with GPU PyTorch 2.11). `simple` plugin covers QED/Lipinski/PAINS |
| **.pyc cache** | ⚠️ Use `-B` flag | ProcessPoolExecutor with fork may use stale .pyc. Run with `python -B` or clear `__pycache__/` after edits |

---

## Development Roadmap

| Phase | Status   | Deliverable                                    |
|-------|----------|------------------------------------------------|
| 1     | ✅ Done  | Core Framework (8 components, 52 tests)        |
| 2A    | ✅ Done  | 5 plugins: structure, pocket, screening, admet, report |
| 2B    | ✅ Done  | 4 plugins: assessment, docking, admet-ai, ranking |
| 3     | 🔜 Next  | Full pipeline regression, DI-1 result validation |
| 4     | 📋 Planned | DI-2 v1.0 release + documentation              |

### Future (DI-3)

DI-3 introduces intelligent planning and agent-based discovery:
- Discovery Planner
- Agent-based orchestration
- Cross-workflow Memory
- Knowledge Graph integration
- Dynamic workflow planning

---

## License

Internal research project. Architecture Freeze — approved.

---

## References

- DI-1 source: `../DI1/Target2Drug/`
- Design spec: `docs/superpowers/specs/`
- Implementation plan: `docs/superpowers/plans/`
- Progress ledger: `.superpowers/sdd/progress.md`
