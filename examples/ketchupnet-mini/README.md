# KetchupNet mini example

A complete miniature PaperOrchestra project used by the skill's tests.

- `raw_materials/` - idea and experimental log (ground truth: MAE 0.42 vs PLSR 0.55 on 20 samples; latency not measured).
- `outline.json` - a G1-valid outline.
- `literature_agent_output/citation_map.json` - two verified records. These are labeled example fixtures for validator demos (note the `example` DOIs and venues). In a real project every entry must be a real paper verified through the ladder in `references/citation-integrity.md`.
- `derived_claims.json` - the 0.13 and 23.6% improvements with formulas.
- `latex_writeup/paper.tex` - passes every gate.
- `latex_writeup/paper_bad.tex` - fails on purpose: invented DeepTaste citation, fake 12ms latency and 99.9% accuracy, `cleverref` typo, `figure*` closed with `\end{figure}`, missing figure file, unreferenced label, TODO placeholder, anonymity leaks.

Try it:

```bash
python ../../.github/skills/paper-orchestra/scripts/evaluate.py --project . --anonymous
python ../../.github/skills/paper-orchestra/scripts/check_numbers.py --tex latex_writeup/paper_bad.tex --log raw_materials/experimental_log.md
```
