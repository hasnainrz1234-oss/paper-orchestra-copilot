#!/usr/bin/env python3
"""G0 preflight: check paper project inputs, template, figures, and tools.

Usage:
  python preflight.py --project <dir> [--engine] [--json]

Exit 0 = ready, 1 = missing required input, 2 = usage error.
Key presence is reported by NAME only; values are never read or printed.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _common import Report  # noqa: E402

IDEA_NAMES = ["idea.md", "idea_sparse.md", "idea_dense.md"]
LOG_NAMES = ["experimental_log.md", "experiment_log.md", "results.md"]
ENGINE_KEYS = ["SEMANTIC_SCHOLAR_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY",
               "VERTEX_AI_PROJECT", "VERTEX_AI_LOCATION"]
ENGINE_MODULES = ["google.genai", "openai", "matplotlib", "pydantic", "dotenv"]


def find_first(directory: Path, names: list[str]) -> Path | None:
    for name in names:
        candidate = directory / name
        if candidate.exists():
            return candidate
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", required=True, help="Paper project directory")
    ap.add_argument("--engine", action="store_true",
                    help="Also check upstream-engine environment (keys by name, modules)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    project = Path(args.project)
    rep = Report("preflight")
    if not project.is_dir():
        rep.fail(f"project directory does not exist: {project}")
        return rep.emit(args.json)

    raw = project / "raw_materials"
    search_dirs = [raw, project]
    idea = next((p for d in search_dirs if (p := find_first(d, IDEA_NAMES))), None)
    log = next((p for d in search_dirs if (p := find_first(d, LOG_NAMES))), None)
    if idea:
        rep.ok(f"idea file: {idea.relative_to(project)} ({idea.stat().st_size} bytes)")
        if idea.stat().st_size < 200:
            rep.warn("idea file is very short (<200 bytes); outline quality will suffer")
    else:
        rep.fail(f"no idea file found (looked for {IDEA_NAMES} in raw_materials/ and project root)")
    if log:
        rep.ok(f"experimental log: {log.relative_to(project)} ({log.stat().st_size} bytes)")
    else:
        rep.fail(f"no experimental log found (looked for {LOG_NAMES})")

    latex_dir = project / "latex_writeup"
    template = latex_dir / "template.tex"
    guidelines = latex_dir / "guidelines.md"
    if template.exists():
        rep.ok("latex template present: latex_writeup/template.tex")
    else:
        rep.warn("no latex_writeup/template.tex yet (needed before G3 drafting)")
    if guidelines.exists():
        rep.ok("venue guidelines present: latex_writeup/guidelines.md")
    else:
        rep.warn("no latex_writeup/guidelines.md; venue profile defaults will be used")

    figures_dir = (raw / "figures") if (raw / "figures").is_dir() else (latex_dir / "figures")
    figures = []
    if figures_dir.is_dir():
        figures = sorted(p.name for p in figures_dir.iterdir()
                         if p.suffix.lower() in {".pdf", ".png", ".jpg", ".jpeg"})
    rep.metrics["figures"] = figures
    if figures:
        rep.ok(f"{len(figures)} figure file(s) in {figures_dir.relative_to(project)}")
        if not (figures_dir / "info.json").exists():
            rep.warn("figures/info.json missing; scaffold can stub it, captions still need confirmation")
    else:
        rep.warn("no figure files found; plotting plan must generate them or figures are a gap")

    for tool in ("pdflatex", "latexmk", "bibtex"):
        rep.metrics[f"tool_{tool}"] = bool(shutil.which(tool))
    if shutil.which("latexmk") or shutil.which("pdflatex"):
        rep.ok("TeX engine available for compile checks")
    else:
        rep.warn("no TeX engine found; deliver validated source and state compile was not run")

    if args.engine:
        for key in ENGINE_KEYS:
            present = bool(os.environ.get(key))
            rep.metrics[f"key_{key}"] = present
            (rep.ok if present else rep.warn)(f"env {key}: {'set' if present else 'not set'}")
        for module in ENGINE_MODULES:
            try:
                found = importlib.util.find_spec(module) is not None
            except (ImportError, ModuleNotFoundError, ValueError, AttributeError):
                found = False
            rep.metrics[f"module_{module}"] = found
            (rep.ok if found else rep.fail)(f"python module {module}: {'available' if found else 'missing'}")
        if sys.version_info < (3, 11):
            rep.warn(f"upstream engine targets Python 3.11; current is {sys.version.split()[0]}")

    return rep.emit(args.json)


if __name__ == "__main__":
    raise SystemExit(main())
