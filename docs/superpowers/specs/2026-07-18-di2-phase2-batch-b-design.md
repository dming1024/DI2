# DI2 Phase 2 Batch B — Plugin Migration Design v1.0

**Status:** Design Approved
**Date:** 2026-07-18

Final batch: assessment, docking, ranking plugins + optional ADMET-AI.

------------------------------------------------------------------------

## 1. Scope

| Plugin | plugin_id | Source | Key Dependencies |
|--------|-----------|--------|------------------|
| AssessmentPlugin | `sample` | DI1 assessment/ | sample_data, scoring_engine, report_generator |
| DockingPlugin | `vina` | DI1 docking/ | vina (pip), RDKit |
| RankingPlugin | `weighted` | DI1 ranking/ | None (pure Python) |
| ADMET-AIPlugin | `admet-ai` | pip admet-ai | Conditional on install |

## 2. Artifact Contracts (additions)

```python
@dataclass(frozen=True)
class DockedPose:
    compound_id: str
    binding_energy: float
    pose_file: Path

@dataclass(frozen=True)
class DockingResult:
    poses: List[DockedPose]
    elapsed_seconds: float = 0.0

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
```

## 3. Plugin Designs

### AssessmentPlugin (`plugins/assessment/sample/`)
- Copy DI1 modules: sample_data, scoring_engine, gene_resolver, report_generator, data_manager
- Use sample_data as primary source, with offline_provider as fallback
- Returns AssessmentResult artifact with scores and grade

### DockingPlugin (`plugins/docking/vina/`)
- Copy DI1 modules: vina.py, ligand_prep.py, parallel.py
- Vina 1.2.7 installed via pip
- run(): prepare_receptor → prepare_ligands → dock_parallel → DockingResult

### RankingPlugin (`plugins/ranking/weighted/`)
- Copy DI1 modules: scorer.py, filters.py
- Consumes: ScreeningResult + DockingResult + ADMETResult
- run(): consensus_score() → RankedHit list → RankingResult

### ADMET-AIPlugin (`plugins/admet/admet-ai/`)
- Only if admet-ai pip install succeeds
- Otherwise keep `simple` as the active admet plugin

## 4. plugins.yaml (final)
All 8 stages have real plugins.

## 5. Acceptance Criteria
1. All 4 new plugins registered and discoverable
2. Full 8-stage pipeline completes with real plugins
3. All tests pass
