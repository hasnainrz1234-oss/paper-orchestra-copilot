# Number fidelity and the claim ledger

Every number in the manuscript is a claim. This file defines how claims are traced.

## Sources of truth, in order

1. `experimental_log.md` and user data files (CSV/JSON in `raw_materials/`).
2. `idea.md` for design constants (e.g., chosen hyperparameters) - only when the log does not contradict it.
3. `derived_claims.json`: computed values with formula and inputs.
4. `citation_map.json` abstracts for numbers attributed to cited work (must be attributed in text: "Smith et al. report ...").

Anything else is untraced and fails G4.

## Derived claims

A derived number is legitimate when recorded:

```json
{
  "id": "mae_reduction_pct",
  "value": 23.6,
  "unit": "%",
  "formula": "(0.55 - 0.42) / 0.55 * 100",
  "inputs": {"plsr_mae": 0.55, "ketchupnet_mae": 0.42},
  "source": "experimental_log.md: Results table",
  "rounding": "1 decimal"
}
```

`check_numbers.py` accepts a manuscript number when it matches a source value (within stated rounding) or a verified derived entry. Derived entries are verified, not trusted: the formula is evaluated under an arithmetic whitelist, every input (and literal) must trace to the log/idea pool or another verified derivation, and the computed value must round to the claimed value. Attributed numbers require the sentence to actually cite the paper whose abstract contains the number. Show the formula in your delivery report for every derived claim a reader might question.

## What the checker does

`python scripts/check_numbers.py --tex latex_writeup/paper.tex --log raw_materials/experimental_log.md --derived derived_claims.json --json`

- Extracts numeric tokens with surrounding context from the tex (skipping citation years inside `\cite{}`, section numbers, and LaTeX lengths like `0.8\linewidth`).
- Normalizes variants: `1,000` = `1000`, `42%` = `0.42` only when the log uses percent form or a derivation records the conversion. The checker does not silently equate percent and fraction; that conversion is itself a derived claim.
- Emits a claim ledger: each number, verdict (`traced`, `derived`, `attributed`, `untraced`), source pointer.
- Exit 1 when any `untraced` number remains. Fix by tracing, deriving, attributing, or deleting the claim. Never fix by editing the log to match the manuscript.

## Writing rules

- Copy values exactly, including units and significant figures. Do not round 0.417 to 0.42 in one place and 0.4 in another.
- Every table cell is a claim. Build tables from the log mechanically; re-read the rendered table against the log before G4.
- Comparative language must match the arithmetic: "reduces MAE by 0.13" and "23.6% relative reduction" are different claims; pick the recorded one.
- Uncertainty is part of the number. If the log reports mean ± SD or a CI, the manuscript reports it too. Never strip error bars to make a result look cleaner.
- Negative and null results in the log stay visible. Omitting a failed ablation that the log records is a fidelity failure, not editing.
- Sample sizes, splits, and seeds are numbers too. "20 samples" in the abstract must equal the log's 20 everywhere.

## Missing-data protocol

When the manuscript needs a number the materials lack (latency, a baseline, an ablation):

1. Omit the claim from the manuscript.
2. Add a gap entry to the delivery report: claim wanted, why it matters, exact experiment/measurement that would supply it.
3. If the user supplies the number later, add it to the log first (with date and method), then write it into the manuscript. The log remains the single source of truth.
