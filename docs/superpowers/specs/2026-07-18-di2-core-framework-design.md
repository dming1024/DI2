# DI2 Core Framework Design v1.0

**Status:** Architecture Freeze — Design Approved
**Date:** 2026-07-18
**Project:** Discovery Intelligence 2 (DI-2) — Phase 1 Core Framework

This document defines the software design for the DI-2 Core Framework.
It refactors the DI-1 (Target2Drug) workflow pipeline into a plugin-based,
configuration-driven framework.

------------------------------------------------------------------------

# 1. Architecture Overview

DI-2 adopts a layered architecture:

```text
                    WorkflowContext
                    (config, logger, cache, artifact_store)
                           │
                    Workflow Engine
                    (固定 8 阶段，只依赖 Plugin Interface)
                           │
                    Plugin Manager
                    (discover, register, get, validate)
                           │
                    BasePlugin (ABC)
                    (initialize → validate → run → postprocess → cleanup)
                           │
              ┌────────┬──────┼──────┬────────┐
           Artifact  Artifact  Artifact  Artifact  Artifact
             流入      中间      中间      中间      流出
```

## 1.1 DI-1 vs DI-2 Comparison

| Aspect             | DI-1                          | DI-2                              |
|--------------------|-------------------------------|-----------------------------------|
| Stage implementation | Hard-coded                  | Plugin (replaceable)              |
| Algorithm coupling  | Workflow depends on algorithms | Workflow depends on Plugin Interface |
| Module selection    | Hard-coded imports           | Configuration-driven (plugins.yaml) |
| Plugin lifecycle    | run() only                   | initialize → validate → run → postprocess → cleanup |
| Context             | PipelineContext (business fields) | WorkflowContext (framework semantics) |
| Execution strategy  | Exception terminates pipeline | PluginResult + Retry/Skip/Abort |
| Plugin management   | None                         | PluginManager (discovery, registry, version) |
| Data flow           | dict-based ctx.previous      | Typed Artifact model              |

## 1.2 Design Principles

- Workflow never calls algorithm implementations directly.
- Plugins never call each other.
- Plugin selection is configuration-driven.
- All inter-plugin data flows through typed Artifacts.
- Do not add core modules beyond what is needed.

------------------------------------------------------------------------

# 2. Repository Structure

```text
di2/
├── configs/
│   ├── global.yaml          # Framework: runtime, paths
│   ├── workflow.yaml        # Workflow: stages, order, failure policy, timeout, retry
│   ├── plugins.yaml         # Plugin: plugin_id per stage + plugin-level parameters
│   ├── logging.yaml         # Framework: structured logging config
│   └── cache.yaml           # Framework: cache TTL, storage, max size
├── core/
│   ├── __init__.py
│   ├── plugin.py            # BasePlugin (ABC), PluginMeta
│   ├── plugin_manager.py    # PluginManager
│   ├── workflow_engine.py   # WorkflowEngine
│   ├── workflow_context.py  # WorkflowContext
│   ├── artifact.py          # Artifact, ArtifactMeta, ArtifactStore
│   ├── config.py            # ConfigManager (Load/Merge/Resolve/Validate/Freeze)
│   ├── logging.py           # StructuredLogger (event-based)
│   └── cache.py             # CacheManager (compound key + metadata + stats)
├── plugins/                 # One directory per plugin category
│   ├── assessment/
│   ├── screening/
│   ├── docking/
│   ├── admet/
│   ├── ranking/
│   └── report/
├── workflow/
│   ├── __init__.py
│   └── stages.py            # Fixed 8-stage definition, execution orchestration
├── tests/
├── scripts/
│   └── run_pipeline.py      # CLI entry point prototype
├── cache/
├── logs/
└── docs/
```

------------------------------------------------------------------------

# 3. Core Components

## 3.1 BasePlugin (ABC)

Every plugin inherits from `BasePlugin` and implements the full lifecycle.

```python
class BasePlugin(ABC):
    # -- Metadata (class attributes) --
    plugin_id: str          # e.g., "graphdta", "vina", "admet-ai"
    plugin_name: str        # Human-readable name
    plugin_version: str     # Semantic version
    plugin_type: str        # "screening" | "docking" | "admet" | ...
    supported_inputs: list[str]   # Required artifact types
    supported_outputs: list[str]  # Produced artifact types

    # -- Lifecycle --
    @abstractmethod
    def initialize(self, config: dict) -> None: ...

    @abstractmethod
    def validate(self, input: PluginInput) -> bool: ...

    @abstractmethod
    def run(self, input: PluginInput) -> PluginResult: ...

    @abstractmethod
    def postprocess(self, result: PluginResult) -> PluginResult: ...

    def cleanup(self) -> None:   # Default: no-op
        pass
```

Rules:
- Plugins never import or call other plugins.
- All input comes from `PluginInput.target` (upstream artifacts).
- All output goes into `PluginResult` with typed artifacts.

## 3.2 PluginMeta

Minimal metadata class for discovery and registration (no instantiation):

```python
@dataclass(frozen=True)
class PluginMeta:
    plugin_id: str
    plugin_name: str
    plugin_version: str
    plugin_type: str
    supported_inputs: list[str]
    supported_outputs: list[str]
    cls: Type[BasePlugin]   # Reference to the plugin class
```

## 3.3 PluginManager

```python
class PluginManager:
    def discover(self, plugin_dir: Path) -> list[PluginMeta]:
        """Scan directory for BasePlugin subclasses."""

    def register(self, plugin_cls: Type[BasePlugin]) -> None:
        """Validate metadata completeness and uniqueness, store in registry."""

    def get(self, plugin_type: str, plugin_id: str) -> BasePlugin:
        """Instantiate plugin by type+id, call initialize(config)."""

    def list_by_type(self, plugin_type: str) -> list[PluginMeta]:
        """List all available plugins for a given type."""

    def validate(self, plugin: BasePlugin, input: PluginInput) -> bool:
        """Pre-run validation: can the plugin accept this input?"""

    @property
    def registry(self) -> dict[str, dict[str, PluginMeta]]:
        """Full registry: {plugin_type: {plugin_id: PluginMeta}}"""
```

Key behaviors:
- `register()` stores class references only (lazy); `get()` instantiates.
- Same `plugin_type` + `plugin_id` must be unique (duplicate registration raises error).
- `get()` calls `initialize(config)` on first instantiation for the workflow run.

## 3.4 Workflow Engine

```python
class WorkflowEngine:
    STAGES: tuple[str, ...] = (
        "assessment", "structure", "pocket", "screening",
        "docking", "admet", "ranking", "report"
    )

    def __init__(
        self,
        plugin_manager: PluginManager,
        config: Config,
        logger: StructuredLogger,
        cache: CacheManager,
    ): ...

    def run(self, workflow_id: str, init_params: dict) -> WorkflowContext:
        """Execute all stages sequentially. For each stage:
        1. Resolve plugin_id from plugins.yaml
        2. Get plugin instance via PluginManager
        3. Assemble PluginInput (target=upstream artifacts, parameters=config)
        4. plugin.validate(input)
        5. plugin.run(input) → PluginResult
        6. plugin.postprocess(result) → PluginResult
        7. Store PluginResult in WorkflowContext
        8. Handle FAILED/SKIPPED per workflow.yaml policy
        """
```

Execution rules:
- Stages execute in fixed order.
- Each stage's `plugin_id` comes from `plugins.yaml`.
- Input artifacts assembled from all upstream `PluginResult.outputs`.
- On `FAILED`: apply configured policy (Retry/Skip/Abort).
- On `SKIPPED`: downstream stages that depend on the skipped artifact also skip.
- Workflow Engine contains zero algorithm-specific code.

## 3.5 Plugin Input/Output

```python
@dataclass(frozen=True)
class PluginInput:
    workflow_id: str
    stage: str
    target: dict[str, PluginResult]    # All upstream stage results
    parameters: dict[str, Any]         # Plugin-level config
    metadata: dict[str, Any]           # Runtime context

@dataclass(frozen=True)
class PluginResult:
    status: Literal["SUCCESS", "FAILED", "SKIPPED"]
    outputs: dict[str, Artifact]       # Produced artifacts, keyed by artifact_type
    metrics: dict[str, float]          # Performance/quality metrics
    errors: list[str]                  # Non-empty if FAILED
    metadata: dict[str, Any]
    logs: list[str]
```

## 3.6 WorkflowContext

The single runtime object that plugins interact with:

```python
@dataclass
class WorkflowContext:
    workflow_id: str
    run_id: str
    status: Literal["RUNNING", "COMPLETED", "FAILED"]
    config: Config                         # Frozen config
    logger: StructuredLogger
    cache: CacheManager
    artifact_store: ArtifactStore          # All-stage artifact registry
    stages: dict[str, PluginResult]        # Per-stage results
    started_at: datetime
    updated_at: datetime
    metadata: dict[str, Any]
```

Rules:
- Plugins receive `PluginInput` (a view into WorkflowContext), not WorkflowContext directly.
- Only the Workflow Engine writes to WorkflowContext.
- Config is frozen at workflow start; mutations require creating a new object.

------------------------------------------------------------------------

# 4. Artifact Model

Artifacts are the **sole data currency** flowing between plugins.
Plugins do not share dicts; they produce and consume typed Artifacts.

```python
@dataclass(frozen=True)
class ArtifactMeta:
    artifact_id: str
    produced_by: str         # plugin_id of the producing plugin
    plugin_version: str
    created_at: datetime
    checksum: str            # SHA256 of serialized data
    ttl: Optional[timedelta] # Expiration hint

@dataclass(frozen=True)
class Artifact:
    artifact_type: str       # "ProteinStructure" | "ScreeningResult" | "DockingResult" | ...
    meta: ArtifactMeta
    data: Any                # Typed business data

class ArtifactStore:
    def put(self, stage: str, artifact: Artifact) -> None: ...
    def get(self, artifact_type: str) -> Optional[Artifact]: ...
    def get_by_stage(self, stage: str) -> dict[str, Artifact]: ...
    def list_types(self) -> list[str]: ...
```

Key properties:
- Every Artifact knows **who produced it** (`produced_by`), **when**, and **its version**.
- Plugins consume artifacts by `artifact_type`, never by knowing which plugin produced it.
- Checksum enables cache validation and reproducibility.

------------------------------------------------------------------------

# 5. Configuration System

## 5.1 Three-Layer Configuration

| Layer             | Files                          | Scope                      |
|-------------------|--------------------------------|----------------------------|
| Framework Config  | `global.yaml`, `logging.yaml`, `cache.yaml` | Runtime infrastructure |
| Workflow Config   | `workflow.yaml`                | Stages, order, failure policy, timeout, retry |
| Plugin Config     | `plugins.yaml`                 | `plugin_id` per stage + plugin-level parameters |

## 5.2 plugins.yaml Schema

```yaml
stages:
  screening:
    plugin_id: graphdta
    config:
      batch_size: 256
      top_n: 500

  docking:
    plugin_id: vina
    config:
      exhaustiveness: 8
      num_cpus: 4

  admet:
    plugin_id: admet-ai
    config:
      models: [hERG, CYP2D6, BBB]
```

Naming convention: use `plugin_id` (not `plugin` or `plugin_name`) for disambiguation.

## 5.3 ConfigManager Lifecycle

```text
Load    → Load all YAML files
Merge   → Deep-merge default configs with user overrides
Resolve → Map plugin_id to actual Plugin Class via PluginManager
Validate → Verify schema: every plugin_id has a registered plugin, all required fields present
Freeze  → Make config immutable for the workflow run
```

```python
class ConfigManager:
    def load(self, config_dir: Path) -> dict: ...
    def merge(self, base: dict, override: dict) -> dict: ...
    def resolve(self, config: dict, plugin_manager: PluginManager) -> Config: ...
    def validate(self, config: Config) -> None: ...
    def freeze(self, config: Config) -> Config: ...
```

`Config` is a frozen (immutable) object. Mutations return a new `Config` instance.

------------------------------------------------------------------------

# 6. Logging System

## 6.1 Event-Based Structured Logging

Every log entry is a structured event:

```json
{
    "event": "PLUGIN_FINISHED",
    "timestamp": "2026-07-18T10:30:00",
    "workflow_id": "a1b2c3d4",
    "run_id": "r1e2f3g4",
    "stage": "screening",
    "plugin_id": "graphdta",
    "plugin_version": "1.0.0",
    "level": "INFO",
    "payload": {
        "duration_seconds": 45.2,
        "top_n": 500,
        "status": "SUCCESS"
    }
}
```

`message` is optional — the `event` field carries the semantic meaning.

## 6.2 Standard Events

| Event                    | When                          |
|--------------------------|-------------------------------|
| `WORKFLOW_STARTED`       | Workflow execution begins     |
| `WORKFLOW_COMPLETED`     | All stages succeed            |
| `WORKFLOW_FAILED`        | A non-recoverable failure occurs |
| `STAGE_STARTED`          | Stage begins execution        |
| `STAGE_COMPLETED`        | Stage succeeds                 |
| `STAGE_SKIPPED`          | Stage skipped (cache hit or upstream failure) |
| `PLUGIN_INITIALIZED`     | Plugin initialize() completes |
| `PLUGIN_VALIDATED`       | Plugin validate() returns     |
| `PLUGIN_FINISHED`        | Plugin run() completes        |
| `PLUGIN_ERROR`           | Plugin run() fails            |
| `CACHE_HIT` / `CACHE_MISS` | Cache lookup result          |

## 6.3 StructuredLogger

```python
class StructuredLogger:
    def log(self, event: str, level: str, payload: dict = None, **kwargs) -> None: ...
    def debug(self, event: str, **kwargs) -> None: ...
    def info(self, event: str, **kwargs) -> None: ...
    def warning(self, event: str, **kwargs) -> None: ...
    def error(self, event: str, **kwargs) -> None: ...
```

------------------------------------------------------------------------

# 7. Cache System

## 7.1 Compound Cache Key

Cache key is a compound of:

```text
workflow_id + stage + plugin_id + config_hash + artifact_hash
```

This prevents false cache hits when:
- The same stage uses a different plugin_id.
- Plugin config changes (config_hash differs).
- Upstream input artifacts change (artifact_hash differs).

## 7.2 Cache Metadata

Each cached entry stores:

```python
@dataclass(frozen=True)
class CacheEntryMeta:
    created_at: datetime
    plugin_version: str
    ttl: timedelta
    size: int          # bytes
    checksum: str      # SHA256 of serialized PluginResult
```

## 7.3 CacheManager

```python
class CacheManager:
    def get(self, key: str) -> Optional[PluginResult]: ...
    def put(self, key: str, result: PluginResult, meta: CacheEntryMeta) -> None: ...
    def exists(self, key: str) -> bool: ...
    def invalidate(self, workflow_id: str) -> None: ...
    def clear(self) -> None: ...
    def cleanup(self, expired_only: bool = True) -> int: ...
    def stats(self) -> CacheStats: ...

@dataclass
class CacheStats:
    total_entries: int
    total_size_bytes: int
    hit_count: int
    miss_count: int
    expired_count: int
```

`cleanup()` returns the count of removed entries (for CLI feedback).

------------------------------------------------------------------------

# 8. Workflow Stages (Fixed)

DI-2 preserves the 8-stage fixed workflow from DI-1:

| Order | Stage      | Plugin Type   | Input Artifact Types                 | Output Artifact Type  |
|-------|------------|---------------|--------------------------------------|-----------------------|
| 1     | assessment | assessment    | (initial params)                     | AssessmentResult      |
| 2     | structure  | structure     | AssessmentResult                     | ProteinStructure      |
| 3     | pocket     | pocket        | ProteinStructure                     | PocketResult          |
| 4     | screening  | screening     | ProteinStructure                     | ScreeningResult       |
| 5     | docking    | docking       | ProteinStructure, PocketResult, ScreeningResult | DockingResult |
| 6     | admet      | admet         | ScreeningResult                      | ADMETResult           |
| 7     | ranking    | ranking       | ScreeningResult, DockingResult, ADMETResult | RankingResult |
| 8     | report     | report        | All upstream results                 | ReportResult          |

Artifact type names follow PascalCase convention, matching the contract types from DI-1.

------------------------------------------------------------------------

# 9. Dependency Rules

Allowed:
- Workflow Engine → PluginManager → Plugin Interface → Plugin Implementation
- Plugin → External Library
- Plugin → PluginInput / PluginResult / Artifact

Forbidden:
- Plugin → Plugin (direct calls)
- Plugin → Workflow Engine (internal access)
- Workflow Engine → Concrete Algorithm
- Direct mutation of Artifact (all Artifacts are frozen)

------------------------------------------------------------------------

# 10. Coding Standards

- **Language:** Python 3.11+
- **Style:** PEP8
- **Type Hints:** Required on all public interfaces
- **Docstrings:** Required on all public classes and methods
- **File naming:** snake_case
- **Class naming:** PascalCase
- **Plugin IDs:** lowercase with hyphens (e.g., `admet-ai`, `auto-vina`)
- **Immutability:** All data objects frozen by default

------------------------------------------------------------------------

# 11. Out of Scope (Phase 1)

The following are explicitly excluded from Phase 1:
- REST API layer
- Real algorithm plugins (GraphDTA, AutoDock Vina, etc.)
- Database persistence
- Distributed/parallel execution
- Plugin sandboxing or process isolation
- DI-3 features (Planner, Agent, Memory, Knowledge Graph, Dynamic Planning)

------------------------------------------------------------------------

# 12. Testing Strategy

- **Unit Tests:** Every core component tested in isolation with mocked dependencies.
- **Integration Tests:** PluginManager + WorkflowEngine + ConfigManager integration.
- **Contract Tests:** A dummy plugin implements BasePlugin to verify the interface contract.
- **End-to-End Test:** A `NullPlugin` (no-op, returns success) runs through all 8 stages to validate the full framework.

------------------------------------------------------------------------

# 13. Plugin Categories

| Category    | Example plugin_id values     |
|-------------|------------------------------|
| assessment  | expression, mutation, dependency, clinical, safety |
| structure   | pdb, alphafold                |
| pocket      | fpocket                       |
| screening   | graphdta, drugban, moltrans   |
| docking     | vina, gnina                   |
| admet       | admet-ai                      |
| ranking     | weighted, pareto              |
| report      | html, pdf, json               |

Each plugin_id maps to a distinct `BasePlugin` subclass in `plugins/<category>/`.

------------------------------------------------------------------------

# 14. Development Roadmap

| Phase | Scope              | Key Deliverables                           |
|-------|--------------------|--------------------------------------------|
| 1     | Core Framework     | BasePlugin, PluginManager, WorkflowEngine, ConfigManager, StructuredLogger, CacheManager, Artifact model, WorkflowContext, Dummy plugin E2E test |
| 2     | Plugin Migration   | Real plugins ported from DI-1 (assessment, screening, docking, admet, ranking, report) |
| 3     | Validation         | Full pipeline regression tests, benchmark against DI-1 results |
| 4     | Release            | DI-2 v1.0                                  |

------------------------------------------------------------------------

# Appendix A: Key Differences from DI-1

DI-1 modules expose a single `run(ctx) → ctx` function.
DI-2 plugins expose the full lifecycle (`initialize` → `validate` → `run` → `postprocess` → `cleanup`).

DI-1 passes data through `PipelineContext.previous` as a dict.
DI-2 passes data through typed `Artifact` objects with provenance metadata.

DI-1 modules are hard-imported at the registration point.
DI-2 plugins are discovered, registered, and selected via configuration.

DI-1 has no plugin metadata or lifecycle management.
DI-2 has `PluginManager` with discovery, registry, version tracking, and lifecycle management.

DI-1 has no standardized caching or structured logging.
DI-2 has compound-key caching and event-based structured logging.

------------------------------------------------------------------------

# Appendix B: Phase 1 Acceptance Criteria

1. `PluginManager.discover()` correctly finds all `BasePlugin` subclasses in the `plugins/` tree.
2. `PluginManager.get(type, id)` instantiates the correct plugin and calls `initialize()`.
3. `ConfigManager` loads, merges, resolves, validates, and freezes `plugins.yaml`.
4. `WorkflowEngine.run()` executes all 8 stages with a `NullPlugin` in each, producing a complete `WorkflowContext`.
5. `StructuredLogger` emits all standard events with correct payload fields.
6. `CacheManager` correctly hits, misses, invalidates, and returns stats.
7. All unit tests pass.
8. End-to-end test with 8 no-op stages passes.

------------------------------------------------------------------------

End of DI2 Core Framework Design v1.0.
