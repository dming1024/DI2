"""ReportPlugin — professional Discovery Intelligence report generator.

Produces:
  output/<workflow_id>/
  ├── report/
  │   ├── Discovery_Report.html        # Human-readable professional report
  │   └── report.json                  # Machine-readable full data
  ├── artifacts/
  │   ├── target_assessment.json
  │   ├── screening_result.json
  │   ├── docking_result.json
  │   ├── admet_result.json
  │   └── ranking_result.json
  ├── logs/
  │   └── workflow.log.jsonl
  ├── config/
  │   ├── workflow.yaml (copy)
  │   └── plugins.yaml (copy)
  └── metadata/
      ├── provenance.json
      ├── metrics.json
      └── manifest.json
"""
from __future__ import annotations

import json
import csv
import logging
import shutil
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core.plugin import BasePlugin
from core.models import PluginInput, PluginResult
from core.artifact import Artifact, ArtifactMeta
from core.contracts import ReportResult

logger = logging.getLogger(__name__)

_STAGE_ORDER = [
    "assessment", "structure", "pocket", "screening",
    "docking", "admet", "ranking", "report"
]
_STAGE_LABELS = {
    "assessment": "Target Assessment",
    "structure": "Structure Preparation",
    "pocket": "Pocket Detection",
    "screening": "AI Screening",
    "docking": "Docking",
    "admet": "ADMET",
    "ranking": "Ranking",
    "report": "Report",
}

_DIMENSION_LABELS: dict[str, str] = {
    "disease_relevance": "Disease Relevance",
    "expression": "Expression",
    "dependency": "Dependency",
    "mechanism": "Mechanism",
    "druggability": "Druggability",
    "safety": "Safety",
    "clinical_competition": "Clinical Competition",
    "scenario_fit": "Scenario Fit",
}

_ARCHETYPE_LABELS: dict[str, str] = {
    "expression_driven": "Expression-Driven",
    "dependency_driven": "Dependency-Driven",
    "mutation_driven": "Mutation-Driven",
    "drug_target": "Drug Target (Approved)",
    "balanced": "Balanced",
}

_GRADE_COLORS: dict[str, str] = {
    "A": "#16a34a",
    "B": "#2563eb",
    "C": "#d97706",
    "D": "#ea580c",
    "E": "#dc2626",
}

_STAGE_PRIMARY_ARTIFACT: dict[str, str] = {
    "assessment": "AssessmentResult",
    "structure": "ProteinStructure",
    "pocket": "PocketResult",
    "screening": "ScreeningResult",
    "docking": "DockingResult",
    "admet": "ADMETResult",
    "ranking": "RankingResult",
    "report": "ReportResult",
}


class ReportPlugin(BasePlugin):
    plugin_id = "html"
    plugin_name = "Discovery Intelligence Report Generator"
    plugin_version = "2.0.0"
    plugin_type = "report"
    supported_inputs = [
        "AssessmentResult", "ProteinStructure", "PocketResult",
        "ScreeningResult", "DockingResult", "ADMETResult", "RankingResult"
    ]
    supported_outputs = ["ReportResult"]

    def initialize(self, config: dict) -> None:
        self._output_dir = Path(config.get("output_dir", "./output"))
        self._target = config.get("target", "Unknown")

    def validate(self, input: PluginInput) -> bool:
        return True

    def run(self, input: PluginInput) -> PluginResult:
        workflow_id = input.workflow_id
        base_dir = self._output_dir / workflow_id
        self._setup_dirs(base_dir)

        # Collect data from all stages
        report_data = self._collect_report_data(input)
        target_name = input.metadata.get("gene", input.parameters.get("gene", self._target))

        # --- Machine-readable layer ---
        self._save_artifacts(base_dir, input.target)
        self._save_report_json(base_dir, report_data)
        self._save_manifest(base_dir, workflow_id, target_name, report_data)
        self._save_provenance(base_dir, input)
        self._save_metrics(base_dir, report_data)
        self._copy_configs(base_dir)

        # --- Human-readable layer ---
        html_path = base_dir / "report" / "Discovery_Report.html"
        html_content = _build_professional_html(workflow_id, target_name, report_data)
        with open(html_path, "w") as f:
            f.write(html_content)

        report_json_path = base_dir / "report" / "report.json"

        result = ReportResult(report_json=report_json_path, report_html=html_path)

        meta = ArtifactMeta(
            artifact_id=f"report-{workflow_id}",
            produced_by=self.plugin_id,
            plugin_version=self.plugin_version,
            created_at=datetime.now(timezone.utc),
            checksum=_sha256_file(report_json_path),
        )

        return PluginResult(
            status="SUCCESS",
            outputs={"ReportResult": Artifact("ReportResult", meta=meta, data=result)},
            metrics={"report_size_bytes": report_json_path.stat().st_size},
            logs=[f"Report saved to {base_dir}"],
        )

    def postprocess(self, result: PluginResult) -> PluginResult:
        return result

    def _setup_dirs(self, base: Path) -> None:
        for d in ["report", "artifacts", "logs", "config", "metadata"]:
            (base / d).mkdir(parents=True, exist_ok=True)

    def _collect_report_data(self, input: PluginInput) -> dict:
        data = {"workflow_id": input.workflow_id, "stages": {}}
        for name in _STAGE_ORDER:
            if name in input.target:
                sr = input.target[name]
                stage_info = {
                    "status": sr.status,
                    "metrics": sr.metrics,
                    "errors": sr.errors,
                    "logs": sr.logs,
                }
                for atype, art in sr.outputs.items():
                    try:
                        stage_info[atype] = _dataclass_to_dict(art.data)
                    except Exception:
                        stage_info[atype] = str(art.data)
                # Capture provenance from artifact meta
                provenance = {}
                for atype, art in sr.outputs.items():
                    provenance[atype] = {
                        "produced_by": art.meta.produced_by,
                        "plugin_version": art.meta.plugin_version,
                    }
                stage_info["_provenance"] = provenance
                data["stages"][name] = stage_info
        return data

    def _save_artifacts(self, base: Path, target: dict) -> None:
        art_dir = base / "artifacts"
        for sname, sresult in target.items():
            for atype, art in sresult.outputs.items():
                data = art.data
                fname = f"{sname}.json" if atype != "ProteinStructure" else f"{sname}.json"
                out_path = art_dir / fname
                with open(out_path, "w") as f:
                    json.dump(_dataclass_to_dict(data), f, indent=2, default=str)

                # Also save screening/docking/ranking as CSV
                if atype == "ScreeningResult" and hasattr(data, "ranked_compounds"):
                    csv_path = art_dir / "screening_result.csv"
                    self._save_screening_csv(csv_path, data.ranked_compounds)
                if atype == "DockingResult" and hasattr(data, "poses"):
                    csv_path = art_dir / "docking_result.csv"
                    self._save_docking_csv(csv_path, data.poses)
                if atype == "ADMETResult" and hasattr(data, "profiles"):
                    csv_path = art_dir / "admet_result.csv"
                    self._save_admet_csv(csv_path, data.profiles)
                if atype == "RankingResult" and hasattr(data, "hits"):
                    csv_path = art_dir / "ranking_result.csv"
                    self._save_ranking_csv(csv_path, data.hits)

    def _save_screening_csv(self, path: Path, compounds: list) -> None:
        with open(path, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["rank", "compound_id", "smiles", "ai_score"])
            for i, c in enumerate(compounds):
                w.writerow([i + 1, c.compound_id, c.smiles, round(c.ai_score, 4)])

    def _save_docking_csv(self, path: Path, poses: list) -> None:
        with open(path, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["compound_id", "binding_energy_kcal_mol", "pose_file"])
            for p in poses:
                w.writerow([p.compound_id, round(p.binding_energy, 2), str(p.pose_file)])

    def _save_admet_csv(self, path: Path, profiles: list) -> None:
        with open(path, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["compound_id", "smiles", "qed", "sa_score", "lipinski_pass",
                        "lipinski_violations", "pains_flag", "molecular_weight", "logp"])
            for p in profiles:
                w.writerow([p.compound_id, p.smiles, round(p.qed, 3), p.sa_score,
                           p.lipinski_pass, p.lipinski_violations, p.pains_flag,
                           round(p.molecular_weight, 1), round(p.logp, 2)])

    def _save_ranking_csv(self, path: Path, hits: list) -> None:
        with open(path, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["rank", "compound_id", "smiles", "final_score", "ai_score",
                        "dock_score", "drug_likeness", "sa_score", "pains_flag"])
            for h in hits:
                w.writerow([h.rank, h.compound_id, h.smiles, round(h.final_score, 4),
                           round(h.ai_score, 3), round(h.dock_score, 1),
                           round(h.drug_likeness, 3), h.sa_score, h.pains_flag])

    def _save_report_json(self, base: Path, data: dict) -> None:
        path = base / "report" / "report.json"
        with open(path, "w") as f:
            json.dump(data, f, indent=2, default=str)

    def _save_manifest(self, base: Path, wf_id: str, target: str, data: dict) -> None:
        manifest = {
            "workflow_id": wf_id,
            "target": target,
            "disease": data.get("metadata", {}).get("disease", "N/A"),
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "stages": {},
            "summary": self._build_summary(data),
        }
        for name in _STAGE_ORDER:
            if name in data["stages"]:
                s = data["stages"][name]
                manifest["stages"][name] = {
                    "status": s["status"],
                    "plugin": _STAGE_LABELS.get(name, name),
                    "artifact_count": len(s) - 4,  # exclude status/metrics/errors/logs
                }
        with open(base / "metadata" / "manifest.json", "w") as f:
            json.dump(manifest, f, indent=2)

    def _build_summary(self, data: dict) -> dict:
        stages = data.get("stages", {})
        summary = {}
        if "assessment" in stages:
            summary["assessment_score"] = stages["assessment"]["metrics"].get("total_score", "N/A")
        if "screening" in stages:
            summary["screened"] = stages["screening"]["metrics"].get("num_compounds", 0)
        if "docking" in stages:
            summary["docked"] = stages["docking"]["metrics"].get("num_poses", 0)
        if "admet" in stages:
            admet = stages["admet"]
            summary["admet_tested"] = admet["metrics"].get("compounds_tested", 0)
            summary["admet_risk_flags"] = admet["metrics"].get("risk_flags", 0)
            summary["admet_passed"] = summary["admet_tested"] - summary["admet_risk_flags"]
        if "ranking" in stages:
            ranking = stages["ranking"]
            summary["final_candidates"] = ranking["metrics"].get("num_hits", 0)
            summary["top_score"] = ranking["metrics"].get("top_score", 0)
            summary["recommended"] = min(20, summary["final_candidates"])
        return summary

    def _save_provenance(self, base: Path, input: PluginInput) -> None:
        prov = {
            "workflow_id": input.workflow_id,
            "framework": "DI2",
            "framework_version": "1.0.0",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "plugins": {},
        }
        for sname, sresult in input.target.items():
            for atype, art in sresult.outputs.items():
                prov["plugins"][art.meta.produced_by] = {
                    "plugin_id": art.meta.produced_by,
                    "plugin_version": art.meta.plugin_version,
                    "artifact_type": atype,
                    "artifact_id": art.meta.artifact_id,
                    "checksum": art.meta.checksum,
                }
        with open(base / "metadata" / "provenance.json", "w") as f:
            json.dump(prov, f, indent=2)

    def _save_metrics(self, base: Path, data: dict) -> None:
        metrics = {"workflow_id": data["workflow_id"], "stages": {}}
        for name in _STAGE_ORDER:
            if name in data["stages"]:
                metrics["stages"][name] = data["stages"][name]["metrics"]
        with open(base / "metadata" / "metrics.json", "w") as f:
            json.dump(metrics, f, indent=2)

    def _copy_configs(self, base: Path) -> None:
        config_dir = Path("configs")
        dest = base / "config"
        for fname in ["workflow.yaml", "plugins.yaml", "global.yaml"]:
            src = config_dir / fname
            if src.exists():
                shutil.copy2(src, dest / fname)


def _build_summary_dict(data: dict) -> dict:
    """Standalone summary builder (for HTML template use)."""
    stages = data.get("stages", {})
    s = {}
    if "assessment" in stages:
        s["assessment_score"] = stages["assessment"]["metrics"].get("total_score", "N/A")
    if "screening" in stages:
        s["screened"] = stages["screening"]["metrics"].get("num_compounds", 0)
    if "docking" in stages:
        s["docked"] = stages["docking"]["metrics"].get("num_poses", 0)
    if "admet" in stages:
        admet = stages["admet"]
        s["admet_tested"] = admet["metrics"].get("compounds_tested", 0)
        s["admet_risk_flags"] = admet["metrics"].get("risk_flags", 0)
        s["admet_passed"] = s["admet_tested"] - s["admet_risk_flags"]
    if "ranking" in stages:
        ranking = stages["ranking"]
        s["final_candidates"] = ranking["metrics"].get("num_hits", 0)
        s["top_score"] = ranking["metrics"].get("top_score", 0)
        s["recommended"] = min(20, s["final_candidates"])
    return s


# --- Utility functions ---

def _dataclass_to_dict(obj) -> dict:
    """Recursively convert dataclass to JSON-serializable dict."""
    if hasattr(obj, "__dataclass_fields__"):
        result = {}
        for fname in obj.__dataclass_fields__:
            result[fname] = _dataclass_to_dict(getattr(obj, fname))
        return result
    if isinstance(obj, list):
        return [_dataclass_to_dict(item) for item in obj]
    if isinstance(obj, (Path,)):
        return str(obj)
    if hasattr(obj, "tolist"):
        return obj.tolist()
    return obj


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def _get_stage_method(stage_info: dict, artifact_type: str) -> str:
    """Return 'plugin_id v{version}' for the given artifact type, or '' if missing."""
    prov = stage_info.get("_provenance", {})
    info = prov.get(artifact_type, {})
    pid = info.get("produced_by", "")
    pv = info.get("plugin_version", "")
    return f"{pid} v{pv}" if pid and pv else ""


def _grade_color(grade: str) -> str:
    return _GRADE_COLORS.get(grade, "#94a3b8")


def _pct_bar_color(pct: float) -> str:
    if pct >= 80:
        return "#16a34a"
    if pct >= 60:
        return "#2563eb"
    if pct >= 40:
        return "#d97706"
    return "#dc2626"


# --- Professional HTML Report Generator ---

def _build_professional_html(wf_id: str, target: str, data: dict) -> str:
    # Build summary as standalone function (not instance method)
    summary = _build_summary_dict(data)
    stages_html = _build_stages_table(data)
    assessment_html = _build_assessment_section(data)
    screening_html = _build_screening_section(data)
    docking_html = _build_docking_section(data)
    admet_html = _build_admet_section(data)
    ranking_html = _build_ranking_section(data)
    provenance_html = _build_provenance_section(data)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Discovery Report — {target}</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; background: #f8fafc; color: #1e293b; line-height: 1.6; }}
  .page {{ max-width: 960px; margin: 0 auto; padding: 20px; }}
  .cover {{ background: linear-gradient(135deg, #1e3a5f 0%, #2563eb 100%); color: white; padding: 60px 40px; border-radius: 12px; margin-bottom: 24px; text-align: center; }}
  .cover h1 {{ font-size: 2.2em; font-weight: 700; margin-bottom: 8px; }}
  .cover .subtitle {{ font-size: 1.1em; opacity: 0.9; margin-bottom: 24px; }}
  .cover .meta {{ display: flex; justify-content: center; gap: 40px; flex-wrap: wrap; font-size: 0.95em; opacity: 0.85; }}
  .card {{ background: white; border-radius: 10px; padding: 28px 32px; margin-bottom: 20px; box-shadow: 0 1px 3px rgba(0,0,0,0.08); }}
  .card h2 {{ font-size: 1.25em; color: #1e3a5f; margin-bottom: 16px; padding-bottom: 8px; border-bottom: 2px solid #e2e8f0; }}
  .exec-summary {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 16px; }}
  .stat {{ text-align: center; padding: 16px; background: #f1f5f9; border-radius: 8px; }}
  .stat .value {{ font-size: 1.5em; font-weight: 700; color: #2563eb; }}
  .stat .label {{ font-size: 0.8em; color: #64748b; margin-top: 4px; text-transform: uppercase; letter-spacing: 0.5px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.9em; }}
  th {{ background: #f1f5f9; padding: 10px 12px; text-align: left; font-weight: 600; color: #475569; }}
  td {{ padding: 8px 12px; border-bottom: 1px solid #e2e8f0; }}
  tr:hover {{ background: #f8fafc; }}
  .badge {{ display: inline-block; padding: 3px 10px; border-radius: 12px; font-size: 0.8em; font-weight: 600; }}
  .badge-success {{ background: #dcfce7; color: #16a34a; }}
  .badge-skip {{ background: #f1f5f9; color: #94a3b8; }}
  .badge-fail {{ background: #fee2e2; color: #dc2626; }}
  .pipeline {{ display: flex; align-items: center; gap: 6px; flex-wrap: wrap; padding: 16px 0; }}
  .pipeline .stage {{ padding: 6px 12px; border-radius: 6px; font-size: 0.82em; font-weight: 500; }}
  .pipeline .arrow {{ color: #94a3b8; }}
  .trace {{ padding: 12px; background: #f8fafc; border-left: 3px solid #2563eb; margin: 8px 0; border-radius: 0 6px 6px 0; font-size: 0.88em; }}
  .trace .step {{ display: inline-block; padding: 2px 8px; background: #e2e8f0; border-radius: 4px; margin: 2px; font-size: 0.82em; }}
  .footer {{ text-align: center; color: #94a3b8; font-size: 0.82em; padding: 40px 0 20px; }}
  .dimension-label {{ text-transform: capitalize; }}
  .grade-badge {{ display: inline-block; padding: 4px 14px; border-radius: 8px; font-size: 1em; font-weight: 700; color: #fff; }}
  .bar-bg {{ background: #e2e8f0; border-radius: 4px; height: 14px; width: 100px; display: inline-block; vertical-align: middle; }}
  .bar-fill {{ height: 100%; border-radius: 4px; min-width: 2px; }}
  .score-large {{ font-size: 2.5em; font-weight: 700; color: #2563eb; line-height: 1.2; }}
  @media print {{ body {{ background: white; }} .card {{ box-shadow: none; border: 1px solid #e2e8f0; }} }}
</style>
</head>
<body>
<div class="page">

<!-- COVER -->
<div class="cover">
  <h1>Discovery Intelligence Report</h1>
  <div class="subtitle">Discovery Intelligence 2 — DI-2</div>
  <div class="meta">
    <div>Target: <strong>{target}</strong></div>
    <div>Workflow: <strong>{wf_id}</strong></div>
    <div>Generated: <strong>{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}</strong></div>
  </div>
</div>

<!-- EXECUTIVE SUMMARY -->
<div class="card">
  <h2>Executive Summary</h2>
  <div class="exec-summary">
    <div class="stat"><div class="value">{summary.get('screened', 0):,}</div><div class="label">Screened</div></div>
    <div class="stat"><div class="value">{summary.get('docked', 0):,}</div><div class="label">Docked</div></div>
    <div class="stat"><div class="value">{summary.get('admet_passed', 0):,}</div><div class="label">Passed ADMET</div></div>
    <div class="stat"><div class="value">{summary.get('recommended', 0)}</div><div class="label">Recommended</div></div>
    <div class="stat"><div class="value">{summary.get('assessment_score', 'N/A')}</div><div class="label">Target Score</div></div>
  </div>
  {_build_pipeline_pills(data)}
</div>

<!-- WORKFLOW OVERVIEW -->
<div class="card">
  <h2>Workflow Overview</h2>
  {stages_html}
</div>

<!-- TARGET ASSESSMENT -->
{assessment_html}

<!-- SCREENING RESULTS -->
{screening_html}

<!-- DOCKING RESULTS -->
{docking_html}

<!-- ADMET RESULTS -->
{admet_html}

<!-- FINAL RANKING -->
{ranking_html}

<!-- PROVENANCE -->
<div class="card">
  <h2>Provenance & Traceability</h2>
  {provenance_html}
</div>

<div class="footer">
  <p>DI-2 v1.0 &bull; Discovery Intelligence Platform &bull; Architecture Freeze Approved</p>
  <p>Report generated on {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}</p>
</div>

</div>
</body>
</html>"""


def _build_pipeline_pills(data: dict) -> str:
    pills = ""
    for name in _STAGE_ORDER:
        if name in data["stages"]:
            s = data["stages"][name]
            status = s["status"]
            badge = {"SUCCESS": "badge-success", "FAILED": "badge-fail", "SKIPPED": "badge-skip"}.get(status, "")
            pills += f'<span class="badge {badge}">{_STAGE_LABELS.get(name, name)} &#10003;</span> '
            if name != "report":
                pills += '<span class="arrow">→</span> '
    return f'<div class="pipeline">{pills}</div>'


def _build_assessment_section(data: dict) -> str:
    s = data["stages"].get("assessment", {})
    if not s:
        return ""
    art = s.get("AssessmentResult", {})
    if not art or not isinstance(art, dict):
        return ""
    scores = art.get("scores", {})
    dim_max = art.get("dimension_max", {})
    if not scores:
        return ""

    total = art.get("total_score", 0)
    grade = art.get("grade", "N/A")
    grade_text = art.get("grade_text", "")
    archetype = art.get("archetype", "")
    scenario = art.get("scenario", "")
    recommendation = art.get("recommendation", "")
    method_str = _get_stage_method(s, "AssessmentResult")

    # Grade badge
    badge_color = _grade_color(grade)
    grade_badge = f'<span class="grade-badge" style="background:{badge_color}">{grade}</span>'

    # Method label
    method_html = f" &bull; Method: {method_str}" if method_str else ""

    # Dimension rows with progress bars
    dim_rows = ""
    for dim_key in _DIMENSION_LABELS:
        raw = scores.get(dim_key, 0)
        mx = dim_max.get(dim_key, 1)
        pct = round((raw / mx * 100), 1) if mx > 0 else 0
        bar_color = _pct_bar_color(pct)
        label = _DIMENSION_LABELS.get(dim_key, dim_key.replace("_", " ").title())
        dim_rows += (
            f"<tr>"
            f"<td class='dimension-label'>{label}</td>"
            f"<td>{raw}</td>"
            f"<td>{mx}</td>"
            f'<td><div class="bar-bg"><div class="bar-fill" style="width:{pct}%;background:{bar_color}"></div></div> {pct}%</td>'
            f"</tr>"
        )

    # Archetype label
    archetype_label = _ARCHETYPE_LABELS.get(archetype, archetype.replace("_", " ").title())

    # Recommendation block
    rec_html = ""
    if recommendation:
        rec_html = f'<div class="trace" style="margin-top:12px"><strong>Recommendation:</strong> {recommendation}</div>'

    return f"""<div class="card">
  <h2>Target Assessment Results</h2>
  <p style="color:#64748b;margin-bottom:12px">Scenario: {scenario} {method_html}</p>
  <div style="display:flex;align-items:center;gap:16px;margin-bottom:20px">
    <div class="score-large">{total}</div>
    {grade_badge}
    <span style="color:#64748b;font-size:0.9em">{grade_text}</span>
  </div>
  <table>
    <tr><th>Dimension</th><th>Score</th><th>Max</th><th>%</th></tr>
    {dim_rows}
  </table>
  <div style="margin-top:12px;font-size:0.9em;color:#475569">
    <strong>Archetype:</strong> {archetype_label}
    &bull; <strong>Scenario:</strong> {scenario}
  </div>
  {rec_html}
</div>"""


def _build_stages_table(data: dict) -> str:
    rows = ""
    for name in _STAGE_ORDER:
        if name in data["stages"]:
            s = data["stages"][name]
            status = s["status"]
            badge_cls = {"SUCCESS": "badge-success", "FAILED": "badge-fail", "SKIPPED": "badge-skip"}.get(status, "")
            metrics_str = ", ".join(f"{k}={v}" for k, v in s.get("metrics", {}).items())
            # Derive method string for this stage
            primary_atype = _STAGE_PRIMARY_ARTIFACT.get(name)
            method_str = _get_stage_method(s, primary_atype) if primary_atype else ""
            method_cell = f'<span style="font-family:monospace;font-size:0.85em">{method_str}</span>' if method_str else '<span style="color:#94a3b8">N/A</span>'
            rows += f"""<tr>
              <td>{_STAGE_LABELS.get(name, name)}</td>
              <td><span class="badge {badge_cls}">{status}</span></td>
              <td>{metrics_str}</td>
              <td>{method_cell}</td>
            </tr>"""
    return f"""<table>
      <tr><th>Stage</th><th>Status</th><th>Metrics</th><th>Method</th></tr>
      {rows}
    </table>"""


def _build_screening_section(data: dict) -> str:
    s = data["stages"].get("screening", {})
    if not s:
        return ""
    method_str = _get_stage_method(s, "ScreeningResult")
    method_html = f" &bull; Method: {method_str}" if method_str else ""
    sr_art = s.get("ScreeningResult", {})
    compounds = sr_art.get("ranked_compounds", [])
    top20 = compounds[:20]
    rows = ""
    for i, c in enumerate(top20):
        rows += f"<tr><td>{i + 1}</td><td>{c.get('compound_id', 'N/A')}</td><td style='font-family:monospace;font-size:0.82em;max-width:200px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap'>{c.get('smiles', '')}</td><td>{c.get('ai_score', 0):.4f}</td></tr>"
    return f"""<div class="card">
  <h2>Screening Results — Top 20</h2>
  <p style="color:#64748b;margin-bottom:12px">Compounds screened: {s.get('metrics', {}).get('num_compounds', 0):,} &bull; Elapsed: {s.get('metrics', {}).get('elapsed_seconds', 0):.1f}s{method_html}</p>
  <table>
    <tr><th>Rank</th><th>Compound ID</th><th>SMILES</th><th>AI Score</th></tr>
    {rows}
  </table>
</div>"""


def _build_docking_section(data: dict) -> str:
    s = data["stages"].get("docking", {})
    if not s:
        return ""
    method_str = _get_stage_method(s, "DockingResult")
    method_html = f" &bull; Method: {method_str}" if method_str else ""
    dr_art = s.get("DockingResult", {})
    poses = dr_art.get("poses", [])
    top20 = poses[:20]
    rows = ""
    for p in top20:
        energy = p.get("binding_energy", 0)
        rows += f"<tr><td>{p.get('compound_id', 'N/A')}</td><td>{energy:.2f} kcal/mol</td><td style='font-family:monospace;font-size:0.78em'>{p.get('pose_file', '')}</td></tr>"
    return f"""<div class="card">
  <h2>Docking Results — Top 20</h2>
  <p style="color:#64748b;margin-bottom:12px">Compounds docked: {s.get('metrics', {}).get('num_poses', 0):,}{method_html}</p>
  <table>
    <tr><th>Compound ID</th><th>Binding Energy</th><th>Pose File</th></tr>
    {rows}
  </table>
</div>"""


def _build_admet_section(data: dict) -> str:
    s = data["stages"].get("admet", {})
    if not s:
        return ""
    method_str = _get_stage_method(s, "ADMETResult")
    method_html = f" &bull; Method: {method_str}" if method_str else ""
    ar_art = s.get("ADMETResult", {})
    profiles = ar_art.get("profiles", [])
    risk = ar_art.get("risk_flags", [])
    passed = len(profiles) - len(risk)
    top20 = profiles[:20]
    rows = ""
    for p in top20:
        rows += f"<tr><td>{p.get('compound_id', '')}</td><td>{p.get('qed', 0):.3f}</td><td>{p.get('sa_score', 0):.1f}</td><td>{'&#10003;' if p.get('lipinski_pass') else '&#10007;'}</td><td>{'&#10007;' if p.get('pains_flag') else '&#10003;'}</td><td>{p.get('molecular_weight', 0):.0f}</td></tr>"
    return f"""<div class="card">
  <h2>ADMET Results</h2>
  <p style="color:#64748b;margin-bottom:12px">Tested: {len(profiles)} &bull; Passed: {passed} &bull; Risk Flags: {len(risk)}{method_html}</p>
  <table>
    <tr><th>Compound</th><th>QED</th><th>SA Score</th><th>Lipinski</th><th>PAINS Clean</th><th>MW</th></tr>
    {rows}
  </table>
</div>"""


def _build_ranking_section(data: dict) -> str:
    s = data["stages"].get("ranking", {})
    if not s:
        return ""
    method_str = _get_stage_method(s, "RankingResult")
    method_html = f" &bull; Method: {method_str}" if method_str else ""
    rr_art = s.get("RankingResult", {})
    hits = rr_art.get("hits", [])
    top20 = hits[:20]
    rows = ""
    for h in top20:
        rows += f"<tr><td><strong>{h.get('rank', '')}</strong></td><td>{h.get('compound_id', '')}</td><td style='font-family:monospace;font-size:0.78em'>{h.get('smiles', '')}</td><td>{h.get('final_score', 0):.4f}</td><td>{h.get('ai_score', 0):.3f}</td><td>{h.get('dock_score', 0):.1f}</td></tr>"
    return f"""<div class="card">
  <h2>Final Ranking — Top 20 Candidates</h2>
  <p style="color:#64748b;margin-bottom:12px">Total ranked: {s.get('metrics', {}).get('num_hits', 0)} &bull; Top Score: {s.get('metrics', {}).get('top_score', 0):.4f}{method_html}</p>
  <table>
    <tr><th>Rank</th><th>Compound ID</th><th>SMILES</th><th>Final Score</th><th>AI Score</th><th>Dock Score</th></tr>
    {rows}
  </table>
</div>"""


def _build_provenance_section(data: dict) -> str:
    rows = ""
    for name in _STAGE_ORDER:
        if name in data["stages"]:
            s = data["stages"][name]
            prov = s.get("_provenance", {})
            for atype, info in prov.items():
                pid = info.get("produced_by", "?")
                pv = info.get("plugin_version", "?")
                rows += f"""<tr>
                  <td>{_STAGE_LABELS.get(name, name)}</td>
                  <td>{atype}</td>
                  <td><span style="font-family:monospace;font-size:0.85em">{pid} v{pv}</span></td>
                </tr>"""
    if not rows:
        rows = """<tr><td colspan="3" style="text-align:center;color:#94a3b8">No provenance data available</td></tr>"""
    return f"""<div class="trace">
    <strong>Platform:</strong> DI-2 v1.0 &bull;
    <strong>Framework:</strong> Plugin-based Pipeline<br>
    <strong>Artifacts:</strong> Each result carries provenance metadata (plugin_id, version, timestamp, checksum)<br>
    <strong>Full provenance:</strong> Available in <code>metadata/provenance.json</code>
  </div>
  <table>
    <tr><th>Stage</th><th>Output Artifact</th><th>Provenance</th></tr>
    {rows}
  </table>"""
