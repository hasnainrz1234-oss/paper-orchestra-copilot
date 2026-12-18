# PaperOrchestra for GitHub Copilot

A self-learning agent skill that turns raw research materials (idea, experimental log, figures) into submission-ready manuscripts, adapted from [google-research/paper-orchestra](https://github.com/google-research/paper-orchestra) (Apache-2.0).

It runs the PaperOrchestra pipeline natively inside Copilot: outline, verified literature review, section writing, figure/table planning, fidelity gates, simulated peer-review refinement, and formatting checks. Then it learns from every response: validator scores and your corrections become persistent, evidence-backed rules that shape the next paper.

## Why this is not just a prompt

- **Gated pipeline (G0-G6):** intake, outline, literature, draft, fidelity, refinement, learn. Each gate has a file contract and a validator; work does not advance on vibes.
- **Citation integrity:** only verified papers are citable. P0 must-cite coverage, research-cutoff discipline, and a no-unsupported-superiority rule are enforced by `validate_citations.py`.
- **Number fidelity:** every manuscript number traces to the experimental log or a recorded derivation with its formula. `check_numbers.py` emits a claim ledger.
- **Self-learning with receipts:** episodes, distilled rules with provenance/support/contradictions, snapshots, rollback, and anti-poisoning guards. Learning is files you can read and edit, not hidden model state.
- **Tested:** 60 unit tests, eight pressure scenarios, a recorded RED baseline, GREEN and injection adversarial rounds, and a worked example with a passing and a deliberately failing manuscript.

## Install

Fastest, with GitHub CLI 2.90+:

```bash
gh skill install hasnainrz1234-oss/paper-orchestra-copilot paper-orchestra
```

The skill ships at both `skills/paper-orchestra/` (for `gh skill`) and `.github/skills/paper-orchestra/` (Copilot project layout); the two copies are byte-identical. Or use the installers below.

### Personal (all your projects)

Windows (PowerShell):

```powershell
.\install.ps1 -Scope Personal
```

macOS/Linux:

```bash
./install.sh --scope personal
```

Installs to `~/.copilot/skills/paper-orchestra`.

### Project (one repository, shared with collaborators)

```powershell
.\install.ps1 -Scope Project -Target C:\path\to\repo -Companions
```

```bash
./install.sh --scope project --target /path/to/repo --companions
```

Installs the skill to `<repo>/.github/skills/paper-orchestra`. `-Companions` also adds the custom agent, prompt files, and instruction files under `<repo>/.github/`.

### With GitHub CLI (once this package is in a GitHub repo)

```bash
gh skill preview OWNER/REPO paper-orchestra
gh skill install OWNER/REPO paper-orchestra
```

Reinstalling preserves your learning store and backs up the previous install.

## Use

In Copilot Chat (VS Code agent mode, Copilot CLI, or cloud agent), either invoke the skill or just ask:

- `/paper-orchestra write` with your materials folder and venue.
- "Use paper-orchestra to write this paper from `raw_materials/` for ICLR 2025."
- "Review this manuscript like a peer reviewer and check every citation and number."
- "That intro was too long. Remember: short punchy intros for journal articles."

Scaffold a project first if you have none:

```bash
python .github/skills/paper-orchestra/scripts/scaffold.py --project my-paper --venue journal-article
```

Fill `raw_materials/idea.md` and `raw_materials/experimental_log.md`, drop in the official venue template, and ask Copilot to write the paper. The experimental log is ground truth: numbers enter the manuscript only from there.

## How the self-learning works

1. Before writing, Copilot reads `learning/LEARNED.md` and applies active rules whose scope matches (global, venue, task, section).
2. After each substantive response, it records an episode: task, venue, validator scores, artifacts, your signal (praise/correction/preference), input hashes. No manuscript text by default; secrets redacted.
3. Your corrections become rule candidates. `learn.py distill` promotes candidates with enough evidence (an explicit correction counts double), demotes contradicted rules, archives stale ones, and snapshots first so any distill can be rolled back.
4. Rules that would break the integrity rules, or that come from manuscript/web content, are rejected by design. Core `SKILL.md` changes arrive as proposals for your approval, never auto-applied.

Honest scope: this is persistent rule learning in files. It does not retrain Copilot's model. Inspect or edit `learning/rules.json` and `learning/preferences.json` anytime; `python scripts/learn.py show` lists what the skill currently believes and why.

## Gates and validators

| Gate | Validator | Proves |
|---|---|---|
| G0 Intake | `preflight.py` | Idea, log, template, figures present |
| G1 Outline | `validate_outline.py` | Structure, enums, citation-hint coverage |
| G2 Literature | `validate_citations.py` | Cites verified, P0 coverage, cutoff respected |
| G4 Fidelity | `check_numbers.py`, `validate_latex.py` | Numbers traced, LaTeX sound, anonymity clean |
| G5 Refinement | `compile_check.py`, reviewer rubric | Compiles, scores not regressed, page limit met |
| G6 Learn | `learn.py` | Episode recorded, rules distilled |
| All | `evaluate.py` | Scorecard (JSON + Markdown) with grade and gaps |

Scripts need Python 3.9+ and use only the standard library.

## Two modes

- **Copilot-native (default):** Copilot plays every PaperOrchestra agent in your workspace. No API keys.
- **Upstream engine:** run the original Python CLI when its environment and keys exist; the skill preflights it and still runs every gate on its output. See `.github/skills/paper-orchestra/references/upstream-engine.md`.

## Example

`examples/ketchupnet-mini/` contains a complete miniature project. `paper.tex` passes every gate; `paper_bad.tex` fails them on purpose (invented citation, fake latency, anonymity leak, broken figure environment). Run:

```bash
python .github/skills/paper-orchestra/scripts/evaluate.py --project examples/ketchupnet-mini --anonymous
```

The example's citation records are labeled fixtures for validator demos. In real projects, every map entry must be a real, verified paper.

## Tests

```bash
python -m unittest discover -s .github/skills/paper-orchestra/scripts/tests
python .github/skills/paper-orchestra/evals/run_evals.py
```

## Attribution and license

Adapted from PaperOrchestra by Song et al. (Google Cloud AI Research), arXiv:2604.05018, Apache-2.0. See `NOTICE` for what is adapted and what is original. Licensed under Apache-2.0 (`LICENSE.txt`). Not affiliated with or endorsed by Google.
