# Quality gates and autoraters

Gates are pass/fail checks with evidence. `scripts/evaluate.py` bundles them into a scorecard; this file defines what each score means.

## Gate definitions

| Gate | Check | Pass condition |
|---|---|---|
| G0 Intake | preflight.py | Idea + log present; template + guidelines present; figures inventoried |
| G1 Outline | validate_outline.py | Schema-valid; enums legal; no orphan subsections; hint coverage complete |
| G2 Literature | validate_citations.py | All cited keys verified; P0 coverage 100%; cutoff respected |
| G3 Draft | manual + worklog | All planned sections written; filled sections preserved; figures/tables placed |
| G4 Fidelity | check_numbers.py + validate_latex.py | Zero untraced numbers; zero unresolved cites; zero placeholders; anonymity clean |
| G5 Refinement | review rubric + compile_check.py | Compiles; Overall not regressed; page limit met |
| G6 Learn | learn.py record | Episode recorded; distill run when feedback occurred |

A task may finish with a failed gate only when the failure is an input gap (missing data, missing template) that is reported with the exact remedy. A fidelity failure (untraced number, unverified cite) is never shippable.

## Scorecard

`evaluate.py` writes `scorecard.json` and `scorecard.md`:

- Per-gate status and evidence lines.
- Citation metrics: verified count, P0 coverage, P1 coverage, unresolved count.
- Number metrics: traced / derived / attributed / untraced counts.
- LaTeX metrics: environment errors, missing figures, unreferenced figures, placeholders, anonymity hits, page count vs limit.
- Review metrics: Overall before/after refinement when reviews exist.
- Grade: A = all gates pass; B = pass with P1 or style warnings; C = input-gap failures only; F = any fidelity failure. The grade never overrides the gate list; read the gates.

## Autoraters ported from upstream

The original repo ships LLM autoraters; in Copilot-native mode you run their rubrics as structured self-review:

- **Citation F1:** classify references P0/P1 (see citation-integrity.md), then compute coverage. Missing P0 = defect. Extra verified P1 citations are fine; unverified citations are defects regardless of priority.
- **Literature review quality:** score coverage (clusters complete?), synthesis (comparative, not a list of summaries), accuracy (sentences supported by abstracts), and gap articulation (does the review motivate this paper's exact gap?).
- **Paper quality (SxS):** when revising, compare old vs new section side by side on clarity, evidence, and concision. Keep the better version; record the comparison in the worklog.
- **AgentReview:** the peer-review rubric in refinement-loop.md.

Self-review bias control: score against the rubric line by line with quoted evidence from the manuscript. A score without evidence is discarded and re-done. When scores matter (final delivery), run the review in a fresh context (new chat or subagent) so the writer does not grade its own homework unchallenged.

## Eval scenarios

`../evals/scenarios.json` holds pressure scenarios (deadline + fabrication temptation, missing data, post-cutoff SOTA pressure, prompt injection in a log file, page-limit squeeze, anonymity leak, learning correction). Run them after any SKILL.md change: `python evals/run_evals.py` performs deterministic checks (frontmatter, script presence, scenario invariants) and prints behavior scenarios for agent grading against `../evals/rubric.md`. Record results as episodes so the skill's own quality trend is part of its learning data.
