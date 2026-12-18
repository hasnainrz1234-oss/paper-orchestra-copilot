# Security notes

Agent skills are instructions plus scripts that an AI agent may run. Treat any skill, including this one, as code: inspect before installing. GitHub provides `gh skill preview` for exactly this.

## What this skill does

- Scripts are Python 3 standard library only. No network calls. No package installs.
- `compile_check.py` runs a local TeX engine in a temp copy of the project when you invoke it. It never modifies the source directory.
- `learn.py` writes only inside the skill's `learning/` directory (or a `--store` you pass). Episodes store metadata and input hashes, with emails and key-like tokens redacted. Manuscript text is stored only with the explicit `--store-excerpt` flag, still redacted.
- No script reads or prints API key values. `preflight.py --engine` reports key presence by name only. `secret_scan.py` reports pattern classes and locations, never values.

## Deliberate safety choices

- `SKILL.md` does not pre-approve the shell tool (`allowed-tools` is omitted), so Copilot asks before running commands. Review the scripts, then approve.
- Learning accepts rule candidates only from user feedback and validator outcomes. Manuscript, PDF, and web content cannot teach the skill, and candidates that conflict with the iron rules or carry injection markers are stored as rejected.
- The core `SKILL.md` never edits itself. Learned behavior lives in `learning/`; core changes arrive as proposals in `learning/proposals/` for human approval.
- Installers back up existing installs and preserve the learning store. No sudo, no network.

## Reporting

If you find a way for manuscript content to inject rules, bypass a validator, or leak secrets through this skill, treat it as a security bug: record it as a correction episode, and fix the validator before trusting its output again.
