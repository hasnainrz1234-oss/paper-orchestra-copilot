#!/usr/bin/env bash
# Install the paper-orchestra Copilot skill.
# Usage:
#   ./install.sh --scope personal            # ~/.copilot/skills/paper-orchestra
#   ./install.sh --scope project --target /path/to/repo
#   ./install.sh --scope project --target . --companions   # also agent/prompts/instructions
# Existing installs are backed up with a timestamp. No network, no sudo.
set -euo pipefail

SCOPE="personal"
TARGET=""
COMPANIONS=0
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC_SKILL="$SCRIPT_DIR/.github/skills/paper-orchestra"

while [ $# -gt 0 ]; do
  case "$1" in
    --scope) [ $# -ge 2 ] || { echo "error: --scope needs a value" >&2; exit 2; }; SCOPE="$2"; shift 2 ;;
    --target) [ $# -ge 2 ] || { echo "error: --target needs a value" >&2; exit 2; }; TARGET="$2"; shift 2 ;;
    --companions) COMPANIONS=1; shift ;;
    -h|--help) grep '^#' "$0" | head -n 8; exit 0 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done

canon() { # canonical absolute path without requiring existence
  local p="$1"
  if [ -d "$p" ]; then (cd "$p" && pwd -P); else echo "$p"; fi
}

if [ ! -f "$SRC_SKILL/SKILL.md" ]; then
  echo "error: skill source not found at $SRC_SKILL" >&2
  exit 1
fi

case "$SCOPE" in
  personal) DEST_PARENT="$HOME/.copilot/skills" ;;
  project)
    [ -n "$TARGET" ] || { echo "error: --target is required for project scope" >&2; exit 2; }
    DEST_PARENT="$TARGET/.github/skills" ;;
  *) echo "error: --scope must be personal or project" >&2; exit 2 ;;
esac

DEST="$DEST_PARENT/paper-orchestra"
mkdir -p "$DEST_PARENT"
# Refuse to install onto the source tree itself: moving DEST to a backup
# would destroy the very files being installed.
if [ "$(canon "$DEST")" = "$(canon "$SRC_SKILL")" ]; then
  echo "error: target resolves to the source skill directory; choose another --target" >&2
  exit 2
fi
PRESERVE_DIR=""
if [ -d "$DEST" ]; then
  BACKUP="$DEST.backup-$(date +%Y%m%d%H%M%S)"
  n=2
  while [ -e "$BACKUP" ]; do BACKUP="$DEST.backup-$(date +%Y%m%d%H%M%S)-$n"; n=$((n+1)); done
  # Preserve the learning store across reinstalls: it is the user's memory.
  if [ -d "$DEST/learning" ]; then
    PRESERVE_DIR="$(mktemp -d)"
    cp -a "$DEST/learning" "$PRESERVE_DIR/learning"
  fi
  mv "$DEST" "$BACKUP"
  echo "backed up existing install to $BACKUP"
fi
cp -a "$SRC_SKILL" "$DEST"
if [ -n "$PRESERVE_DIR" ] && [ -d "$PRESERVE_DIR/learning" ]; then
  rm -rf "$DEST/learning"
  mv "$PRESERVE_DIR/learning" "$DEST/learning"
  rmdir "$PRESERVE_DIR"
  echo "preserved your existing learning store"
fi

# Verify: directory name must match the SKILL.md name field, or Copilot
# silently refuses to load the skill. Tolerate CRLF line endings.
NAME_FIELD="$(grep -m1 '^name:' "$DEST/SKILL.md" | tr -d '\r' | sed 's/^name:[[:space:]]*//')"
if [ "$NAME_FIELD" != "paper-orchestra" ]; then
  echo "error: SKILL.md name ($NAME_FIELD) does not match directory (paper-orchestra)" >&2
  exit 1
fi

if [ "$COMPANIONS" = "1" ]; then
  if [ "$SCOPE" != "project" ]; then
    echo "note: companions (agent/prompts/instructions) install only at project scope; skipped"
  else
    for d in agents prompts instructions; do
      mkdir -p "$TARGET/.github/$d"
      # Back up any companion file that differs before overwriting it.
      for f in "$SCRIPT_DIR/.github/$d/"*; do
        dest_f="$TARGET/.github/$d/$(basename "$f")"
        if [ -f "$dest_f" ] && ! cmp -s "$f" "$dest_f"; then
          cp -a "$dest_f" "$dest_f.backup-$(date +%Y%m%d%H%M%S)"
          echo "backed up customized companion: $dest_f"
        fi
      done
      cp -a "$SCRIPT_DIR/.github/$d/." "$TARGET/.github/$d/"
    done
    if [ ! -f "$TARGET/.github/muse-instructions.md" ]; then
      cp "$SCRIPT_DIR/.github/muse-instructions.md" "$TARGET/.github/muse-instructions.md"
    else
      echo "note: kept existing .github/muse-instructions.md (merge manually if wanted)"
    fi
    echo "companions installed under $TARGET/.github/"
  fi
fi

echo "installed: $DEST"
echo "verify in Copilot: ask 'Use the paper-orchestra skill to scaffold a paper project' or invoke /paper-orchestra"
python3 "$DEST/evals/run_evals.py" || echo "warning: eval checks reported issues; inspect before use"
