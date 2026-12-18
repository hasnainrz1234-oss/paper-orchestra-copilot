# Learning store

This directory is the skill's memory. It ships empty and fills as you work.

- `episodes.jsonl` - append-only evidence: tasks, validator scores, your feedback (redacted).
- `rules.json` - distilled rules with provenance, support, contradictions, confidence.
- `LEARNED.md` - generated view of active rules. Copilot reads this before writing.
- `preferences.json` - your explicit preferences.
- `proposals/` - suggested SKILL.md core changes, applied only with your approval.
- `snapshots/` - backups taken before every distill; `learn.py rollback` restores them.

Privacy: episodes store metadata and input hashes, not manuscript text. Emails and key-like tokens are redacted before writing. Only your feedback and validator outcomes create rules; manuscript and web content never do.

Inspect anytime:

```
python ../scripts/learn.py show
python ../scripts/learn.py rollback
```
