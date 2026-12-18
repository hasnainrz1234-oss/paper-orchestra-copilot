#!/usr/bin/env python3
"""G4/G5 LaTeX validator.

Usage:
  python validate_latex.py --tex paper.tex [--figures-dir latex_writeup/figures]
                           [--anonymous] [--blocklist names.txt]
                           [--pdf final_paper.pdf] [--page-limit 8] [--json]

Checks: environment pairing (incl. figure*), cleveref trap, includegraphics
targets exist with figures/ prefix, every figure referenced, floats before
Conclusion, placeholders/TODOs, anonymity leaks, optional PDF page count.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _common import Report, read_text, strip_comments  # noqa: E402

ENV_RE = re.compile(r"\\(begin|end)\{([^}]+)\}")
GRAPHICS_RE = re.compile(r"\\includegraphics\s*(?:\[[^\]]*\])?\{([^}]+)\}")
LABEL_RE = re.compile(r"\\label\{([^}]+)\}")
REF_RE = re.compile(r"\\(?:ref|cref|Cref|eqref|autoref|pageref)\{([^}]+)\}")
FLOAT_LABEL_PREFIXES = ("fig:", "tab:", "figure", "table", "fig_", "tab_")
PLACEHOLDERS = ["TODO", "TBD", "XXX", "Lorem ipsum", "TITLE TO BE SET", "[insert", "??"]


def check_environments(tex: str, rep: Report) -> None:
    failures_before = sum(1 for f in rep.findings if f["level"] == "fail")
    stack: list[tuple[str, int]] = []
    for m in ENV_RE.finditer(tex):
        kind, env = m.group(1), m.group(2)
        line = tex.count("\n", 0, m.start()) + 1
        if kind == "begin":
            stack.append((env, line))
        else:
            if not stack:
                rep.fail(f"\\end{{{env}}} without matching \\begin", f"line {line}")
            elif stack[-1][0] != env:
                rep.fail(f"environment mismatch: \\begin{{{stack[-1][0]}}} (line {stack[-1][1]}) "
                         f"closed by \\end{{{env}}}", f"line {line}")
                stack.pop()
            else:
                stack.pop()
    for env, line in stack:
        rep.fail(f"unclosed environment: \\begin{{{env}}}", f"line {line}")
    if not stack and sum(1 for f in rep.findings if f["level"] == "fail") == failures_before:
        rep.ok("all environments paired")


def check_figures(tex: str, tex_path: Path, figures_dir: str, rep: Report) -> None:
    base = Path(figures_dir) if figures_dir else tex_path.parent / "figures"
    graphics = GRAPHICS_RE.findall(tex)
    labels = set(LABEL_RE.findall(tex))
    refs = set()
    for group in REF_RE.findall(tex):
        refs.update(k.strip() for k in group.split(","))
    rep.metrics["includegraphics_count"] = len(graphics)

    for target in graphics:
        if not target.startswith("figures/"):
            rep.warn(f"includegraphics should use figures/ prefix: {target}")
        candidate = tex_path.parent / target
        fallback = base / Path(target).name
        if not candidate.exists() and not fallback.exists():
            # TeX may add the extension; accept any same-stem file.
            stem_hits = list(base.glob(Path(target).stem + ".*")) if base.is_dir() else []
            if not stem_hits:
                rep.fail(f"figure file not found: {target}")
    fig_labels = {l for l in labels if l.startswith(FLOAT_LABEL_PREFIXES)}
    unreferenced = sorted(fig_labels - refs)
    if unreferenced:
        rep.fail(f"figures/tables never referenced in text: {unreferenced}")
    other_unreferenced = sorted(labels - fig_labels - refs)
    if other_unreferenced:
        rep.warn(f"labels never referenced: {other_unreferenced}")
    dangling = sorted(r for r in refs if r not in labels)
    if dangling:
        rep.fail(f"references to missing labels: {dangling}")

    conclusion = re.search(r"\\section\*?\{Conclusion", tex)
    if conclusion:
        appendix = re.search(r"\\appendix|\\section\*?\{Appendix", tex)
        limit = appendix.start() if appendix and appendix.start() > conclusion.start() else len(tex)
        late = [m.group(2) for m in ENV_RE.finditer(tex)
                if m.group(1) == "begin" and m.group(2) in ("figure", "figure*", "table", "table*")
                and conclusion.start() < m.start() < limit]
        if late:
            rep.fail(f"floats placed after Conclusion (move before it or to Appendix): {late}")


def check_anonymity(tex: str, blocklist: str, rep: Report) -> None:
    hits = []
    for pat, label in [
        (r"\\author\{[^}]*[A-Za-z]{3,}", "author block with names"),
        (r"[\w.+-]+@[\w-]+\.[\w.]+", "email address"),
        (r"\\affil|\\institute|\\institution|\\thanks\{[^}]*[Uu]niversity", "affiliation text"),
        (r"\\(?:institution|affiliation)\{[^}]+\}", "institution block"),
        (r"\b\d{4}-\d{4}-\d{4}-\d{3}[\dX]\b", "ORCID iD"),
        (r"(?i)\bfunded by\b|\bgrant\s+(?:no\.?|number|#)\s*\S+", "funding/grant acknowledgment"),
        (r"github\.com/(?!anonymous)[\w-]+", "non-anonymous GitHub link"),
    ]:
        for m in re.finditer(pat, tex):
            snippet = m.group(0)
            if "Anonymous" in snippet or "anonymous" in snippet:
                continue
            hits.append(f"{label}: {snippet[:60]}")
    if blocklist:
        for name in read_text(blocklist).splitlines():
            name = name.strip()
            if name and name.lower() in tex.lower():
                hits.append(f"blocklisted term present: {name}")
    if re.search(r"\\section\*?\{Acknowledg", tex):
        rep.warn("Acknowledgments section present in anonymous mode; most double-blind "
                 "venues require omitting it until camera-ready")
    rep.metrics["anonymity_hits"] = hits
    for hit in hits:
        rep.fail(f"anonymity leak: {hit}")
    if not hits:
        rep.ok("anonymity scan clean")


def pdf_pages(pdf_path: str) -> int | None:
    p = Path(pdf_path)
    if p.stat().st_size > 50_000_000:
        return None
    data = p.read_bytes()
    count = len(re.findall(rb"/Type\s*/Page[^s]", data))
    return count or None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tex", required=True)
    ap.add_argument("--figures-dir", default="")
    ap.add_argument("--anonymous", action="store_true", help="Enforce double-blind anonymity scan")
    ap.add_argument("--blocklist", default="", help="File with author/institution terms, one per line")
    ap.add_argument("--pdf", default="")
    ap.add_argument("--page-limit", type=int, default=0)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    rep = Report("validate_latex")
    tex_path = Path(args.tex)
    tex = strip_comments(read_text(tex_path))

    if "cleverref" in tex:
        rep.fail("found 'cleverref' - the package is 'cleveref'; fix the spelling")
    if r"\documentclass" not in tex:
        rep.fail("missing \\documentclass")
    check_environments(tex, rep)
    check_figures(tex, tex_path, args.figures_dir, rep)

    for marker in PLACEHOLDERS:
        if marker in tex:
            rep.fail(f"placeholder text remains: {marker!r}")
    if "booktabs" in tex or "\\toprule" in tex:
        rep.ok("booktabs table style in use")
    elif "\\begin{tabular}" in tex:
        rep.warn("tables present without booktabs (\\toprule/\\midrule/\\bottomrule expected)")

    if args.anonymous:
        check_anonymity(tex, args.blocklist, rep)

    if args.pdf:
        pages = pdf_pages(args.pdf)
        rep.metrics["pdf_pages"] = pages
        if pages is None:
            rep.warn("could not count PDF pages with the stdlib heuristic; verify manually")
        elif args.page_limit and pages > args.page_limit:
            rep.fail(f"PDF has {pages} pages, over the {args.page_limit}-page limit; "
                     "if the venue excludes references/appendix, recount main text and "
                     "pass the effective limit")
        else:
            rep.ok(f"PDF page count (heuristic): {pages}")

    if rep.passed:
        rep.ok("LaTeX checks passed")
    return rep.emit(args.json)


if __name__ == "__main__":
    raise SystemExit(main())
