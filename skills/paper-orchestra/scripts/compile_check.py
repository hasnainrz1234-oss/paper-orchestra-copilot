#!/usr/bin/env python3
"""Compile a LaTeX project in a temp copy and report parsed errors.

Usage:
  python compile_check.py --tex latex_writeup/paper.tex [--timeout 180] [--json]

Uses latexmk when available, else pdflatex+bibtex sequence. Never modifies
the source directory. Exit 1 = compile failed or no engine, 0 = compiled.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _common import Report  # noqa: E402

ERROR_RE = re.compile(r"^(!.*|.*?:\d+:.*(?:Error|error).*|LaTeX Error:.*|Undefined control sequence.*)$", re.M)


def run(cmd: list[str], cwd: Path, timeout: int) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, check=False)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tex", required=True)
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    rep = Report("compile_check")
    tex_path = Path(args.tex).resolve()
    if not tex_path.exists():
        rep.fail(f"tex file not found: {tex_path}")
        return rep.emit(args.json)

    latexmk = shutil.which("latexmk")
    pdflatex = shutil.which("pdflatex")
    if not latexmk and not pdflatex:
        rep.fail("no TeX engine found (latexmk/pdflatex); compile not run - deliver validated source "
                 "and state this plainly")
        rep.metrics["engine"] = None
        return rep.emit(args.json)

    with tempfile.TemporaryDirectory(prefix="po-compile-") as tmp:
        work = Path(tmp) / "build"
        # Exclude latexmk rc files: latexmk executes them as Perl, so a
        # manuscript-supplied rc would be arbitrary code execution.
        shutil.copytree(tex_path.parent, work,
                        ignore=shutil.ignore_patterns("latexmkrc", ".latexmkrc"))
        main_tex = work / tex_path.name
        try:
            if latexmk:
                proc = run([latexmk, "-norc", "-pdf", "-interaction=nonstopmode",
                            "-halt-on-error", "-no-shell-escape",
                            main_tex.name], work, args.timeout)
                log = proc.stdout + proc.stderr
            else:
                log = ""
                bibtex = shutil.which("bibtex")
                if not bibtex:
                    rep.warn("bibtex not found; compiling without bibliography pass")
                sequence = [[pdflatex, "-interaction=nonstopmode", "-halt-on-error",
                             "-no-shell-escape", main_tex.name]]
                if bibtex:
                    sequence.append([bibtex, main_tex.stem])
                sequence += [[pdflatex, "-interaction=nonstopmode", "-halt-on-error",
                              "-no-shell-escape", main_tex.name],
                             [pdflatex, "-interaction=nonstopmode", "-halt-on-error",
                              "-no-shell-escape", main_tex.name]]
                for cmd in sequence:
                    proc = run(cmd, work, args.timeout)
                    log += proc.stdout + proc.stderr
                    if proc.returncode != 0 and cmd[0] == pdflatex:
                        break
        except subprocess.TimeoutExpired:
            rep.fail(f"compile timed out after {args.timeout}s")
            return rep.emit(args.json)

        pdf = work / (main_tex.stem + ".pdf")
        rep.metrics["engine"] = "latexmk" if latexmk else "pdflatex"
        rep.metrics["pdf_produced"] = pdf.exists()
        errors = ERROR_RE.findall(log)
        rep.metrics["error_count"] = len(errors)
        if pdf.exists() and not errors:
            pages = None
            if pdf.stat().st_size <= 50_000_000:
                pages = len(re.findall(rb"/Type\s*/Page[^s]", pdf.read_bytes())) or None
            rep.metrics["pdf_pages"] = pages
            rep.ok(f"compiled successfully ({pages} pages, heuristic count)")
        else:
            for err in errors[:10]:
                rep.fail(f"compile error: {err.strip()[:160]}")
            if not errors:
                rep.fail("compile failed without a parsed error line; inspect the TeX log manually")
    return rep.emit(args.json)


if __name__ == "__main__":
    raise SystemExit(main())
