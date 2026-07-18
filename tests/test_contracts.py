"""Tests for artifact contract dataclasses."""
from pathlib import Path
from core.contracts import (
    StructureResult, Pocket, PocketResult,
    ScoredCompound, ScreeningResult,
    ADMETCompoundProfile, ADMETResult,
    ReportResult,
    DockedPose, DockingResult, RankedHit, RankingResult,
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


def test_docking_result_creation():
    poses = [
        DockedPose(compound_id="C001", binding_energy=-8.5, pose_file=Path("/tmp/pose1.pdbqt")),
        DockedPose(compound_id="C002", binding_energy=-7.2, pose_file=Path("/tmp/pose2.pdbqt")),
    ]
    dr = DockingResult(poses=poses, elapsed_seconds=120.0)
    assert len(dr.poses) == 2
    assert dr.poses[0].binding_energy == -8.5


def test_ranking_result_creation():
    hits = [
        RankedHit(rank=1, compound_id="C001", smiles="CCO", final_score=0.85,
                  ai_score=0.9, dock_score=-8.5, drug_likeness=0.7,
                  sa_score=2.0, pains_flag=False),
    ]
    rr = RankingResult(hits=hits)
    assert len(rr.hits) == 1
    assert rr.hits[0].compound_id == "C001"
