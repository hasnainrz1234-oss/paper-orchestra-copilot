#!/usr/bin/env python3
"""G2 citation gate: cited keys subset of verified map subset of bib;
P0 coverage; research-cutoff discipline. Covers natbib and biblatex
cite commands. Exit 0 pass, 1 gate fail, 2 usage error."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import (Report, count_cite_commands, extract_bib_keys,
                     extract_cite_keys, load_json, read_text)


def coerce_year(entry: dict, key: str, rep: Report) -> int | None:
    raw = entry.get("year")
    if raw is None:
        return None
    try:
        return int(str(raw).strip())
    except (TypeError, ValueError):
        rep.fail(f"citation map entry '{key}' has non-integer year: {raw!r}")
        return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tex", required=True)
    ap.add_argument("--map", required=True)
    ap.add_argument("--bib", required=True)
    ap.add_argument("--cutoff", default="", help="YYYY-MM research cutoff")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    rep = Report("validate_citations")
    tex = read_text(args.tex)
    cmap = load_json(args.map, default={})
    if not isinstance(cmap, dict):
        rep.fail("citation map must be a JSON object keyed by citation key")
        cmap = {}
    bib_keys = extract_bib_keys(read_text(args.bib))
    bib_set = set(bib_keys)
    dupes = sorted({k for k in bib_keys if bib_keys.count(k) > 1})
    if dupes:
        rep.warn(f"duplicate bib keys: {', '.join(dupes)}")

    cited = extract_cite_keys(tex)
    n_commands = count_cite_commands(tex)
    if n_commands > 0 and not cited:
        rep.fail(f"found {n_commands} citation commands but extracted zero keys; "
                 "unsupported citation syntax must be checked manually")
    cited_set = set(cited)

    for key in sorted(cited_set):
        entry = cmap.get(key)
        if entry is None:
            rep.fail(f"cited key '{key}' is not in citation_map.json")
            continue
        if not isinstance(entry, dict):
            rep.fail(f"citation map entry '{key}' is not an object")
            continue
        if entry.get("status") != "verified":
            rep.fail(f"cited key '{key}' is not verified (status={entry.get('status', 'missing')})")
        if key not in bib_set:
            rep.fail(f"cited key '{key}' is missing from references.bib")

    p0 = {k for k, v in cmap.items() if isinstance(v, dict) and v.get("priority") == "P0"}
    p1 = {k for k, v in cmap.items() if isinstance(v, dict) and v.get("priority") == "P1"}
    for key in sorted(p0):
        if cmap[key].get("status") != "verified":
            rep.fail(f"P0 must-cite entry '{key}' is not verified (status={cmap[key].get('status', 'missing')})")
    p0_missing = sorted(p0 - cited_set)
    if p0_missing:
        rep.fail(f"P0 must-cite papers not cited: {', '.join(p0_missing)}")

    if args.cutoff:
        try:
            cy, cm = (int(x) for x in args.cutoff.split("-"))
        except ValueError:
            print("error: --cutoff must be YYYY-MM", file=sys.stderr)
            return 2
        for key in sorted(cited_set):
            entry = cmap.get(key)
            if not isinstance(entry, dict):
                continue
            year = coerce_year(entry, key, rep)
            if year is None:
                rep.warn(f"cited entry '{key}' has no usable year; cutoff unchecked")
                continue
            month = entry.get("month")
            try:
                month = int(month) if month is not None else 12
            except (TypeError, ValueError):
                month = 12
            if (year, month) > (cy, cm) and entry.get("cutoff_status") != "concurrent":
                rep.fail(f"cited entry '{key}' ({year}-{month:02d}) is after cutoff "
                         f"{args.cutoff} but not marked concurrent")

    rep.metrics = {
        "cited_keys": sorted(cited_set),
        "cited_count": len(cited_set),
        "map_count": len(cmap),
        "bib_count": len(bib_set),
        "p0_coverage": f"{len(p0 & cited_set)}/{len(p0)}",
        "p1_coverage": f"{len(p1 & cited_set)}/{len(p1)}",
    }
    if rep.passed:
        rep.ok(f"all {len(cited_set)} cited keys verified; P0 coverage {rep.metrics['p0_coverage']}")
    return rep.emit(args.json)


if __name__ == "__main__":
    raise SystemExit(main())
