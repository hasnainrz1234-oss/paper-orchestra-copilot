---
applyTo: '**/*.tex'
description: 'LaTeX paper conventions: cleveref spelling, figure paths, float placement, booktabs tables.'
---

# LaTeX paper conventions

- Never change `\usepackage[capitalize]{cleveref}` to `cleverref`; no such package exists.
- `\begin{figure*}` closes with `\end{figure*}` (same for `table*`). Keep environment pairs exact.
- `\includegraphics` uses the exact filename with extension and the `figures/` prefix. Width relative to `\linewidth`; never set both width and height.
- Every figure and table is referenced in text, placed near/before first reference, and never after the Conclusion (appendix excepted). Do not write "Figure N" inside caption text.
- Tables use booktabs (`\toprule`, `\midrule`, `\bottomrule`), exact values from the experimental log, uncertainty and sample sizes when reported.
- Preserve the venue template's preamble and packages. Add a package only when necessary and note it in the worklog.
- Appendix goes after References on a fresh page.
