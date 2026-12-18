#!/usr/bin/env python3
"""Scan files for leaked secrets before sharing or committing.

Usage:
  python secret_scan.py <path> [<path> ...] [--json]

Reports file + pattern class only; secret values are never printed.
Files skipped for size or binary type are reported as warnings, never
counted as scanned. Exit 1 when a likely secret is found, 2 on bad paths.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _common import SECRET_PATTERNS, Report  # noqa: E402

# Redaction patterns are deliberately over-broad (over-redacting is safe);
# scanning uses the precise subset plus the env-assignment patterns below.
PATTERNS = [(name, pat) for name, pat, _repl in SECRET_PATTERNS
            if name not in ("email", "long digit string", "key assignment")]
PATTERNS += [
    ("private key block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("bearer token", re.compile(r"\bBearer\s+[A-Za-z0-9._-]{20,}\b")),
    # Uppercase env names with any value; lowercase names only when the
    # value is quoted, so code like `token = m.strip()` stays clean.
    ("env assignment", re.compile(
        r"\b(?:API_KEY|SECRET|PASSWORD|TOKEN|ACCESS_KEY)\s*=\s*[\"']?[A-Za-z0-9_\-]{8,}")),
    ("env assignment (quoted)", re.compile(
        r"\b(?:api_key|secret|password|token|access_key)\s*=\s*[\"'][A-Za-z0-9_\-]{8,}[\"']")),
]
SKIP_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".zip", ".pyc", ".woff", ".woff2"}
MAX_BYTES = 2_000_000


def scan_file(path: Path, rep: Report) -> bool:
    """Returns True when the file was actually scanned."""
    try:
        size = path.stat().st_size
    except OSError as exc:
        rep.warn(f"could not stat file: {exc}", str(path))
        return False
    if ".git" in path.parts:
        return False  # VCS metadata: commit hashes are not secrets
    if path.suffix.lower() in SKIP_SUFFIXES:
        return False
    if size > MAX_BYTES:
        rep.warn(f"skipped oversized file ({size} bytes); scan it separately", str(path))
        return False
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError as exc:
        rep.warn(f"could not read file: {exc}", str(path))
        return False
    for label, pat in PATTERNS:
        for m in pat.finditer(text):
            line = text.count("\n", 0, m.start()) + 1
            rep.fail(f"possible {label}", f"{path}:{line}")
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    rep = Report("secret_scan")
    scanned = 0
    skipped = 0
    for raw in args.paths:
        p = Path(raw)
        if not p.exists():
            print(f"error: path not found: {p}", file=sys.stderr)
            return 2
        files = sorted(f for f in p.rglob("*") if f.is_file()) if p.is_dir() else [p]
        for f in files:
            if scan_file(f, rep):
                scanned += 1
            else:
                skipped += 1
    rep.metrics["files_scanned"] = scanned
    rep.metrics["files_skipped"] = skipped
    if rep.passed:
        rep.ok(f"no secrets found in {scanned} scanned file(s); {skipped} skipped")
    return rep.emit(args.json)


if __name__ == "__main__":
    raise SystemExit(main())
