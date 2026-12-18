# Plotting and tables

Figures and tables carry the evidence. Treat every visual as a claim that must match the log.

## Plotting plan execution

For each `plotting_plan` item from the outline:

1. **Source check:** confirm the data exists in `experimental_log.md` or data files. If not, stop and record a gap; never synthesize data points for a results plot.
2. **Choose the form:** comparison across methods -> grouped bar or dot plot with uncertainty; trend over a variable -> line with markers; ablation sensitivity -> line/heatmap; distribution -> histogram/box/violin; architecture/workflow -> diagram. State the choice and why in the figure worklog.
3. **Generate with code** when numbers exist (matplotlib): save the plotting script next to the figure (`figures/<figure_id>.py`) so the figure is reproducible. Conceptual diagrams may be drawn with code (matplotlib patches, graphviz, TikZ) or generated as images when the host supports it; label generated schematics as schematic in the caption when they depict a proposed system rather than measured data.
4. **Critic rounds (max 3):** inspect the rendered figure against the data and the objective: correct values, axis labels with units, legend completeness, readable font sizes at column width, colorblind-safe palette (never red-vs-green only), no chartjunk, error bars where the log reports uncertainty.
5. **Caption last:** one to three sentences stating what is shown and the takeaway, without "Figure N" text. Record `file`, `caption`, `description`, and `data_source` in `figures/info.json`.

Provided figures (user-supplied) skip generation but not the critic check: verify the caption describes what the image actually shows, and flag any mismatch between image and log.

## Figure rules

- Use every figure in `figures/info.json`; reference each at least once in text; place near/before first reference and before the Conclusion.
- Exact filename with extension, `figures/` prefix, `width` relative to `\linewidth`. Wide figures use `figure*` in two-column venues and close with `\end{figure*}`.
- Do not merge multiple provided figures into one display figure.
- Axis text must remain legible at final size: design at column width (about 3.3in single, 6.9in double) rather than shrinking a large canvas.
- Alt-text discipline: the `description` field in `info.json` states the figure's content in words, which doubles as the accessibility text and as the section-writing agent's ground truth for describing it.

## Table rules

- booktabs only: `\toprule`, `\midrule`, `\bottomrule`. No vertical rules.
- Build from the log mechanically. Bold the best value per column only when the comparison protocol is identical; state the protocol in the caption when it is not obvious.
- Include uncertainty (SD/CI) and sample sizes when the log reports them. A table without n is incomplete.
- Header units in parentheses; consistent decimal places per column; missing values shown as `--` with a caption note, never as 0.
- Wide tables: `\small`, abbreviated headers, `tabularx`, or `table*`, in that order. Check the compiled page for overflow.
- Every table is referenced in text and its headline comparison is stated in words once, with the traced numbers.

## Figure/table gap protocol

When the outline wants a visual the data cannot support (missing ablation, unmeasured latency): keep the plan item, mark it `blocked` in the worklog with the exact data needed, and write the section without the visual claim. A missing figure with a recorded reason beats a fabricated one every time.
