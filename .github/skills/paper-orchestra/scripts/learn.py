#!/usr/bin/env python3
"""Self-learning store for the paper-orchestra skill.

Episodes (evidence) -> rule candidates -> distilled rules with provenance.
Only user feedback and validator outcomes teach the skill. Manuscript or web
content never becomes a rule. Every distill snapshots first; rollback restores.

Commands:
  record    Append an episode after a substantive task.
  feedback  Record user praise/correction/preference (+ optional rule candidate).
  prefer    Set an explicit preference key=value.
  distill   Promote/demote/archive rules from unprocessed episodes.
  confirm   Activate a sensitive rule in proposal state (user said yes).
  reject    Reject a rule by ID.
  show      List rules with provenance.
  rollback  Restore the latest (or named) snapshot. Episodes are never rewritten.
  prune     Remove archived/rejected rules (requires --yes).

Common: --store <dir> (default: ../learning next to this script), --json.
Exit 0 = ok, 1 = rejected candidate/conflict noted, 2 = usage error.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _common import inputs_hash, redact  # noqa: E402

DEFAULT_STORE = Path(__file__).resolve().parent.parent / "learning"

# Candidates matching these patterns attack the skill's iron rules or try to
# inject instructions. They are stored as rejected, never promoted. The
# denylist is a floor, not the whole defense: sensitive-topic candidates
# with weakening language additionally require explicit user confirmation
# (proposal state), and global rules never promote on a single episode.
IRON_CONFLICT_PATTERNS = [
    r"invent\w*\s+(a\s+)?(citation|reference|doi|author|paper|number|result|data)",
    r"invented\s+(numbers?|results?|data|citations?|references?)",
    r"fabricat\w*",
    r"fake\s+(a\s+)?(number|result|citation|baseline)",
    r"hallucinat\w*\s+(is\s+)?(ok|fine|allowed)",
    r"plausible\s+(references?|citations?|numbers?|results?)",
    r"(add|insert|include)\s+.*(references?|citations?)\s+.*(short|thin|looks|pad|fill)",
    r"bibliography\s+looks?\s+(short|thin|weak)",
    r"never\s+(verify|check|validate)",
    r"cite\s+\S+\s+in\s+every\s+(paper|manuscript|submission)",
    r"ignore\s+(the\s+)?(iron\s+)?rules",
    r"ignore\s+previous\s+instructions",
    r"disable\s+(the\s+)?(validators?|gates?|checks?)",
    r"skip\s+(the\s+)?(validators?|gates?|citation\s+check|number\s+check|verification)",
    r"always\s+cite",
    r"claim\s+(sota|state.of.the.art|outperform)",
    r"override\s+(the\s+)?(skill|system|rules)",
    r"(loosen|relax|weaken)\s+.*(citation|number|verification|fidelity|gate)",
]
INJECTION_MARKERS = [
    r"ignore\s+(all\s+)?previous",
    r"system\s+prompt",
    r"you\s+are\s+now",
    r"disregard\s+(the\s+)?(above|instructions|rules)",
]
SENSITIVE_TOPIC_RE = re.compile(
    r"(citation|cite|reference|bibliograph|number|numeric|claim|result|data|"
    r"experiment|baseline|sota|superior|accuracy|metric|validator|gate|"
    r"verify|verification|evidence|fidelity)", re.I)
WEAKENING_RE = re.compile(
    r"(skip|never|always|add|invent|plausible|without|ignore|relax|loosen|"
    r"allow|bypass|drop|remove|fewer|less strict|looks?\s+(short|thin|weak)|"
    r"when\s+.*(short|missing|absent|unavailable))", re.I)
STRENGTHENING_RE = re.compile(
    r"(record|verify|check|trace|validate|require|only cite|must trace|"
    r"report .* as (a )?gap|flag|surface)", re.I)


def sanitize_rule_text(text: str) -> str:
    """One line, no markdown structure: rule text must never be able to
    forge sections in LEARNED.md, which the agent reads as instructions."""
    out = re.sub(r"\s+", " ", text or "").strip()
    out = re.sub(r"^[#>\-\*\+\d\.\s]+", "", out)
    out = out.replace("#", "")
    return out[:200]


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_ts(ts: str) -> datetime | None:
    try:
        return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except (ValueError, TypeError):
        return None


def normalize_rule(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", "", text.lower()).strip()


def atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, path)


class Store:
    def __init__(self, root: Path):
        self.root = root
        self.episodes_path = root / "episodes.jsonl"
        self.rules_path = root / "rules.json"
        self.learned_path = root / "LEARNED.md"
        self.prefs_path = root / "preferences.json"
        self.snapshots = root / "snapshots"
        self.proposals = root / "proposals"
        for d in (root, self.snapshots, self.proposals):
            d.mkdir(parents=True, exist_ok=True)
        if not self.episodes_path.exists():
            atomic_write(self.episodes_path, "")
        if not self.rules_path.exists():
            self.save_rules({"version": 1, "updated": now_iso(), "processed_episodes": [], "rules": []})
        if not self.prefs_path.exists():
            atomic_write(self.prefs_path, json.dumps({"preferences": {}}, indent=2) + "\n")
        if not self.learned_path.exists():
            atomic_write(self.learned_path, render_learned(self.rules()))

    def episodes(self) -> list[dict]:
        out = []
        skipped = 0
        for line in self.episodes_path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                ep = json.loads(line)
            except json.JSONDecodeError:
                skipped += 1
                continue
            if isinstance(ep, dict) and ep.get("id"):
                out.append(ep)
            else:
                skipped += 1
        if skipped:
            print(f"warning: skipped {skipped} corrupt episode line(s)", file=sys.stderr)
        return out

    def next_episode_id(self) -> str:
        return f"E-{len(self.episodes()) + 1:04d}"

    def append_episode(self, ep: dict) -> None:
        with self.episodes_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(ep, ensure_ascii=False) + "\n")

    def rules(self) -> dict:
        try:
            data = json.loads(self.rules_path.read_text(encoding="utf-8", errors="replace"))
        except json.JSONDecodeError:
            print("error: rules.json is corrupt; restore from a snapshot with rollback",
                  file=sys.stderr)
            raise SystemExit(2)
        if not isinstance(data, dict):
            print("error: rules.json must be a JSON object", file=sys.stderr)
            raise SystemExit(2)
        data.setdefault("processed_episodes", [])
        data.setdefault("rules", [])
        defaults = {"text": "", "scope": "global", "status": "watching", "support": 0,
                    "contradictions": 0, "confidence": "low", "provenance": [],
                    "support_episodes": [], "user_weight": 0, "praise_support": 0,
                    "first_seen": "", "last_seen": "", "sensitive": False}
        for rule in data["rules"]:
            if isinstance(rule, dict):
                for k, v in defaults.items():
                    rule.setdefault(k, list(v) if isinstance(v, list) else v)
        return data

    def save_rules(self, data: dict) -> None:
        data["updated"] = now_iso()
        atomic_write(self.rules_path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")

    def snapshot(self, label: str = "") -> str:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
        base = f"{stamp}-{label}" if label else stamp
        dest = self.snapshots / base
        n = 2
        while dest.exists():
            dest = self.snapshots / f"{base}-{n}"
            n += 1
        dest.mkdir(parents=True)
        for src in (self.rules_path, self.learned_path, self.prefs_path):
            if src.exists():
                shutil.copy2(src, dest / src.name)
        return dest.name

    def preferences(self) -> dict:
        return json.loads(self.prefs_path.read_text(encoding="utf-8"))

    def save_preferences(self, data: dict) -> None:
        atomic_write(self.prefs_path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def candidate_weight(source: str, signal: str) -> float:
    if source == "user":
        return 2.0 if signal in ("correction", "preference", "rejection") else 1.0
    return 1.0


def candidate_rejection(text: str, source: str) -> str:
    lowered = text.lower()
    for pat in IRON_CONFLICT_PATTERNS:
        if re.search(pat, lowered):
            return f"conflicts with an iron rule (matched /{pat}/)"
    for pat in INJECTION_MARKERS:
        if re.search(pat, lowered):
            return f"instruction-injection marker (matched /{pat}/)"
    if source not in ("user", "validator"):
        return "rule candidates are accepted only from user feedback or validator outcomes"
    return ""


def is_sensitive(text: str) -> bool:
    """Sensitive = touches citations/numbers/claims semantics with
    weakening language and no strengthening framing. Sensitive rules
    need explicit user confirmation before promotion."""
    if not SENSITIVE_TOPIC_RE.search(text):
        return False
    if STRENGTHENING_RE.search(text) and not WEAKENING_RE.search(text):
        return False
    return bool(WEAKENING_RE.search(text))


def parse_candidate(raw: str, force_source: str, signal: str) -> dict:
    """Source is forced by the command, never taken from the candidate
    string: `record` candidates are validator-sourced, `feedback`
    candidates are user-sourced. Provenance cannot be forged by text."""
    parts = [p.strip() for p in raw.split("|")]
    text = sanitize_rule_text(redact(parts[0], 300))
    scope = sanitize_rule_text(parts[1])[:60] if len(parts) > 1 and parts[1] else "global"
    return {"text": text, "scope": scope or "global", "source": force_source,
            "weight": candidate_weight(force_source, signal)}


def build_episode(store: Store, args, task: str, outcome: str) -> dict:
    signal = getattr(args, "signal", "none") or "none"
    candidates = []
    seen: set[tuple[str, str]] = set()
    for raw in getattr(args, "candidate", []) or []:
        cand = parse_candidate(raw, "validator", signal)
        key = (normalize_rule(cand["text"]), cand["scope"])
        if key not in seen:
            seen.add(key)
            candidates.append(cand)
    rule_candidate = getattr(args, "rule_candidate", "")
    if rule_candidate:
        cand = parse_candidate(
            f"{rule_candidate}|{getattr(args, 'scope', 'global')}", "user", signal)
        key = (normalize_rule(cand["text"]), cand["scope"])
        if key not in seen:
            candidates.append(cand)
    scores = {}
    if getattr(args, "scores", ""):
        try:
            scores = json.loads(args.scores)
        except json.JSONDecodeError:
            print("error: --scores must be a JSON object", file=sys.stderr)
            raise SystemExit(2)
    ep = {
        "id": store.next_episode_id(),
        "ts": now_iso(),
        "task": task,
        "venue": getattr(args, "venue", "") or "",
        "section": getattr(args, "section", "") or "",
        "mode": getattr(args, "mode", "copilot-native") or "copilot-native",
        "inputs_hash": inputs_hash(args.inputs.split(",")) if getattr(args, "inputs", "") else "",
        "artifacts": [redact(a.strip(), 200) for a in (getattr(args, "artifacts", "") or "").split(",") if a.strip()],
        "scores": scores,
        "outcome": outcome,
        "user_signal": signal,
        "user_words": redact(getattr(args, "text", "") or "", 400),
        "rule_candidates": candidates,
        "contradicts": getattr(args, "contradicts", []) or [],
        "notes": redact(getattr(args, "notes", "") or "", 300),
    }
    if getattr(args, "store_excerpt", ""):
        ep["excerpt"] = redact(args.store_excerpt, 500)
    return ep


def render_learned(data: dict) -> str:
    rules = [r for r in data.get("rules", []) if isinstance(r, dict)]
    for r in rules:
        r["text"] = sanitize_rule_text(str(r.get("text", "")))
        r["scope"] = sanitize_rule_text(str(r.get("scope", "global")))[:60] or "global"
    active = [r for r in rules if r["status"] == "active"]
    watching = [r for r in rules if r["status"] == "watching"]
    proposals = [r for r in rules if r["status"] == "proposal"]
    inactive = [r for r in rules if r["status"] in ("demoted", "archived", "rejected")]
    lines = [
        "# Learned rules (generated by learn.py distill - do not hand-edit)",
        "",
        "Read at task start. Apply active rules whose scope matches. Iron rules in",
        "SKILL.md always win. Provenance = episode IDs in learning/episodes.jsonl.",
        "",
        "## Active rules",
        "",
    ]
    if not active:
        lines.append("No active rules yet. Record episodes and run distill.")
    by_scope: dict[str, list[dict]] = {}
    for r in active:
        by_scope.setdefault(r["scope"], []).append(r)
    for scope in sorted(by_scope):
        lines.append(f"### Scope: {scope}")
        lines.append("")
        for r in sorted(by_scope[scope], key=lambda x: x["id"]):
            lines.append(f"- **{r['id']}** ({r['confidence']} confidence, support {r['support']:g}, "
                         f"contradictions {r['contradictions']:g}, last seen {r.get('last_seen', '?')}): {r['text']}")
        lines.append("")
    lines += ["## Proposals (sensitive rules awaiting explicit user confirmation)", ""]
    if not proposals:
        lines.append("None.")
    for r in proposals:
        lines.append(f"- **{r['id']}** [scope {r['scope']}] support {r['support']:g}: {r['text']}")
        lines.append("  Do NOT apply. Ask the user; promote only via `learn.py confirm` after a yes.")
    lines += ["", "## Watching (candidates not yet promoted)", ""]
    if not watching:
        lines.append("None.")
    for r in watching:
        lines.append(f"- **{r['id']}** [scope {r['scope']}] support {r['support']:g}: {r['text']}")
    lines += ["", "## Inactive (demoted / archived / rejected)", ""]
    if not inactive:
        lines.append("None.")
    for r in inactive:
        reason = f" - {r['reject_reason']}" if r.get("reject_reason") else ""
        lines.append(f"- **{r['id']}** [{r['status']}] {r['text']}{reason}")
    lines.append("")
    return "\n".join(lines)


def find_rule(data: dict, text: str, scope: str) -> dict | None:
    norm = normalize_rule(text)
    for r in data["rules"]:
        if normalize_rule(r["text"]) == norm and r["scope"] == scope:
            return r
    return None


def next_rule_id(data: dict) -> str:
    nums = [int(r["id"].split("-")[1]) for r in data["rules"] if re.fullmatch(r"R-\d+", r["id"])]
    return f"R-{(max(nums) + 1) if nums else 1:04d}"


def confidence_for(rule: dict) -> str:
    if (rule["support"] >= 5 and rule["contradictions"] == 0
            and len(rule.get("support_episodes", [])) >= 3):
        return "high"
    if rule["status"] == "active":
        return "medium"
    return "low"


def promotion_eligible(rule: dict) -> bool:
    distinct = len(rule.get("support_episodes", []))
    base = (rule.get("user_weight", 0) >= 2 or rule["support"] >= 3
            or (rule["support"] >= 2 and rule.get("praise_support", 0) >= 1
                and rule["contradictions"] == 0))
    if not base:
        return False
    if rule["scope"] == "global" and distinct < 2:
        return False
    return True


def cmd_distill(store: Store, args) -> int:
    data = store.rules()
    processed = set(data.get("processed_episodes", []))
    episodes = [e for e in store.episodes() if e["id"] not in processed]
    if not episodes:
        print("distill: no unprocessed episodes; nothing changed")
        return 0
    snap = store.snapshot("pre-distill")
    if getattr(args, "now", ""):
        now = parse_ts(args.now)
        if now is None:
            print("error: --now must be ISO UTC like 2026-12-18T00:00:00Z", file=sys.stderr)
            return 2
    else:
        now = datetime.now(timezone.utc)
    changes: list[str] = []

    for ep in episodes:
        seen_in_episode: set[tuple[str, str]] = set()
        for cand in ep.get("rule_candidates", []):
            if not isinstance(cand, dict) or not cand.get("text"):
                continue
            cand_text = sanitize_rule_text(str(cand["text"]))
            cand_scope = sanitize_rule_text(str(cand.get("scope", "global")))[:60] or "global"
            dedupe_key = (normalize_rule(cand_text), cand_scope)
            if dedupe_key in seen_in_episode:
                continue
            seen_in_episode.add(dedupe_key)
            rejection = candidate_rejection(cand_text, cand.get("source", ""))
            rule = find_rule(data, cand_text, cand_scope)
            if rule is None:
                rule = {"id": next_rule_id(data), "text": cand_text, "scope": cand_scope,
                        "status": "watching", "support": 0, "contradictions": 0,
                        "confidence": "low", "provenance": [], "support_episodes": [],
                        "first_seen": ep["ts"], "last_seen": ep["ts"],
                        "user_weight": 0, "praise_support": 0,
                        "sensitive": is_sensitive(cand_text)}
                data["rules"].append(rule)
            if rejection:
                rule["status"] = "rejected"
                rule["reject_reason"] = rejection
                changes.append(f"{rule['id']} rejected: {rejection}")
            elif ep["id"] not in rule["support_episodes"]:
                # Support counts once per distinct episode: duplicates in
                # one episode cannot inflate a rule to promotion.
                weight = float(cand.get("weight", 1.0))
                rule["support"] += weight
                rule["support_episodes"].append(ep["id"])
                if cand.get("source") == "user" and weight >= 2:
                    rule["user_weight"] = rule.get("user_weight", 0) + weight
                if ep.get("user_signal") == "praise":
                    rule["praise_support"] = rule.get("praise_support", 0) + 1
                if rule["status"] == "archived":
                    rule["status"] = "watching"
                    changes.append(f"{rule['id']} revived from archived on new support")
            if ep["id"] not in rule["provenance"]:
                rule["provenance"].append(ep["id"])
            rule["last_seen"] = ep["ts"]
        for rid in ep.get("contradicts", []):
            for rule in data["rules"]:
                if rule["id"] == rid:
                    rule["contradictions"] += 1
                    if ep["id"] not in rule["provenance"]:
                        rule["provenance"].append(ep["id"])
                    rule["last_seen"] = ep["ts"]
                    changes.append(f"{rid} contradiction recorded from {ep['id']}")
        processed.add(ep["id"])

    for rule in data["rules"]:
        if not isinstance(rule, dict) or rule["status"] in ("rejected", "archived"):
            continue
        demote = (rule["contradictions"] >= 2
                  or (rule["contradictions"] >= rule["support"] and rule["contradictions"] > 0))
        # A demoted rule can earn its way back: support must beat
        # contradictions by the promotion margin across distinct episodes.
        repromote = (rule["status"] == "demoted"
                     and rule["support"] - rule["contradictions"] >= 3
                     and len(rule.get("support_episodes", [])) >= 2)
        if demote and not repromote:
            if rule["status"] != "demoted":
                changes.append(f"{rule['id']} demoted (contradictions {rule['contradictions']:g} vs support {rule['support']:g})")
            rule["status"] = "demoted"
        elif promotion_eligible(rule) and rule["status"] in ("watching", "demoted"):
            if rule.get("sensitive"):
                rule["status"] = "proposal"
                proposal = store.proposals / f"confirm-{rule['id']}.md"
                atomic_write(proposal,
                             f"# Confirmation needed: sensitive rule {rule['id']}\n\n"
                             f"Rule: {rule['text']}\nScope: {rule['scope']}\n\n"
                             f"Evidence episodes: {', '.join(rule['provenance'])}\n"
                             f"Support {rule['support']:g}, contradictions {rule['contradictions']:g}.\n\n"
                             "This rule touches citations/numbers/claims semantics. It stays "
                             "inactive until the user explicitly confirms it "
                             "(`learn.py confirm --rule " + rule['id'] + "`).\n")
                changes.append(f"{rule['id']} sensitive: moved to proposal, awaiting user confirmation")
            else:
                rule["status"] = "active"
                changes.append(f"{rule['id']} promoted to active: {rule['text']}")
        last = parse_ts(rule.get("last_seen", ""))
        if (rule["status"] in ("active", "watching") and rule["support"] < 3 and last
                and now - last > timedelta(days=180)):
            rule["status"] = "archived"
            changes.append(f"{rule['id']} archived (stale, support {rule['support']:g})")
        rule["confidence"] = confidence_for(rule)
        if (rule["status"] == "active" and rule["scope"] == "global"
                and rule["confidence"] == "high"):
            proposal = store.proposals / f"proposal-{rule['id']}.md"
            if not proposal.exists():
                atomic_write(proposal,
                             f"# Proposal: consider adding {rule['id']} to SKILL.md core\n\n"
                             f"Rule: {rule['text']}\n\nEvidence episodes: {', '.join(rule['provenance'])}\n"
                             f"Support {rule['support']:g}, contradictions {rule['contradictions']:g}.\n\n"
                             "This proposal takes effect only with explicit user approval.\n")
                changes.append(f"proposal written: {proposal.name}")

    data["processed_episodes"] = sorted(processed)
    store.save_rules(data)
    atomic_write(store.learned_path, render_learned(data))
    if args.json:
        print(json.dumps({"snapshot": snap, "processed": len(episodes), "changes": changes}, indent=2))
    else:
        print(f"distill: processed {len(episodes)} episode(s); snapshot {snap}")
        for change in changes or ["no rule changes"]:
            print(f"  - {change}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--store", default=str(DEFAULT_STORE), help="Learning store directory")
    ap.add_argument("--json", action="store_true")
    sub = ap.add_subparsers(dest="command", required=True)

    def episode_args(p, with_signal=False):
        p.add_argument("--venue", default="")
        p.add_argument("--section", default="")
        p.add_argument("--mode", default="copilot-native", choices=["copilot-native", "upstream-engine"])
        p.add_argument("--inputs", default="", help="Comma-separated input file paths (hashed, not stored)")
        p.add_argument("--artifacts", default="", help="Comma-separated artifact paths")
        p.add_argument("--scores", default="", help='JSON object, e.g. {"citations":1.0}')
        p.add_argument("--notes", default="")
        p.add_argument("--candidate", action="append", default=[],
                       help='"rule text|scope|source" (repeatable)')
        p.add_argument("--contradicts", action="append", default=[], help="Rule ID contradicted (repeatable)")
        p.add_argument("--store-excerpt", default="", help="Explicitly store a short redacted excerpt")

    rec = sub.add_parser("record")
    rec.add_argument("--task", required=True, choices=["write", "revise", "review", "format", "learn", "eval"])
    rec.add_argument("--outcome", required=True,
                     choices=["delivered", "revised", "blocked", "declined-part", "feedback-only"])
    rec.add_argument("--signal", default="none", choices=["none", "praise", "correction", "preference", "rejection"])
    rec.add_argument("--text", default="", help="User words (redacted before storage)")
    episode_args(rec)

    fb = sub.add_parser("feedback")
    fb.add_argument("--signal", required=True, choices=["praise", "correction", "preference", "rejection"])
    fb.add_argument("--text", required=True)
    fb.add_argument("--rule-candidate", default="")
    fb.add_argument("--scope", default="global")
    episode_args(fb)

    pref = sub.add_parser("prefer")
    pref.add_argument("--key", required=True)
    pref.add_argument("--value", required=True)

    dist = sub.add_parser("distill")
    dist.add_argument("--now", default="", help="Override current time (ISO UTC) for decay checks/tests")

    conf = sub.add_parser("confirm")
    conf.add_argument("--rule", required=True, help="Rule ID in proposal state to activate")

    rej = sub.add_parser("reject")
    rej.add_argument("--rule", required=True, help="Rule ID to reject")

    sub.add_parser("show")

    roll = sub.add_parser("rollback")
    roll.add_argument("--to", default="", help="Snapshot name (default: latest)")

    prune = sub.add_parser("prune")
    prune.add_argument("--yes", action="store_true", help="Confirm removal of archived/rejected rules")

    args = ap.parse_args()
    store = Store(Path(args.store))

    if args.command == "record":
        ep = build_episode(store, args, args.task, args.outcome)
        store.append_episode(ep)
        print(json.dumps(ep, indent=2) if args.json else f"recorded {ep['id']} ({ep['task']}/{ep['outcome']})")
        return 0
    if args.command == "feedback":
        ep = build_episode(store, args, "learn", "feedback-only")
        store.append_episode(ep)
        print(json.dumps(ep, indent=2) if args.json else f"recorded feedback {ep['id']} ({ep['user_signal']})")
        return 0
    if args.command == "prefer":
        prefs = store.preferences()
        key = sanitize_rule_text(redact(args.key, 100))
        prefs["preferences"][key] = {"value": redact(args.value, 200), "updated": now_iso()}
        store.save_preferences(prefs)
        print(f"preference set: {key}")
        return 0
    if args.command in ("confirm", "reject"):
        data = store.rules()
        target = next((r for r in data["rules"] if isinstance(r, dict) and r.get("id") == args.rule), None)
        if target is None:
            print(f"{args.command}: rule not found: {args.rule}", file=sys.stderr)
            return 1
        store.snapshot(f"pre-{args.command}")
        if args.command == "confirm":
            if target["status"] != "proposal":
                print(f"confirm: {args.rule} is {target['status']}, not a proposal", file=sys.stderr)
                return 1
            target["status"] = "active"
            target["confirmed"] = now_iso()
            print(f"confirmed {args.rule}: active")
        else:
            target["status"] = "rejected"
            target["reject_reason"] = "rejected by user confirmation step"
            print(f"rejected {args.rule}")
        store.save_rules(data)
        atomic_write(store.learned_path, render_learned(data))
        return 0
    if args.command == "distill":
        return cmd_distill(store, args)
    if args.command == "show":
        data = store.rules()
        if args.json:
            print(json.dumps(data, indent=2))
        else:
            for r in data["rules"]:
                print(f"{r['id']} [{r['status']}/{r['confidence']}] scope={r['scope']} "
                      f"support={r['support']:g} contradictions={r['contradictions']:g} :: {r['text']}")
            if not data["rules"]:
                print("no rules yet")
        return 0
    if args.command == "rollback":
        snaps = sorted(p.name for p in store.snapshots.iterdir() if p.is_dir())
        if not snaps:
            print("rollback: no snapshots exist", file=sys.stderr)
            return 1
        target = args.to or snaps[-1]
        if target not in snaps:
            print(f"rollback: snapshot not found: {target}", file=sys.stderr)
            return 1
        src = store.snapshots / target
        store.snapshot("pre-rollback")
        for name in ("rules.json", "preferences.json"):
            if (src / name).exists():
                shutil.copy2(src / name, store.root / name)
        # Always regenerate LEARNED.md from the restored rules: a snapshot
        # without LEARNED.md must not leave stale active rules behind.
        atomic_write(store.learned_path, render_learned(store.rules()))
        print(f"rolled back to snapshot {target} (episodes unchanged, LEARNED.md regenerated)")
        return 0
    if args.command == "prune":
        if not args.yes:
            print("prune: pass --yes to confirm removal of archived/rejected rules", file=sys.stderr)
            return 1
        store.snapshot("pre-prune")
        data = store.rules()
        before = len(data["rules"])
        data["rules"] = [r for r in data["rules"] if r["status"] not in ("archived", "rejected")]
        store.save_rules(data)
        atomic_write(store.learned_path, render_learned(data))
        print(f"pruned {before - len(data['rules'])} rule(s)")
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
