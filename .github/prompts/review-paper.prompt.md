---
description: 'Peer-review a manuscript with the paper-orchestra rubric and fidelity gates'
argument-hint: '[manuscript file]'
---

Use the `paper-orchestra` skill in review mode.

1. Read `references/refinement-loop.md` and `references/quality-gates.md` in the skill.
2. Run the fidelity gates first: citations, numbers, LaTeX. List every failure with its location.
3. Score the manuscript on the reviewer rubric (Originality, Quality, Clarity, Significance, Presentation, Overall, Confidence), each score justified with quoted evidence.
4. Write strengths, weaknesses, and questions. Every weakness names its section, figure, or table.
5. Separate fixable presentation issues from evidence gaps (experiments or data the log does not contain). Never recommend inventing data.
6. Record the review as a learning episode.

Manuscript: ${input:manuscript:manuscript .tex or .pdf path}
