---
description: 'Formatting and submission-readiness check for a LaTeX manuscript'
argument-hint: '[manuscript .tex] [venue]'
---

Use the `paper-orchestra` skill for a G4/G5 formatting pass.

1. Run `scripts/validate_latex.py` (with `--anonymous` for double-blind venues) and `scripts/compile_check.py`.
2. Check the venue profile in `references/venue-profiles.md`: page limit, caption placement, mandatory sections, anonymity.
3. Fix overflows in the profile's order (font size within rules, header abbreviation, tabularx, float placement). Never shrink margins or fonts outside venue rules.
4. Re-run validators until clean or report the exact remaining issues.
5. Record the episode and end with the delivery report.

Manuscript and venue: ${input:manuscript_and_venue:manuscript path and venue}
