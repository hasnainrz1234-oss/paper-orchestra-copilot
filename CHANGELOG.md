# Changelog

## 1.0.1 - 2026-12-18

Adversarial QA hardening round. Every fix has a regression test; suite now 60 tests.

- Citation gate covers biblatex and multi-bracket cite commands; zero extracted keys from present commands now fails instead of passing blind. String years coerced; unverified P0 entries fail.
- Derived numbers are verified, not asserted: formulas are evaluated under an AST whitelist, inputs must trace to the log, and the computed value must round to the claim. Attributed numbers require an actual citation to the paper whose abstract contains them.
- Learning anti-poisoning: provenance is forced by command (no forged user weight), support counts once per distinct episode, global rules need two episodes, sensitive citation/number/claims rules require explicit user confirmation (`confirm`/`reject` commands), paraphrased poison patterns rejected, rule text sanitized against LEARNED.md markdown injection, rollback regenerates LEARNED.md, demoted rules can re-promote, corrupt episode lines tolerated.
- Redaction covers modern secret formats (sk-proj, github_pat, AKIA, JWT, password phrases, long hex); one shared pattern set for redaction and scanning; scanner reports skipped files and ignores .git metadata.
- Number extraction: leading-dot decimals, scientific notation, ranges, date-stripped source pool, numbering-word adjacency for trivial integers.
- LaTeX: page-limit overruns fail; anonymity scan covers institution blocks, ORCID, grant acknowledgments; comments stripped before environment checks; all label prefixes checked.
- compile_check: latexmk runs with -norc and -no-shell-escape, rc files excluded from the build copy, missing bibtex tolerated.
- evaluate: template.tex excluded from manuscript discovery; grade C reserved for input gaps only; subprocess timeouts; clean errors.
- scaffold --force backs up differing files before overwriting. Installers refuse self-target installs, preserve the learning store via temp dirs, back up customized companions, tolerate CRLF.

## 1.0.0 - 2026-12-18

First release.

- Copilot-native PaperOrchestra pipeline: G0-G6 gates (intake, outline, literature, draft, fidelity, refinement, learn) with file contracts mirroring the upstream agents.
- Deterministic validators (stdlib Python): preflight, scaffold, outline, citations (P0/P1 + cutoff), number fidelity with claim ledger, LaTeX (environments, figures, placeholders, anonymity, page count), compile check, scorecard evaluation, secret scan.
- Self-learning loop: episode capture from responses, feedback-driven rule candidates, distillation with promotion/demotion/decay thresholds, provenance, snapshots and rollback, anti-poisoning guards, SKILL.md change proposals.
- Venue profiles: CVPR 2025, ICLR 2025, generic ML conference, journal article (IMRaD), scoping review (PRISMA-ScR), thesis chapter.
- Copilot companions: custom agent, four prompt files, two instruction files, thin muse-instructions pointer.
- Evals: RED baseline record, eight pressure scenarios, grading rubric, deterministic checker. 24 unit tests.
- Installers for Windows (PowerShell) and POSIX shells, personal and project scope, with learning-store preservation.
- Worked example (`examples/ketchupnet-mini`) with a passing manuscript and a deliberately failing one that demonstrates every gate.

## 1.0.2 (2026-12-18)

- Skill now also lives at `skills/paper-orchestra/` so plain `gh skill install` discovers it without `--allow-hidden-dirs`. Both locations are kept byte-identical.
- Tests pass in standalone installs: example-project tests skip cleanly when the worked example is not bundled, and outline edge cases use the bundled fixture.
