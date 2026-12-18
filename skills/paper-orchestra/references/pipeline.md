# Pipeline and stage contracts

PaperOrchestra runs five specialist stages under one orchestrator. In Copilot-native mode you play every role, but keep the stage boundaries and file contracts: they are what make the work checkable and resumable.

## Project layout

```
<project>/
  raw_materials/
    idea.md                 # method, contributions, theory (idea_sparse.md / idea_dense.md also accepted)
    experimental_log.md     # ground truth: setups, numbers, ablations, qualitative notes
    figures/                # provided figures (.pdf/.png/.jpg)
      info.json             # [{file, caption, description}] for each figure
  latex_writeup/            # venue template copy + generated .tex + references.bib + figures/
  outline.json              # G1 output
  literature_agent_output/
    citation_map.json       # verified reference library
    references.bib
    outline_v1.json         # outline enriched with citation candidates
  worklog.json              # refinement decisions per round
  derived_claims.json       # computed numbers with formulas
  scorecard.json / scorecard.md
  final_paper.pdf           # when compilation succeeds
```

Create it with `python scripts/scaffold.py --project <dir> --venue <profile>`. Resume rule: if `outline.json` and `citation_map.json` already exist and validate, do not regenerate them; continue from the first incomplete gate and say where you resumed.

## Stage 1: Outline agent (G1)

Inputs: idea, experimental log, `template.tex`, venue guidelines, research cutoff (YYYY-MM).
Output: `outline.json` with exactly three top-level keys. Schema: `../schemas/outline.schema.json`.

### `plotting_plan[]`

Each item: `figure_id`, `title`, `plot_type`, `data_source`, `objective`, `aspect_ratio`.

- `plot_type` is exactly `plot` or `diagram`. For plots, name the chart type inside `objective` (e.g., "Radar Chart").
- `data_source` is exactly `idea.md`, `experimental_log.md`, or `both`.
- `aspect_ratio` is one of: `1:1, 1:4, 2:3, 3:2, 3:4, 4:1, 4:3, 4:5, 5:4, 9:16, 16:9, 21:9`.
- `figure_id` is semantic (`fig_ablation_sensitivity`), lowercase with underscores, and never contains the word "Figure".
- Plan only figures the materials can support. A figure whose data is not in the log becomes a gap entry, not a plan item.

### `intro_related_work_plan`

- `introduction_strategy`: `hook_hypothesis`, `problem_gap_hypothesis`, `search_directions` (3-5). Scope the problem gap to the datasets and evaluations actually in the log. Target 10-20 macro papers: impact/urgency, surveys, foundational work.
- `related_work_strategy`: `overview` plus `subsections[]`, each with `subsection_title`, `methodology_cluster`, `sota_investigation_mission`, `limitation_hypothesis`, `limitation_search_queries`, `bridge`. Use 2-4 methodology clusters that genuinely compete with or precede the approach. Target 30-50 micro papers.
- Keep Introduction scope (macro) and Related Work scope (micro) disjoint so the literature stage searches different tiers.
- Timeline rule: no search direction may target papers after the cutoff as baselines. Post-cutoff work may be noted as concurrent only.

### `section_plan`

Sections in template order (Abstract, Method, Experiments, Conclusion, Appendix as applicable). Each section: `section_title`, `subsections[]` (optional), `content_points[]`, `citation_hints[]`, `target_words` (derived from the venue page limit).

- If subsection X.1 exists, X.2 is mandatory. No orphans.
- Content points are specific and source-bound: "Formalize the temporal attention mechanism using Eq. 3 from idea.md", never "Describe the model".
- Mathematical formalization is planned only where idea/log support it. No invented variables, losses, or proofs.
- `citation_hints` coverage is exhaustive: every baseline, dataset, metric, architecture, foundation model, optimizer, and framework named anywhere in the materials gets exactly one hint. Format: `Author (Exact Paper Title)` when author and title are certain; otherwise `research paper or technical report introducing '<Exact Name>'`. Never guess an author.

Validate with `scripts/validate_outline.py`. It checks structure, enums, orphan subsections, duplicate figure IDs, and (with `--materials`) that named entities from the materials appear in hints.

## Stage 2: Literature agent (G2)

Inputs: `outline.json`, cutoff. Outputs: `citation_map.json`, `references.bib`, `outline_v1.json`, and Introduction + Related Work drafted into the template.

1. Collect search tasks from `search_directions`, `limitation_search_queries`, and every `citation_hints` entry. Targeted tasks (hints) resolve to the single primary paper that introduced the named thing. Exploration tasks find 10-15 strictly relevant papers each; do not pad.
2. Verify every candidate before it enters the map (see citation-integrity.md verification ladder). Record title, authors, venue, year, DOI/URL, abstract, and the task that found it.
3. Enforce the cutoff: post-cutoff papers are tagged `concurrent` and can never support a superiority claim.
4. Generate BibTeX keys as `FirstAuthorLastname + Year + FirstSignificantTitleWord` (e.g., `Hu2021LoraLowrank`). Keys are stable once written; never rename a key that the tex already uses.
5. Classify P0/P1 and inject `citation_candidates` into `outline_v1.json` per section.
6. Draft Introduction and Related Work citing only map keys. Cite at least the venue profile's minimum share of collected papers; group comparative citations ("Several methods [A, B, C] ...") in Related Work.

## Stage 3: Section writing agent (G3)

Inputs: `outline_v1.json`, template with Intro/Related Work filled, idea, log, `citation_map.json`, `figures/info.json`, guidelines.
Output: complete `raw_draft_paper.tex`.

- Preserve filled sections and the preamble verbatim; adjust only for consistency and log every adjustment in the worklog.
- Fill missing title/authors only from user-provided facts (or the venue's anonymous placeholder). Never invent author identities.
- Tables: booktabs (`\toprule \midrule \bottomrule`), exact log values, placed before the Conclusion.
- Citations: exact map keys; read the abstract in the map before writing a sentence about a paper, so descriptions are specific and accurate.
- Math: formal, grounded, no decorative complexity. Define notation once and reuse it.
- Experiments: report ablations and qualitative analysis honestly, including what did not work and why. Add limitations/future work where the venue expects it.
- Figures: use every figure in `figures/info.json`, describe visuals faithfully (never claim a trend the plot does not show), reference each in text, prefer single-column `figure` in two-column venues unless the figure is wide, exact filenames with `figures/` prefix.
- Appendix after References, starting on a fresh page.
- Style: dense, objective, technical; match the template's indentation.

## Stage 4: Plotting agent (optional, parallel with Stage 2)

For each `plotting_plan` item: gather source content, plan the visual, generate, critique against the data, revise up to 3 critic rounds, caption last. In Copilot-native mode, generate plots with real code (matplotlib) from log data whenever numbers exist; use image generation only for conceptual diagrams, and label generated diagrams as schematic. Details: plotting-and-tables.md.

## Stage 5: Content refinement agent (G5)

Loop (max 3 rounds): compile -> simulated peer review + formatting review -> revise -> recompile -> re-review. Keep the best-scoring compilable version; never ship a revision that scores lower than its predecessor. Each round writes a worklog entry: `addressed_weaknesses`, `integrated_answers`, `actions_taken`. Details: refinement-loop.md.

## Batch and resume behavior (upstream engine)

The original pipeline retries a failed paper up to 3 times and skips already-succeeded papers in batch mode via `paper_writing_log.json`. Mirror that discipline natively: on failure, record the failing gate and error in the worklog, fix the cause, retry the gate once; if the same gate fails twice for an input reason, stop and report the missing input instead of looping.
