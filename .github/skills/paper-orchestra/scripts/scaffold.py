#!/usr/bin/env python3
"""Scaffold a PaperOrchestra paper project from bundled templates.

Usage:
  python scaffold.py --project <dir> --venue <profile> [--force] [--json]

Profiles: cvpr2025, iclr2025, ml-conference-generic, journal-article,
scoping-review, thesis-chapter. Existing files are never overwritten
unless --force is given (and then only scaffold-owned files).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _common import Report  # noqa: E402

SKILL_DIR = Path(__file__).resolve().parent.parent
PROFILES = ["cvpr2025", "iclr2025", "ml-conference-generic",
            "journal-article", "scoping-review", "thesis-chapter"]

GENERIC_TEMPLATE = r"""\documentclass[10pt]{article}
\usepackage[capitalize]{cleveref}
\usepackage{booktabs}
\usepackage{graphicx}
\usepackage{hyperref}
\title{TITLE TO BE SET FROM IDEA FILE}
\author{Anonymous Authors}
\begin{document}
\maketitle
\begin{abstract}
\end{abstract}
\section{Introduction}
\section{Related Work}
\section{Method}
\section{Experiments}
\section{Conclusion}
\bibliographystyle{plain}
\bibliography{references}
\end{document}
"""


def write_if_absent(path: Path, content: str, rep: Report, force: bool) -> None:
    if path.exists():
        existing = path.read_text(encoding="utf-8", errors="replace")
        if existing == content:
            rep.ok(f"unchanged {path.name}")
            return
        if not force:
            rep.warn(f"kept existing file: {path.name}")
            return
        # --force never destroys user data silently: back up first.
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
        backup = path.with_name(f"{path.name}.backup-{stamp}")
        n = 2
        while backup.exists():
            backup = path.with_name(f"{path.name}.backup-{stamp}-{n}")
            n += 1
        backup.write_text(existing, encoding="utf-8")
        rep.warn(f"backed up existing {path.name} to {backup.name} before overwrite")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    rep.ok(f"created {path}")


def template_text(name: str) -> str:
    p = SKILL_DIR / "templates" / name
    return p.read_text(encoding="utf-8") if p.exists() else ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--project", required=True)
    ap.add_argument("--venue", default="ml-conference-generic", choices=PROFILES)
    ap.add_argument("--force", action="store_true", help="Overwrite scaffold-owned files")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    project = Path(args.project)
    if project.exists() and not project.is_dir():
        print(f"error: project path exists and is not a directory: {project}", file=sys.stderr)
        return 2
    rep = Report("scaffold")
    raw = project / "raw_materials"
    latex = project / "latex_writeup"
    (raw / "figures").mkdir(parents=True, exist_ok=True)
    (latex / "figures").mkdir(parents=True, exist_ok=True)
    (project / "literature_agent_output").mkdir(parents=True, exist_ok=True)
    (project / "peer_reviews").mkdir(parents=True, exist_ok=True)

    write_if_absent(raw / "idea.md", template_text("idea.md"), rep, args.force)
    write_if_absent(raw / "experimental_log.md", template_text("experimental_log.md"), rep, args.force)
    write_if_absent(raw / "figures" / "info.json", "[]\n", rep, args.force)
    write_if_absent(latex / "template.tex", GENERIC_TEMPLATE, rep, args.force)
    write_if_absent(latex / "guidelines.md",
                    f"# Venue profile: {args.venue}\n\nSee the skill's references/venue-profiles.md "
                    f"for the {args.venue} constraints. Replace this file with the venue's "
                    "official guidelines when available.\n", rep, args.force)
    write_if_absent(latex / "references.bib", "% Verified entries only. Keys must match citation_map.json.\n", rep, args.force)
    write_if_absent(project / "derived_claims.json", "[]\n", rep, args.force)
    write_if_absent(project / "worklog.json", "[]\n", rep, args.force)
    write_if_absent(project / "literature_agent_output" / "citation_map.json", "{}\n", rep, args.force)
    write_if_absent(project / "README.md",
                    f"# Paper project ({args.venue})\n\nScaffolded by the paper-orchestra Copilot skill.\n\n"
                    "1. Fill `raw_materials/idea.md` and `raw_materials/experimental_log.md`.\n"
                    "2. Replace `latex_writeup/template.tex` + `guidelines.md` with the official venue template.\n"
                    "3. Ask Copilot: \"Use paper-orchestra to write this paper.\"\n", rep, args.force)

    rep.metrics["venue"] = args.venue
    rep.metrics["project"] = str(project)
    return rep.emit(args.json)


if __name__ == "__main__":
    raise SystemExit(main())
