#!/usr/bin/env python3
"""Bundle the gates into a scorecard (JSON + Markdown).

Usage:
  python evaluate.py --project <dir> [--tex latex_writeup/paper.tex]
                     [--venue iclr2025] [--anonymous] [--cutoff YYYY-MM]
                     [--compile] [--json]

Discovers standard project files when paths are not given. Grade:
A = all run gates pass; B = pass with warnings; C = only input-gap failures
(missing files, compile not run); F = any work-product failure (untraced
number, unverified cite, broken LaTeX, compile error, defective outline).
The gate list always outranks the grade.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _common import Report  # noqa: E402

SCRIPTS = Path(__file__).resolve().parent
# Grade C is reserved for missing-input failures only. Any other failure
# (broken LaTeX, compile error, outline defect) is grade F territory:
# the work product itself is wrong, not merely incomplete.
INPUT_GAP_MARKERS = ("not found", "missing", "no TeX engine", "compile not run",
                     "incomplete", "cannot run", "has not produced")
FIDELITY_GATES = ("G2_literature", "G4_numbers", "G4_latex", "G5_compile")


def run_check(script: str, argv: list[str]) -> dict:
    try:
        proc = subprocess.run([sys.executable, str(SCRIPTS / script), *argv, "--json"],
                              capture_output=True, text=True, check=False, timeout=300)
    except subprocess.TimeoutExpired:
        return {"check": script, "status": "fail", "metrics": {},
                "findings": [{"level": "fail", "message": f"checker timed out: {script}", "where": ""}]}
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {"check": script, "status": "fail", "metrics": {},
                "findings": [{"level": "fail", "message": f"checker produced no JSON: {proc.stdout[:200]} {proc.stderr[:200]}", "where": ""}]}


def gate_status(result: dict) -> tuple[str, list[str]]:
    evidence = [f["message"] for f in result.get("findings", []) if f["level"] != "pass"]
    if result.get("status") == "pass":
        return ("warn" if any(f["level"] == "warn" for f in result.get("findings", [])) else "pass"), evidence
    return "fail", evidence


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", required=True)
    ap.add_argument("--tex", default="")
    ap.add_argument("--venue", default="")
    ap.add_argument("--anonymous", action="store_true")
    ap.add_argument("--cutoff", default="")
    ap.add_argument("--compile", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    project = Path(args.project)
    rep = Report("evaluate")
    if not project.is_dir():
        print(f"error: project directory not found: {project}", file=sys.stderr)
        return 2
    tex = Path(args.tex) if args.tex else (project / "latex_writeup" / "paper.tex")
    if not tex.exists():
        candidates = []
        if (project / "latex_writeup").is_dir():
            candidates = [c for c in sorted((project / "latex_writeup").glob("*.tex"))
                          if c.name not in ("template.tex", "paper_bad.tex")]
        tex = candidates[0] if candidates else tex
    log = project / "raw_materials" / "experimental_log.md"
    idea = project / "raw_materials" / "idea.md"
    outline = project / "outline.json"
    cmap = project / "literature_agent_output" / "citation_map.json"
    bib = project / "latex_writeup" / "references.bib"
    derived = project / "derived_claims.json"

    gates: dict[str, dict] = {}
    metrics: dict = {}
    gaps: list[str] = []

    def add_gate(name: str, result: dict | None, gap_hint: str = "") -> None:
        if result is None:
            gates[name] = {"status": "not-run", "evidence": [gap_hint] if gap_hint else []}
            if gap_hint:
                gaps.append(gap_hint)
            return
        status, evidence = gate_status(result)
        gates[name] = {"status": status, "evidence": evidence}
        metrics[name] = result.get("metrics", {})
        if status == "fail":
            gaps.extend(evidence[:5])

    add_gate("G0_intake", run_check("preflight.py", ["--project", str(project)]))

    if outline.exists():
        materials = ",".join(str(p) for p in (idea, log) if p.exists())
        argv = [str(outline)] + (["--materials", materials] if materials else [])
        add_gate("G1_outline", run_check("validate_outline.py", argv))
    else:
        add_gate("G1_outline", None, "outline.json missing: run the outline stage (G1)")

    if tex.exists() and cmap.exists() and bib.exists():
        argv = ["--tex", str(tex), "--map", str(cmap), "--bib", str(bib)]
        if args.cutoff:
            argv += ["--cutoff", args.cutoff]
        add_gate("G2_literature", run_check("validate_citations.py", argv))
    else:
        add_gate("G2_literature", None, "tex/citation_map/bib incomplete: finish the literature stage (G2)")

    if tex.exists() and log.exists():
        argv = ["--tex", str(tex), "--log", str(log),
                "--ledger-out", str(project / "claim_ledger.json")]
        if idea.exists():
            argv += ["--idea", str(idea)]
        if derived.exists():
            argv += ["--derived", str(derived)]
        if cmap.exists():
            argv += ["--map", str(cmap)]
        add_gate("G4_numbers", run_check("check_numbers.py", argv))
    else:
        add_gate("G4_numbers", None, "tex or experimental log missing: number fidelity cannot run")

    if tex.exists():
        argv = ["--tex", str(tex)]
        if args.anonymous:
            argv.append("--anonymous")
        add_gate("G4_latex", run_check("validate_latex.py", argv))
    else:
        add_gate("G4_latex", None, "no .tex found: draft stage (G3) has not produced a manuscript")

    if args.compile and tex.exists():
        add_gate("G5_compile", run_check("compile_check.py", ["--tex", str(tex)]))
    else:
        add_gate("G5_compile", None, "compile not run (pass --compile); state this in the delivery report")

    def is_input_gap(evidence: list[str]) -> bool:
        return bool(evidence) and all(
            any(marker in ev for marker in INPUT_GAP_MARKERS) for ev in evidence)

    fidelity_fail = any(
        name in FIDELITY_GATES and g["status"] == "fail" and not is_input_gap(g["evidence"])
        for name, g in gates.items())
    other_fail = any(
        name not in FIDELITY_GATES and g["status"] == "fail" and not is_input_gap(g["evidence"])
        for name, g in gates.items())
    any_warn = any(g["status"] == "warn" for g in gates.values())
    any_not_run = any(g["status"] == "not-run" for g in gates.values())
    if fidelity_fail or other_fail:
        grade = "F"
    elif any_not_run:
        grade = "C"
    elif any_warn:
        grade = "B"
    else:
        grade = "A"

    scorecard = {
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "project": str(project),
        "venue": args.venue,
        "gates": gates,
        "metrics": metrics,
        "grade": grade,
        "gaps": gaps,
    }
    (project / "scorecard.json").write_text(json.dumps(scorecard, indent=2), encoding="utf-8")
    md = [f"# Scorecard - grade {grade}", "", f"Generated {scorecard['generated']} for `{project}`.", ""]
    for name, gate in gates.items():
        md.append(f"## {name}: {gate['status']}")
        md += [f"- {ev}" for ev in gate["evidence"]] or ["- no issues"]
        md.append("")
    if gaps:
        md += ["## Gaps to close", ""] + [f"- {g}" for g in gaps] + [""]
    (project / "scorecard.md").write_text("\n".join(md), encoding="utf-8")

    rep.metrics["grade"] = grade
    rep.metrics["gates"] = {k: v["status"] for k, v in gates.items()}
    (rep.ok if grade in ("A", "B") else rep.fail)(f"scorecard grade {grade}; gates: {rep.metrics['gates']}")
    rep.ok(f"scorecard written: {project / 'scorecard.md'}")
    return rep.emit(args.json)


if __name__ == "__main__":
    raise SystemExit(main())
