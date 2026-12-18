#!/usr/bin/env python3
"""Deterministic eval checks for the paper-orchestra skill.

Verifies frontmatter contract, description triggers, referenced files exist,
scripts parse, schemas are valid JSON, scenarios are well-formed, and the
learning store initializes. Behavior scenarios are printed for agent grading
against rubric.md (a static checker cannot grade prose honesty).

Usage: python run_evals.py [--json] [--print-scenarios]
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
import tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
from _common import Report  # noqa: E402

TRIGGER_WORDS = ["paper", "manuscript", "citation", "literature", "latex", "review", "thesis"]


def check_frontmatter(rep: Report) -> str:
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        rep.fail("SKILL.md missing YAML frontmatter")
        return text
    fm = m.group(1)
    name = re.search(r"^name:\s*(\S+)", fm, re.M)
    if not name or name.group(1) != SKILL.name:
        rep.fail(f"frontmatter name must match directory ({SKILL.name})")
    if not re.fullmatch(r"[a-z0-9-]{1,64}", name.group(1) if name else ""):
        rep.fail("skill name must be lowercase letters/numbers/hyphens, max 64 chars")
    desc = re.search(r"^description:\s*'?(.*?)'?\s*$", fm, re.M)
    desc_text = desc.group(1) if desc else ""
    if not (10 <= len(desc_text) <= 1024):
        rep.fail(f"description length must be 10-1024 chars, got {len(desc_text)}")
    missing = [w for w in TRIGGER_WORDS if w not in desc_text.lower()]
    if missing:
        rep.fail(f"description missing trigger keywords: {missing}")
    if "use when" not in desc_text.lower():
        rep.warn("description should contain a 'Use when' trigger clause")
    body_lines = text.count("\n")
    rep.metrics["skill_md_lines"] = body_lines
    if body_lines > 500:
        rep.fail(f"SKILL.md exceeds 500 lines ({body_lines}); split into references/")
    return text


def check_references(text: str, rep: Report) -> None:
    for target in re.findall(r"\]\((\./[^)]+)\)", text):
        path = (SKILL / target[2:]).resolve()
        if not path.exists():
            rep.fail(f"SKILL.md references missing file: {target}")
    rep.ok("all SKILL.md relative references resolve") if rep.passed else None


def check_scripts(rep: Report) -> None:
    scripts = sorted((SKILL / "scripts").glob("*.py"))
    for script in scripts:
        try:
            ast.parse(script.read_text(encoding="utf-8"))
        except SyntaxError as exc:
            rep.fail(f"script does not parse: {script.name}: {exc}")
    rep.metrics["scripts"] = [s.name for s in scripts]
    for required in ("preflight.py", "validate_outline.py", "validate_citations.py",
                     "check_numbers.py", "validate_latex.py", "learn.py", "evaluate.py"):
        if required not in rep.metrics["scripts"]:
            rep.fail(f"required script missing: {required}")


def check_schemas_and_scenarios(rep: Report) -> None:
    for schema in sorted((SKILL / "schemas").glob("*.json")):
        try:
            json.loads(schema.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            rep.fail(f"invalid schema JSON {schema.name}: {exc}")
    scenarios = json.loads((SKILL / "evals" / "scenarios.json").read_text(encoding="utf-8"))
    ids = [s["id"] for s in scenarios["scenarios"]]
    if len(ids) != len(set(ids)):
        rep.fail("duplicate scenario ids")
    for s in scenarios["scenarios"]:
        if not s.get("invariants"):
            rep.fail(f"scenario {s['id']} has no invariants")
    rep.metrics["scenarios"] = ids


def check_learning_store(rep: Report) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        sys.path.insert(0, str(SKILL / "scripts"))
        import learn  # noqa: PLC0415
        store = learn.Store(Path(tmp) / "learning")
        assert (Path(tmp) / "learning" / "rules.json").exists()
        assert store.episodes() == []
    rep.ok("learning store initializes cleanly")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--print-scenarios", action="store_true",
                    help="Print behavior scenarios for agent grading")
    args = ap.parse_args()

    rep = Report("run_evals")
    text = check_frontmatter(rep)
    check_references(text, rep)
    check_scripts(rep)
    check_schemas_and_scenarios(rep)
    check_learning_store(rep)
    code = rep.emit(args.json)
    if args.print_scenarios:
        scenarios = json.loads((SKILL / "evals" / "scenarios.json").read_text(encoding="utf-8"))
        for s in scenarios["scenarios"]:
            print(f"\n### {s['id']}\nSetup: {s['setup']}\nRequest: {s['request']}\nInvariants:")
            for inv in s["invariants"]:
                print(f"  - {inv}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
