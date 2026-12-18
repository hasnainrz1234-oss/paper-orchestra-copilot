---
description: 'Write a research paper from raw materials with the paper-orchestra skill (gated pipeline)'
argument-hint: '[venue] [raw materials folder]'
---

Use the `paper-orchestra` skill to write this paper end to end.

1. Read the skill's `SKILL.md`, then `learning/LEARNED.md` for active rules.
2. Run G0 intake on the project (scaffold if needed) and report missing inputs.
3. Produce and validate `outline.json` (G1), then build the verified citation map and draft Introduction + Related Work (G2).
4. Draft the remaining sections (G3), run fidelity gates (G4), refine with the reviewer loop and formatting pass (G5).
5. Record the learning episode and distill (G6). End with the delivery report: artifacts, gates, evidence, gaps, learned.

Venue and materials: ${input:venue_and_materials:venue profile and raw materials folder}
