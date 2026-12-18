#!/usr/bin/env python3
"""G4 number fidelity: every manuscript number traces to the log, a
verified derivation, or a cited paper's abstract.

Derived claims are actually evaluated: the formula must parse under an
AST whitelist, every input must trace to the log/idea pool (or another
verified derivation), and the computed value must round to the claimed
value. A formula string alone proves nothing.
Exit 0 pass, 1 gate fail, 2 usage error.
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import (EXIT_FAIL, EXIT_PASS, EXIT_USAGE, Report, extract_tex_numbers,
                     load_json, normalize_number, numbers_in_text, read_text)

# Small integers pass as trivial only when a numbering word directly
# precedes them ("Figure 2", "step 3"). "3 baselines" must trace.
NUMBERING_BEFORE_RE = re.compile(
    r"(figure|table|section|equation|step|round|part|appendix|chapter|page|fig\.|tab\.|eq\.)\s*$",
    re.I)
TRIVIAL = {"0", "1", "2", "3"}

ALLOWED_BINOPS = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow)
ALLOWED_UNARY = (ast.UAdd, ast.USub)


def eval_formula(formula: str, inputs: dict) -> tuple[float | None, str]:
    """Evaluate an arithmetic formula under an AST whitelist.
    Returns (value, error)."""
    try:
        tree = ast.parse(formula, mode="eval")
    except SyntaxError:
        return None, "formula does not parse as arithmetic"

    def walk(node):
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant):
            if isinstance(node.value, (int, float)):
                return float(node.value), [float(node.value)]
            raise ValueError("non-numeric constant")
        if isinstance(node, ast.Name):
            if node.id not in inputs:
                raise ValueError(f"unknown input '{node.id}'")
            return float(inputs[node.id]), []
        if isinstance(node, ast.BinOp) and isinstance(node.op, ALLOWED_BINOPS):
            lv, ll = walk(node.left)
            rv, rl = walk(node.right)
            if isinstance(node.op, ast.Add):
                return lv + rv, ll + rl
            if isinstance(node.op, ast.Sub):
                return lv - rv, ll + rl
            if isinstance(node.op, ast.Mult):
                return lv * rv, ll + rl
            if isinstance(node.op, ast.Div):
                if rv == 0:
                    raise ValueError("division by zero")
                return lv / rv, ll + rl
            return lv ** rv, ll + rl
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ALLOWED_UNARY):
            v, lits = walk(node.operand)
            return (-v if isinstance(node.op, ast.USub) else v), lits
        raise ValueError(f"disallowed formula element: {type(node).__name__}")

    try:
        value, literals = walk(tree)
    except (ValueError, TypeError, ZeroDivisionError) as exc:
        return None, str(exc)
    return (value, literals), ""


def decimals_of(token: str) -> int:
    t = token.rstrip("%").replace(",", "")
    if "e" in t or "E" in t:
        return 6
    return len(t.split(".")[1]) if "." in t else 0


def matches_claim(computed: float, claimed: float, token: str) -> bool:
    dec = decimals_of(token)
    if abs(round(computed, dec) - claimed) < 1e-9:
        return True
    tol = max(0.5 * 10 ** -dec, 0.001 * abs(claimed))
    return abs(computed - claimed) <= tol


def verify_derived(derived: list, pool: set) -> tuple[dict, list[str]]:
    """Verify derived claims. Returns ({(value,percent): claim}, errors)."""
    verified: dict[tuple[str, bool], dict] = {}
    errors: list[str] = []
    known_values = {v for v, _p in pool}
    for claim in derived:
        cid = claim.get("id", "?") if isinstance(claim, dict) else "?"
        if not isinstance(claim, dict) or "value" not in claim or "formula" not in claim:
            errors.append(f"derived claim '{cid}' lacks value/formula")
            continue
        inputs = claim.get("inputs") or {}
        if not isinstance(inputs, dict):
            errors.append(f"derived claim '{cid}': inputs must be an object")
            continue
        result, err = eval_formula(str(claim["formula"]), inputs)
        if result is None:
            errors.append(f"derived claim '{cid}': {err}")
            continue
        computed, literals = result
        is_pct = str(claim.get("unit", "")).strip() == "%"
        untraced_inputs = []
        for name, val in inputs.items():
            key, _ = normalize_number(str(val))
            if key not in known_values and key not in {v for v, _ in verified}:
                untraced_inputs.append(name)
        for lit in literals:
            key, _ = normalize_number(str(lit))
            if key not in known_values and not (is_pct and key == "100"):
                untraced_inputs.append(f"literal {lit}")
        if untraced_inputs:
            errors.append(f"derived claim '{cid}': inputs not traced to log: "
                          + ", ".join(sorted(set(untraced_inputs))))
            continue
        token = f"{claim['value']}{'%' if is_pct else ''}"
        if not matches_claim(computed, float(claim["value"]), token):
            errors.append(f"derived claim '{cid}': formula evaluates to {computed:.6g}, "
                          f"not the claimed {claim['value']}")
            continue
        key, pct = normalize_number(token)
        verified[(key, pct)] = claim
        known_values.add(key)
    return verified, errors


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tex", required=True)
    ap.add_argument("--log", required=True)
    ap.add_argument("--idea", default="")
    ap.add_argument("--derived", default="")
    ap.add_argument("--map", default="")
    ap.add_argument("--ledger-out", default="")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    rep = Report("check_numbers")
    tex = read_text(args.tex)
    pool = numbers_in_text(read_text(args.log))
    if args.idea:
        pool |= numbers_in_text(read_text(args.idea))

    derived_verified: dict = {}
    if args.derived:
        derived = load_json(args.derived, default=[])
        if not isinstance(derived, list):
            rep.fail("derived claims file must be a JSON list")
            derived = []
        derived_verified, errors = verify_derived(derived, pool)
        for err in errors:
            rep.fail(err)

    abstracts: dict[str, set] = {}
    if args.map:
        cmap = load_json(args.map, default={})
        if isinstance(cmap, dict):
            for key, entry in cmap.items():
                if isinstance(entry, dict) and entry.get("abstract"):
                    abstracts[key] = numbers_in_text(str(entry["abstract"]))

    ledger = []
    counts = {"traced": 0, "derived": 0, "attributed": 0, "untraced": 0}
    for item in extract_tex_numbers(tex):
        key = (item["value"], item["percent"])
        verdict, source = "untraced", ""
        if key in pool:
            verdict, source = "traced", "experimental log / idea"
        elif key in derived_verified:
            claim = derived_verified[key]
            verdict, source = "derived", f"derived_claims:{claim.get('id', '?')} formula verified"
        elif item["value"] in TRIVIAL and not item["percent"] and NUMBERING_BEFORE_RE.search(item["before"]):
            verdict, source = "traced", "trivial small integer after numbering word"
        else:
            for cite_key in item["cites_near"]:
                if key in abstracts.get(cite_key, set()):
                    verdict, source = "attributed", f"abstract of cited {cite_key}"
                    break
        counts[verdict] += 1
        ledger.append({"token": item["token"], "value": item["value"],
                       "percent": item["percent"], "verdict": verdict,
                       "source": source, "context": item["context"]})
        if verdict == "untraced":
            rep.fail(f"untraced number '{item['token']}'", item["context"][:110])

    rep.metrics = {**counts, "total_numbers": len(ledger)}
    if counts["untraced"] == 0 and not any(f["level"] == "fail" for f in rep.findings):
        rep.ok(f"all {len(ledger)} manuscript numbers traced "
               f"({counts['traced']} traced, {counts['derived']} derived, {counts['attributed']} attributed)")
    if args.ledger_out:
        out = Path(args.ledger_out)
        try:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(ledger, indent=2), encoding="utf-8")
        except OSError as exc:
            print(f"error: cannot write ledger: {exc}", file=sys.stderr)
            return EXIT_USAGE
    return rep.emit(args.json)


if __name__ == "__main__":
    raise SystemExit(main())
