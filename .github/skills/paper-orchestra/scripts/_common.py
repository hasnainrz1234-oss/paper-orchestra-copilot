"""Shared helpers for PaperOrchestra skill scripts. Standard library only."""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

EXIT_PASS, EXIT_FAIL, EXIT_USAGE = 0, 1, 2

# Windows consoles may default to cp1252; never crash on a Greek letter.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


class Report:
    """Collects pass/fail/warn findings and renders text or JSON."""

    def __init__(self, name: str):
        self.name = name
        self.findings: list[dict] = []
        self.metrics: dict = {}

    def add(self, level: str, message: str, where: str = "") -> None:
        self.findings.append({"level": level, "message": message, "where": where})

    def ok(self, message: str, where: str = "") -> None:
        self.add("pass", message, where)

    def fail(self, message: str, where: str = "") -> None:
        self.add("fail", message, where)

    def warn(self, message: str, where: str = "") -> None:
        self.add("warn", message, where)

    @property
    def passed(self) -> bool:
        return not any(f["level"] == "fail" for f in self.findings)

    def emit(self, as_json: bool) -> int:
        if as_json:
            print(json.dumps({
                "check": self.name,
                "status": "pass" if self.passed else "fail",
                "metrics": self.metrics,
                "findings": self.findings,
            }, indent=2))
        else:
            icon = {"pass": "PASS", "fail": "FAIL", "warn": "WARN"}
            for f in self.findings:
                where = f" [{f['where']}]" if f["where"] else ""
                print(f"{icon[f['level']]}: {f['message']}{where}")
            print(f"== {self.name}: {'PASS' if self.passed else 'FAIL'} "
                  f"({sum(1 for f in self.findings if f['level'] == 'fail')} failures, "
                  f"{sum(1 for f in self.findings if f['level'] == 'warn')} warnings)")
        return EXIT_PASS if self.passed else EXIT_FAIL


def _decode(raw: bytes) -> str:
    for enc in ("utf-8-sig", "utf-16"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def load_json(path: str | Path, default=None):
    p = Path(path)
    if not p.exists():
        if default is not None:
            return default
        print(f"error: file not found: {p}", file=sys.stderr)
        raise SystemExit(EXIT_USAGE)
    try:
        return json.loads(_decode(p.read_bytes()))
    except json.JSONDecodeError as exc:
        print(f"error: invalid JSON in {p}: {exc}", file=sys.stderr)
        raise SystemExit(EXIT_USAGE)
    except OSError as exc:
        print(f"error: cannot read {p}: {exc}", file=sys.stderr)
        raise SystemExit(EXIT_USAGE)


def read_text(path: str | Path) -> str:
    p = Path(path)
    if not p.exists():
        print(f"error: file not found: {p}", file=sys.stderr)
        raise SystemExit(EXIT_USAGE)
    try:
        return _decode(p.read_bytes())
    except OSError as exc:
        print(f"error: cannot read {p}: {exc}", file=sys.stderr)
        raise SystemExit(EXIT_USAGE)


def inputs_hash(paths: list[str]) -> str:
    """Provenance hash: path + size + first-block content hash per file."""
    h = hashlib.sha256()
    for raw in sorted(paths):
        p = Path(raw)
        if p.exists() and p.is_file():
            with p.open("rb") as fh:
                block = hashlib.sha256(fh.read(4096)).hexdigest()[:16]
            h.update(f"{raw}:{p.stat().st_size}:{block}\n".encode("utf-8"))
        else:
            h.update(f"{raw}:missing\n".encode("utf-8"))
    return h.hexdigest()


# Citation commands across natbib and biblatex. Repeated optional bracket
# groups cover \citep[see][p. 5]{key}. \citestyle etc. are excluded because
# their argument is a style name, not keys.
CITE_CMD_RE = re.compile(
    r"\\(?P<cmd>[a-zA-Z]*cite[a-zA-Z]*|nocite)\*?\s*(?P<opts>(?:\[[^\]]*\]\s*){0,3})\{(?P<keys>[^}]*)\}")
CITE_EXCLUDED = {"citestyle", "citealias", "citetitle", "citeyear", "citeauthor"}
BIBKEY_RE = re.compile(r"@\w+\s*\{\s*([^,\s]+)\s*,")


def extract_cite_keys(tex: str) -> list[str]:
    keys: list[str] = []
    for m in CITE_CMD_RE.finditer(tex):
        if m.group("cmd").lower() in CITE_EXCLUDED:
            continue
        for key in m.group("keys").split(","):
            key = key.strip()
            if key and key != "*":
                keys.append(key)
    return keys


def count_cite_commands(tex: str) -> int:
    return sum(1 for m in CITE_CMD_RE.finditer(tex)
               if m.group("cmd").lower() not in CITE_EXCLUDED)


def extract_bib_keys(bib: str) -> list[str]:
    return [k.strip() for k in BIBKEY_RE.findall(bib)]


# --- number handling -------------------------------------------------------

NUM_RE = re.compile(
    r"(?<![\w.])-?\d{1,3}(?:,\d{3})+(?:\.\d+)?(?:[eE][-+]?\d+)?%?"
    r"|(?<![\w.])-?(?:\d+\.\d+|\.\d+|\d+)(?:[eE][-+]?\d+)?%?")

DATE_RE = re.compile(
    r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}/\d{2,4}\b|\b\d{1,2}-\d{1,2}-\d{4}\b")


def normalize_number(token: str) -> tuple[str, bool]:
    """Return (canonical value string, is_percent)."""
    is_pct = token.endswith("%")
    t = token.rstrip("%").replace(",", "")
    try:
        val = float(t)
    except ValueError:
        return t, is_pct
    if val == int(val) and abs(val) < 1e15:
        return str(int(val)), is_pct
    return (f"{val:.10f}").rstrip("0").rstrip("."), is_pct


def numbers_in_text(text: str) -> set[tuple[str, bool]]:
    """Source-pool numbers. Dates are stripped so a run date cannot
    'trace' unrelated manuscript claims."""
    cleaned = DATE_RE.sub(" ", text)
    cleaned = re.sub(r"(?<=\d)--(?=\d)", " to ", cleaned)
    out = set()
    for tok in NUM_RE.findall(cleaned):
        out.add(normalize_number(tok))
    return out


def _clean_tex(tex: str) -> tuple[str, list[list[str]]]:
    """Blank LaTeX machinery. Cite commands become CITEn markers (digits
    stripped) so attribution checks can see which keys sit near a number."""
    cleaned = re.sub(r"(?<!\\)%.*", "", tex)
    cleaned = cleaned.replace(r"\%", "%")
    cleaned = re.sub(r"(?<=\d)--(?=\d)", " to ", cleaned)
    markers: list[list[str]] = []

    def _mark(m: re.Match) -> str:
        if m.group("cmd").lower() in CITE_EXCLUDED:
            return " "
        keys = [k.strip() for k in m.group("keys").split(",") if k.strip() and k.strip() != "*"]
        markers.append(keys)
        return f" CITE{len(markers) - 1} "

    cleaned = CITE_CMD_RE.sub(_mark, cleaned)
    cleaned = re.sub(r"\\(?:ref|eqref|cref|Cref|label|autoref)\s*(?:\[[^\]]*\])?\{[^}]*\}", " ", cleaned)
    cleaned = re.sub(r"\\(?:includegraphics|vspace|hspace|setlength|addtolength)\s*(?:\[[^\]]*\])?\{[^}]*\}", " ", cleaned)
    cleaned = re.sub(r"\\(?:section|subsection|subsubsection|paragraph)\*?\s*\{[^}]*\}", " ", cleaned)
    cleaned = re.sub(r"\\(?:begin|end)\{[^}]*\}", " ", cleaned)
    cleaned = re.sub(r"\\usepackage\s*(?:\[[^\]]*\])?\{[^}]*\}", " ", cleaned)
    cleaned = re.sub(r"\\documentclass\s*(?:\[[^\]]*\])?\{[^}]*\}", " ", cleaned)
    cleaned = re.sub(r"\d+(?:\.\d+)?\\(?:linewidth|textwidth|columnwidth)", " ", cleaned)
    return cleaned, markers


def extract_tex_numbers(tex: str) -> list[dict]:
    """Numeric tokens in manuscript prose, skipping LaTeX machinery.
    Each item carries cites_near: keys cited within +/-220 chars."""
    cleaned, markers = _clean_tex(tex)
    marker_positions = [(m.start(), markers[int(m.group(1))])
                        for m in re.finditer(r"CITE(\d+)", cleaned)]
    results = []
    for m in NUM_RE.finditer(cleaned):
        if m.group(0).isdigit() and cleaned[max(0, m.start() - 4):m.start()] == "CITE":
            continue
        start = max(0, m.start() - 60)
        context = cleaned[start:m.end() + 60].replace("\n", " ")
        before = cleaned[max(0, m.start() - 30):m.start()].replace("\n", " ")
        value, is_pct = normalize_number(m.group(0))
        near: list[str] = []
        for pos, keys in marker_positions:
            if abs(pos - m.start()) <= 220:
                near.extend(keys)
        results.append({"token": m.group(0), "value": value, "percent": is_pct,
                        "context": context.strip(), "before": before,
                        "pos": m.start(), "cites_near": near})
    return results


def strip_comments(tex: str) -> str:
    return re.sub(r"(?<!\\)%.*", "", tex)


# --- secrets: one pattern set for redaction and scanning -------------------

# (name, pattern, redaction replacement)
SECRET_PATTERNS: list[tuple[str, re.Pattern, str]] = [
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[email]"),
    ("openai key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{10,}\b"), "[secret]"),
    ("api key", re.compile(r"\b(?:pk|ghp|gho|xox[baprs])[-_][A-Za-z0-9]{8,}\b"), "[secret]"),
    ("github token", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{10,}\b"), "[secret]"),
    ("aws key", re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[secret]"),
    ("google key", re.compile(r"\bAIza[0-9A-Za-z_-]{10,}\b"), "[secret]"),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"), "[secret]"),
    ("url credentials", re.compile(r"(://[^/\s:@]+:)[^/\s@]+(@)"), r"\1[secret]\2"),
    ("password phrase", re.compile(r"\bpassword\s+(?:is|:|=)\s*\S+", re.I), "[secret]"),
    ("key assignment", re.compile(r"\b(?:api[_-]?key|token|secret)\s*[:=]\s*\S+", re.I), "[secret]"),
    ("long hex token", re.compile(r"\b[0-9a-fA-F]{32,}\b"), "[secret]"),
    ("long digit string", re.compile(r"\b\d{7,}\b"), "[number]"),
]


def redact(text: str, limit: int = 400) -> str:
    out = text or ""
    for _name, pat, repl in SECRET_PATTERNS:
        out = pat.sub(repl, out)
    return out[:limit]
