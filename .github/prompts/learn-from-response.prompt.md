---
description: 'Teach the paper-orchestra skill from feedback on a response'
argument-hint: '[what was wrong or right]'
---

Use the `paper-orchestra` skill's self-learning protocol (`references/self-learning.md`).

1. Record my feedback with `scripts/learn.py feedback`, including a one-sentence imperative rule candidate and its scope (global, venue:<name>, task:<name>, or section:<name>).
2. If my feedback contradicts an existing rule, record the contradiction against that rule ID (check with `learn.py show`).
3. Run `learn.py distill`.
4. Report: the episode ID, what changed (promoted, demoted, watching, rejected and why), and the active rules that will apply next time.

My feedback: ${input:feedback:what was wrong or right, and the rule for next time}
