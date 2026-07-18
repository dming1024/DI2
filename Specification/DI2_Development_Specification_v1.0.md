# DI2 Development Specification v1.0

**Status:** Architecture Freeze\
**Project:** Discovery Intelligence 2 (DI-2)

This document defines the frozen engineering architecture of DI-2. Its
purpose is to refactor the existing DI-1 workflow into a plugin-based,
configuration-driven framework. No DI-3 concepts (Planner, Agent,
Memory, Knowledge Graph, Dynamic Planning) are included in this
specification.

------------------------------------------------------------------------

# 1. Vision & Scope

## Objectives

-   Decouple workflow from algorithm implementations.
-   Standardize plugin lifecycle.
-   Standardize configuration, logging, cache, artifacts and APIs.
-   Preserve a fixed workflow.

## Frozen Workflow

1.  Target Assessment
2.  Structure Preparation
3.  Pocket Detection
4.  AI Screening
5.  Docking
6.  ADMET
7.  Ranking
8.  Report

------------------------------------------------------------------------

# 2. Architecture

    Workflow Engine
          │
    Plugin Manager
          │
    Plugin Interface
          │
    Plugin Implementations

Rules: - Workflow never calls algorithm implementations directly. -
Plugins never call each other. - Plugin selection is
configuration-driven.

------------------------------------------------------------------------

# 3. Repository

``` text
di2/
├── configs/
├── core/
├── workflow/
├── plugins/
│   ├── assessment/
│   ├── screening/
│   ├── docking/
│   ├── admet/
│   ├── ranking/
│   └── report/
├── models/
├── cache/
├── logs/
├── tests/
└── docs/
```

------------------------------------------------------------------------

# 4. Plugin Contract

Required lifecycle:

-   initialize()
-   validate()
-   run()
-   postprocess()
-   cleanup()

Plugin metadata:

-   plugin_id
-   plugin_name
-   plugin_version
-   plugin_type
-   supported_inputs
-   supported_outputs

------------------------------------------------------------------------

# 5. Data Models

## PluginInput

-   workflow_id
-   stage
-   target
-   inputs
-   parameters
-   metadata

## PluginResult

-   status
-   outputs
-   metrics
-   artifacts
-   metadata
-   logs

------------------------------------------------------------------------

# 6. Workflow Engine

Responsibilities: - Execute fixed workflow. - Resolve plugins. -
Validate inputs/outputs. - Persist artifacts. - Update WorkflowContext.

Execution states: PENDING → RUNNING → SUCCESS / FAILED / SKIPPED

------------------------------------------------------------------------

# 7. Configuration

YAML files:

-   global.yaml
-   workflow.yaml
-   plugins.yaml
-   logging.yaml
-   cache.yaml

------------------------------------------------------------------------

# 8. Logging & Cache

Structured logging fields: timestamp, workflow_id, stage, plugin_id,
level, message.

Cache keyed by workflow_id and stage.

------------------------------------------------------------------------

# 9. Plugin Categories

Assessment: - Expression - Mutation - Dependency - Clinical - Safety

Screening: - GraphDTA - DrugBAN - MolTrans

Docking: - AutoDock Vina - Gnina

ADMET: - ADMET-AI

Ranking: - Weighted - Pareto

Report: - HTML - PDF - JSON

------------------------------------------------------------------------

# 10. REST API

POST /workflows GET /workflows/{id} GET /results/{id} GET /reports/{id}

------------------------------------------------------------------------

# 11. Testing

-   Unit
-   Integration
-   Regression
-   End-to-end

------------------------------------------------------------------------

# 12. Coding Standards

Python 3.11+ PEP8 Type hints required. Workflow layer must remain
algorithm-independent.

------------------------------------------------------------------------

# 13. Development Roadmap

Phase 1: Core framework Phase 2: Plugin migration Phase 3: Validation
Phase 4: Release
