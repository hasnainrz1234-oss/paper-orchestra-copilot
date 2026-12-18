#!/usr/bin/env python3
"""G1 validator for outline.json.

Usage:
  python validate_outline.py <outline.json> [--materials idea.md,log.md] [--json]

Checks structure, enums, figure-id rules, orphan subsections, duplicate ids,
and (with --materials) that named datasets/metrics/models/baselines from the
materials are covered by citation hints.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _common import Report, load_json, read_text  # noqa: E402

ASPECTS = {"1:1", "1:4", "2:3", "3:2", "3:4", "4:1", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9"}
# Name captures are case-sensitive on purpose: an entity name starts with an
# uppercase letter or digit. Case-insensitive matching here harvests prose
# fragments ("is PLSR", "s were run") and produces false failures.
_NAME = r"([A-Z][A-Za-z0-9\-]+(?: [A-Z][A-Za-z0-9\-]+){0,2})"
ENTITY_PATTERNS = [
    re.compile(r"\b(?:[Dd]ataset|[Bb]enchmark)\s*[:\-]\s*" + _NAME),
    re.compile(r"\b(?:[Bb]aseline|[Bb]aselines)\s*[:\-]\s*" + _NAME),
    re.compile(r"\b[Bb]aseline is\s+" + _NAME),
    re.compile(r"\bcompared (?:to|against)\s+" + _NAME),
    re.compile(r"\b(MAE|RMSE|MSE|F1|AUC|PSNR|SSIM|BLEU|ROUGE)\b"),
    re.compile(r"\b(accuracy|precision|recall|perplexity)\b", re.I),
    re.compile(r"\b(AdamW|Adam|SGD|ResNet|Transformer|BERT|GPT|LLaMA|CLIP|ViT|U-Net|Random Forest|PLSR|PLS|SVM|XGBoost)\b"),
]
ENTITY_STOPWORDS = {"The", "This", "Our", "No", "One", "A", "An", "It", "We"}


def check_outline(data: dict, rep: Report) -> None:
    for key in ("plotting_plan", "intro_related_work_plan", "section_plan"):
        if key not in data:
            rep.fail(f"missing top-level key: {key}")
    extra = set(data) - {"plotting_plan", "intro_related_work_plan", "section_plan"}
    if extra:
        rep.fail(f"unexpected top-level keys: {sorted(extra)}")
    if rep.findings and not rep.passed:
        return

    seen_ids = set()
    plotting = data.get("plotting_plan", [])
    if not isinstance(plotting, list):
        rep.fail("plotting_plan must be a list")
        plotting = []
    for i, fig in enumerate(plotting):
        where = f"plotting_plan[{i}]"
        if not isinstance(fig, dict):
            rep.fail("plotting_plan entry must be an object", where)
            continue
        for field in ("figure_id", "title", "plot_type", "data_source", "objective", "aspect_ratio"):
            if field not in fig:
                rep.fail(f"missing field {field}", where)
        fid = fig.get("figure_id", "")
        if not re.fullmatch(r"fig_[a-z0-9_]+", fid or ""):
            rep.fail(f"figure_id must match fig_[a-z0-9_]+ and never contain 'Figure': {fid!r}", where)
        if fid in seen_ids:
            rep.fail(f"duplicate figure_id: {fid}", where)
        seen_ids.add(fid)
        if fig.get("plot_type") not in ("plot", "diagram"):
            rep.fail(f"plot_type must be plot|diagram: {fig.get('plot_type')!r}", where)
        if fig.get("data_source") not in ("idea.md", "experimental_log.md", "both"):
            rep.fail(f"data_source invalid: {fig.get('data_source')!r}", where)
        if fig.get("aspect_ratio") not in ASPECTS:
            rep.fail(f"aspect_ratio not in allowed set: {fig.get('aspect_ratio')!r}", where)
        if fig.get("plot_type") == "plot" and not re.search(
                r"(chart|plot|graph|heatmap|histogram|box|violin|scatter|line|bar)", fig.get("objective", ""), re.I):
            rep.warn("plot objective should name the chart type", where)
        if fig.get("status") == "blocked" and not fig.get("blocked_reason"):
            rep.fail("blocked figure needs blocked_reason", where)
    rep.metrics["figures_planned"] = len(data.get("plotting_plan", []))

    plan = data.get("intro_related_work_plan", {})
    if not isinstance(plan, dict):
        rep.fail("intro_related_work_plan must be an object")
        plan = {}
    intro = plan.get("introduction_strategy", {})
    if not isinstance(intro, dict):
        intro = {}
    directions = intro.get("search_directions", [])
    if not (3 <= len(directions) <= 5):
        rep.fail(f"introduction search_directions must have 3-5 items, got {len(directions)}")
    rw = plan.get("related_work_strategy", {})
    if not isinstance(rw, dict):
        rw = {}
    subs = rw.get("subsections", [])
    if not isinstance(subs, list):
        rep.fail("related_work subsections must be a list")
        subs = []
    if not (2 <= len(subs) <= 4):
        rep.fail(f"related_work subsections must be 2-4 methodology clusters, got {len(subs)}")
    for i, sub in enumerate(subs):
        if not isinstance(sub, dict):
            rep.fail("related_work subsection must be an object", f"related_work.subsections[{i}]")
            continue
        for field in ("subsection_title", "methodology_cluster", "sota_investigation_mission",
                      "limitation_hypothesis", "limitation_search_queries", "bridge"):
            if not sub.get(field):
                rep.fail(f"missing/empty {field}", f"related_work.subsections[{i}]")

    sections = data.get("section_plan", [])
    if not isinstance(sections, list):
        rep.fail("section_plan must be a list")
        sections = []
    for i, section in enumerate(sections):
        if not isinstance(section, dict):
            rep.fail("section_plan entry must be an object", f"section_plan[{i}]")
            continue
        where = f"section_plan[{i}] {section.get('section_title', '')}"
        if not section.get("content_points"):
            rep.fail("section has no content_points", where)
        subsections = section.get("subsections") or []
        if len(subsections) == 1:
            rep.fail("orphan subsection: X.1 exists without X.2; add a sibling or drop subsections", where)
        for point in section.get("content_points", []):
            if isinstance(point, str) and re.fullmatch(r"(describe|explain|discuss) (the )?(model|method|approach|results)\.?", point.strip(), re.I):
                rep.warn(f"content point too generic, bind it to a source: {point!r}", where)
    rep.metrics["sections"] = len(data.get("section_plan", []))


def hint_coverage(data: dict, materials_text: str, rep: Report) -> None:
    sections = [s for s in data.get("section_plan", []) if isinstance(s, dict)]
    hints_blob = " ".join(
        h for s in sections for h in (s.get("citation_hints") or []) if isinstance(h, str)
    ).lower()
    for s in sections:
        for sub in s.get("subsections") or []:
            if isinstance(sub, dict):
                hints_blob += " " + " ".join(
                    h for h in (sub.get("citation_hints") or []) if isinstance(h, str)).lower()
    entities = set()
    for pat in ENTITY_PATTERNS:
        for m in pat.findall(materials_text):
            token = m.strip().strip(".,;:")
            if token and len(token) > 1 and token.split()[0] not in ENTITY_STOPWORDS:
                entities.add(token)
    missing = [e for e in sorted(entities) if e.lower() not in hints_blob]
    rep.metrics["entities_found"] = sorted(entities)
    rep.metrics["entities_missing_hints"] = missing
    if missing:
        rep.fail(f"named entities without citation hints: {missing}")
    elif entities:
        rep.ok(f"citation hints cover all {len(entities)} named entities found in materials")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("outline")
    ap.add_argument("--materials", default="", help="Comma-separated idea/log paths for hint coverage")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    data = load_json(args.outline)
    rep = Report("validate_outline")
    if not isinstance(data, dict):
        rep.fail("outline.json must be a JSON object")
        return rep.emit(args.json)
    check_outline(data, rep)
    if args.materials:
        text = "\n".join(read_text(p.strip()) for p in args.materials.split(",") if p.strip())
        hint_coverage(data, text, rep)
    else:
        rep.warn("hint coverage not checked (pass --materials idea.md,experimental_log.md)")
    if rep.passed:
        rep.ok("outline structure valid")
    return rep.emit(args.json)


if __name__ == "__main__":
    raise SystemExit(main())
