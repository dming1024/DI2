# DI2 Development Specification (Part 02)

Version: v1.0

# Chapter 3. Overall Architecture

## 3.1 Architecture Overview

DI-2 adopts a layered architecture:

``` text
Workflow Layer
    │
    ▼
Plugin Manager
    │
    ▼
Plugin Interface
    │
    ▼
Plugin Implementations
```

Responsibilities:

-   Workflow: defines execution order only.
-   Plugin Manager: loads, validates and executes plugins.
-   Plugin Interface: standardizes lifecycle and I/O.
-   Plugin Implementation: performs algorithm-specific computation.

## 3.2 Frozen Workflow

The workflow SHALL remain fixed:

1.  Target Assessment
2.  Structure Preparation
3.  Pocket Detection
4.  AI Screening
5.  Docking
6.  ADMET
7.  Ranking
8.  Report

Workflow execution is configuration-driven but ordering is fixed.

## 3.3 Core Components

  Component         Responsibility
  ----------------- ----------------------------------------
  Workflow Engine   Execute workflow
  Plugin Manager    Discover, register and execute plugins
  Config Manager    Load YAML configuration
  Logger            Unified structured logging
  Cache Manager     Cache intermediate results
  Result Store      Persist outputs

## 3.4 Dependency Rules

Allowed:

Workflow → Plugin Manager

Plugin Manager → Plugin

Plugin → External Library

Forbidden:

Plugin → Plugin

Plugin → Workflow

Workflow → Concrete Algorithm

------------------------------------------------------------------------

# Chapter 4. Repository Structure

## 4.1 Recommended Repository

``` text
di2/
├── configs/
├── plugins/
│   ├── assessment/
│   ├── screening/
│   ├── docking/
│   ├── admet/
│   ├── ranking/
│   └── report/
├── workflow/
├── core/
├── models/
├── cache/
├── logs/
├── tests/
├── scripts/
└── docs/
```

## 4.2 Directory Responsibilities

### core/

Shared framework code.

-   plugin manager
-   configuration loader
-   logging
-   cache
-   exceptions

### workflow/

Workflow execution logic only.

### plugins/

One directory per plugin category.

Each plugin SHOULD reside in an independent package.

### configs/

YAML files controlling plugin selection and runtime parameters.

### tests/

Unit tests, integration tests and regression tests.

## 4.3 Naming Convention

-   snake_case for files
-   PascalCase for classes
-   lowercase plugin IDs
-   YAML configuration names match workflow stage

End of Part 02.
