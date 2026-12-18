# Troubleshooting deep-dive

## Intake problems

- **Idea/log filenames differ:** preflight accepts `idea.md`, `idea_sparse.md`, `idea_dense.md`, `experimental_log.md`, `experiment_log.md`, `results.md`. Pass explicit paths with `--idea` / `--log` when detection fails.
- **No template:** scaffold creates a minimal generic template. For a named venue, ask the user for the official template zip; never approximate a venue's style file from memory.
- **Figures without info.json:** scaffold generates `figures/info.json` stubs from filenames; captions must be filled from the user's words or the image content, then confirmed in the delivery report.

## Outline problems

- **Validation: orphan subsection:** add the missing sibling or remove subsection numbering for that section.
- **Validation: hint coverage:** the materials name an entity (dataset/metric/model) with no citation hint. Add a hint in the canonical format; do not delete the entity from the plan to pass.
- **Plotting plan wants unsupported data:** mark the item blocked with the missing data named; keep writing the sections that do not depend on it.

## Citation problems

- **Candidate fails verification:** keep it in candidates with the failure reason; widen the search (alternate title forms, author + year, DOI prefix search) once; if still unverifiable, write around it and report the gap.
- **Key collision:** two papers generate the same BibTeX key. Disambiguate with a title word suffix (`Smith2020Sensory`, `Smith2020SensoryNet`), update map and bib together, re-run validation.
- **P0 uncited:** find its natural home (Method for built-upon work, Experiments for baselines/datasets/metrics). If it truly has no home, the outline was wrong: remove the P0 tag with a worklog note, or add the missing content point.

## Number problems

- **Percent vs fraction:** `42%` in tex vs `0.42` in log is untraced until a derived entry records the conversion. Add the derivation; do not relax the checker.
- **Rounded mismatch:** tex `0.4` vs log `0.42` fails. Use the log's precision everywhere or record a rounding derivation and apply it consistently.
- **Table vs text disagreement:** the log wins. Fix the wrong surface, then re-run check_numbers on the whole tex.

## LaTeX problems

- **Undefined control sequence:** usually a missing package or a renamed macro. Check the template preamble first; add packages only when the venue allows and record the addition.
- **Float too large / overflow:** reduce width relative to `\linewidth`, switch to `figure*`/`table*`, or split the table. Never use `\resizebox` on text-heavy tables as a first resort; it destroys readability.
- **References not updating:** run the full cycle (pdflatex -> bibtex -> pdflatex -> pdflatex) or latexmk. `compile_check.py` does this in a temp copy.
- **Page count over limit:** follow the condensation order in venue-profiles.md. If still over, report the overage and the cuts you recommend; do not silently shrink fonts or margins, which venues treat as misconduct.

## Learning problems

- **Rule applied wrongly:** check scope match with `learn.py show`; record a correction episode (that creates the contradiction evidence), then distill.
- **LEARNED.md looks stale:** distill regenerates it from rules.json. Hand edits to LEARNED.md are overwritten; edit rules.json or preferences.json instead.
- **Store corrupted:** restore from `learning/snapshots/` with `learn.py rollback`. Episodes are append-only and are never rewritten by rollback.
- **Skill seems to ignore a rule:** confirm the rule is `active`, its scope matches, and no iron rule or current user instruction overrides it. The delivery report must name applied rules; if it did not, record that as a correction episode.

## Engine-mode problems

- **Import errors:** wrong environment. Recreate the `paper_orchestra` env with Python 3.11 and reinstall requirements; do not patch upstream imports.
- **Empty literature results:** Semantic Scholar key missing or rate-limited, or cutoff too early. Check key presence (name only) via preflight, widen queries, confirm cutoff.
- **Engine output fails G4:** expected occasionally. Fix through the normal gates; the engine is a drafter, the gates are the judge.
