# Refinement loop and reviewer rubric

Refinement is a scored loop, not open-ended polishing. It mirrors the upstream ContentRefinementAgent: compile, review, revise, re-review, keep the best version.

## Loop

1. Compile the draft (`compile_check.py`). A non-compiling draft is fixed for compilation before any content review.
2. Score it with the reviewer rubric below, writing the review to `peer_reviews/review_v<N>.json` with strengths, weaknesses, questions, and scores.
3. Revise against the review:
   - Address each weakness by editing the manuscript (clarify, restructure, contrast with prior art, justify design choices).
   - Integrate answers to reviewer questions into the text where a reader would look for them. Never write a separate rebuttal letter inside the manuscript.
   - Preserve listed strengths; touch them only for space or flow.
   - Ignore requests for experiments or data not in the log. Record them as gaps/future work candidates.
   - Verify every number and citation touched by the edit still passes G4.
4. Recompile and re-review. Accept the revision only if Overall does not drop and no gate regresses; otherwise revert to the previous version and try a narrower edit.
5. Stop after 3 rounds, or earlier when Overall stops improving. Report the score trajectory.

## Reviewer rubric (AgentReview-style)

Score each axis 1-10 with a one-line justification tied to manuscript evidence:

- **Originality:** Is the contribution genuinely new relative to the cited prior art?
- **Quality / Soundness:** Are methods and experiments technically correct and complete enough to support the claims?
- **Clarity:** Can a competent reader follow the argument without reconstructing missing steps?
- **Significance / Contribution:** Would the field care if this is true?
- **Presentation:** Structure, figures, tables, typography, venue compliance.
- **Overall:** 10 = top 2%, fight to accept; 8 = top 10%, accept with minor gaps; 6 = sound but modest, borderline accept; 5 = major claims under-supported, leaning reject; 3 = marginal; 1 = not ready.
- **Confidence:** How sure is the reviewer, given the materials?

Reviewer discipline: be knowledgeable, responsible, and benign. Criticize technical flaws directly; never invent flaws the manuscript does not have; every weakness names its location (section/figure/table). A review that praises everything is a failed review; re-run it with stricter instructions.

## Worklog format

One JSON object per round in `worklog.json`:

```json
{
  "round": 1,
  "score_before": 5,
  "score_after": 6,
  "addressed_weaknesses": ["Clarified novelty contrast in Intro (weakness 2)"],
  "integrated_answers": ["Added training cost (45 GPU-hours) to Implementation"],
  "actions_taken": ["Rewrote Section 3.2 for clarity"],
  "ignored_requests": ["Reviewer asked for a new baseline not in log; recorded as gap"],
  "gates_after": {"citations": "pass", "numbers": "pass", "latex": "pass"}
}
```

## Formatting pass (after content rounds)

Inspect the compiled PDF pages (or tex when no PDF) against the venue profile:

- Every figure and table: present, referenced, near/before first reference, before Conclusion, not overflowing margins. Prefer `width=1.0\linewidth`; never set both width and height.
- Table overflow fixes in order: `\small`/`\footnotesize`, abbreviate headers, `tabularx` with X columns. Correct any cell that disagrees with the log.
- Page limit: count main-text pages to the start of References. Condense per venue-profiles order of strategies.
- Typography: typos, orphan headings at column bottoms, blank float-only pages, caption placement per profile.
- Log formatting actions in the same worklog under `format_actions`.

## Anti-patterns

- Revising without a recorded review (unscored edits drift).
- Answering a reviewer question with a number not in the log.
- Deleting a limitation to raise the score. Limitations may be reframed precisely; they may not be hidden.
- Endless loops: 3 rounds maximum, then report remaining weaknesses honestly.
