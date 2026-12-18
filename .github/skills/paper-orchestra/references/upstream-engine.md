# Upstream engine (original PaperOrchestra CLI)

The skill is adapted from [google-research/paper-orchestra](https://github.com/google-research/paper-orchestra) (Apache-2.0, Song et al., arXiv:2604.05018). Copilot-native mode re-implements its pipeline with Copilot as the model. Engine mode runs the original Python code, which calls Gemini/OpenAI APIs directly.

## When to use engine mode

- The user explicitly asks to run PaperOrchestra itself.
- Batch generation over many papers (the upstream `run_batch_writeup` path).
- Reproducing upstream behavior for comparison.

Otherwise stay Copilot-native: no keys, no cost, full gate visibility.

## Setup (upstream README, verified against the repo)

```bash
conda create -n paper_orchestra python=3.11
conda activate paper_orchestra
pip install -r requirements.txt
```

`.env` in the repo root (keys only as needed for the chosen models):

```
SEMANTIC_SCHOLAR_API_KEY=
OPENAI_API_KEY=
VERTEX_AI_PROJECT=
VERTEX_AI_LOCATION=
GEMINI_API_KEY=
```

Never print, commit, or paste key values. `scripts/secret_scan.py` checks files before sharing; `preflight.py --engine` reports key presence by name only.

## Run

```bash
python paper_writing_cli.py \
  --raw_materials_dir /path/to/raw_materials \
  --latex_template_dir templates/cvpr2025 \
  --output_dir /path/to/output \
  --use_plotting true \
  --writer_model_name <model> \
  --reflection_model_name <model> \
  --research_cutoff YYYY-MM
```

Key arguments: `--raw_materials_dir` and `--latex_template_dir` required; `--idea_filename` default `idea_sparse.md`; `--experimental_log_filename` default `experimental_log.md`; `--use_plotting` default false; `--plotting_model_name`, `--image_model_name`, `--plotting_max_critic_rounds` (default 3).

## Engine-mode discipline

1. Run `preflight.py --engine` first: Python 3.11 env, requirements importable, template contains `template.tex` + `guidelines.md`, raw materials contain idea + log, figures present when plotting is off.
2. Set `--research_cutoff` explicitly to the user's cutoff (default is the current month; upstream internals still carry a 2024-11 default in places, so never rely on defaults).
3. Set model names explicitly; upstream defaults (`gemini-3.1-pro-preview` etc.) change over time and may not match the user's access.
4. The engine retries a failed paper up to 3 times internally. Do not wrap it in another retry loop; read its traceback, fix the input cause, rerun once.
5. After the engine finishes, run this skill's G4/G5 validators on its output (`evaluate.py`). Engine output is a draft until the gates pass: upstream prompts share this skill's iron rules (no-leakage prompt, citation-map-only citing, exact log numbers), but only the validators prove compliance.
6. Record the run as a learning episode with engine mode noted.

## Known upstream quirks

- Literature search uses Gemini Google Search grounding plus Semantic Scholar enrichment (fuzzy title match > 70). Treat its `citation_map.json` as candidates until this skill's verification ladder confirms each entry.
- The plotting path generates images through a vision model (PaperBanana-style few-shot + critic). Results plots from generated images must still be checked against log numbers; prefer code-generated plots for measured data.
- The Streamlit frontend (`frontend/app.py`) is a demo UI, not part of the writing pipeline. Ignore it in engine runs.
- The dataset used in the upstream paper is not in the repo; do not promise benchmark reproduction.

## Citation for the upstream work

```bibtex
@article{song2026paperorchestra,
  title={PaperOrchestra: A Multi-Agent Framework for Automated AI Research Paper Writing},
  author={Song, Yiwen and Song, Yale and Pfister, Tomas and Yoon, Jinsung},
  journal={arXiv preprint arXiv:2604.05018},
  year={2026}
}
```
