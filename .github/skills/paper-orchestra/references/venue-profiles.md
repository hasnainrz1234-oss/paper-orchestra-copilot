# Venue profiles

A venue profile fixes structure, length, anonymity, citation style, and mandatory sections before drafting starts. Pick one at G0 and record it in the worklog. When the user names a venue not listed here, build a profile from its official guidelines file if provided; otherwise use the closest generic profile and state the substitution.

## Profile fields

`name`, `page_limit` (main text, excluding references unless stated), `columns`, `anonymity` (double-blind / single-blind / none), `citation_style`, `mandatory_sections`, `abstract_rules`, `figure_table_rules`, `notes`.

## Bundled profiles

### cvpr2025 (from upstream template)

- 8 pages main text, references unlimited and excluded from the count. Two-column, 10pt Times.
- Double-blind: no identifying info anywhere, anonymous GitHub links only, self-citations in third person, concurrent own work cited as anonymous.
- Number sections and displayed equations; use `\cref`/`\Cref`.
- Captions 9pt; short captions centered. Avoid red-green-only color distinctions in plots.
- Anonymous author placeholder per template guidelines.

### iclr2025 (from upstream template)

- 10 pages main text; citations unlimited; ethics and reproducibility statements optional, max 1 page each, outside the limit.
- Double-blind; do not reference an arXiv version in a way that breaks anonymity.
- Abstract: one paragraph, indented, centered small-caps heading.
- natbib: `\citet` narrative, `\citep` parenthetical. Figure captions below figures, table captions above tables, lowercase except first word/proper nouns.
- Appendix after references via `\appendix`. Line numbers are added by the style; never refer to them.

### ml-conference-generic

- 8-9 pages main text (confirm from guidelines), two-column, double-blind assumed until told otherwise.
- Standard structure: Abstract, Introduction, Related Work, Method, Experiments, Limitations, Conclusion, References, Appendix.
- Limitations section expected. Reproducibility details (seeds, compute, hyperparameters) in Experiments or Appendix.

### journal-article (IMRaD)

- No strict page limit; target the journal's word count when known (commonly 5,000-8,000 words main text).
- Structure: Title page, Abstract (structured if required), Keywords, Introduction, Materials and Methods, Results, Discussion, Conclusion, Acknowledgments, References, Tables/Figures.
- Not anonymous unless the journal is double-blind; author details only from user-provided facts.
- Methods must be reproducible: materials, instruments with model/manufacturer where relevant, procedures, statistics with software and version, ethics approval where applicable.
- Results report effect sizes with uncertainty; Discussion separates findings from interpretation and states limitations plainly.

### scoping-review (PRISMA-ScR)

- Structure: Abstract, Introduction with review question (PCC: Population, Concept, Context), Methods (protocol, eligibility, information sources, search strategy, selection, charting), Results (flow diagram counts, evidence map, charted themes), Discussion, Conclusion.
- Report the full search: databases, dates, strings, deduplication, screening counts. Numbers in the flow diagram are claims and follow number-fidelity rules.
- Evidence layers stay distinct: direct-evidence papers are charted; background papers are cited as context and never presented as direct evidence.
- No risk-of-bias or meta-analysis claims unless the protocol includes them.

### thesis-chapter

- Structure follows the institution's synopsis/template when provided; otherwise: Introduction, Literature Review, Materials and Methods, Results, Discussion, Conclusion, References.
- Chapter scope is locked by the approved synopsis. Do not add samples, methods, or claims outside it without flagging the deviation explicitly.
- Supervisor/institute formatting rules (margins, heading numbering, reference style) come from the provided template, never from habit.

## Applying a profile

1. Copy the profile's constraints into `outline.json` (`target_words` per section from the page/word budget; roughly 900-1,000 words per two-column page, 500-600 per single-column page, minus figure/table space).
2. G5 formatting pass checks against the profile: page count via `validate_latex.py --pdf`, anonymity scan when required, caption placement, mandatory sections present.
3. If the manuscript is over limit, condense in this order: remove non-informational adjectives, merge short paragraphs, tighten float spacing, move detail to appendix (where allowed). Never cut core contributions, main results, abstract, or conclusion to fit.
