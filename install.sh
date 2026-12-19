#!/usr/bin/env bash
# install.sh — sync opencode-team into ~/.config/opencode + ~/.local/bin on this machine.
# Default: symlinks (the repo is the live source of truth — edit here, it's live).
# --copy: plain copies (for hosts where symlinks are unwanted).
# Configs (ensemble.json / opencode.json) are machine-specific: this script
# only DIFFS them against config/ and never overwrites the live ones.
set -euo pipefail

REPO="$(cd "$(dirname "$0")" && pwd)"
OC="$HOME/.config/opencode"
BIN="$HOME/.local/bin"
MODE="${1:---link}"

place() { # place <src> <dst>
  local src="$1" dst="$2"
  mkdir -p "$(dirname "$dst")"
  if [ -e "$dst" ] && [ ! -L "$dst" ]; then
    mv "$dst" "$dst.bak.$(date +%Y%m%d%H%M%S)"
    echo "backed up existing: $dst"
  fi
  if [ "$MODE" = "--copy" ]; then
    rm -f "$dst"; cp -r "$src" "$dst"
  else
    ln -sfn "$(readlink -f "$src")" "$dst"
  fi
}

place "$REPO/skill/peer-review"       "$OC/skills/peer-review"
place "$REPO/command/team.md"         "$OC/command/team.md"
place "$REPO/command/team-review.md"  "$OC/command/team-review.md"
place "$REPO/command/team-sweep.md"   "$OC/command/team-sweep.md"
for a in reviewer strict-reviewer kimi-reviewer glm-tiebreaker; do
  place "$REPO/agents/$a.md" "$OC/agents/$a.md"
done
place "$REPO/scripts/gate.py"         "$BIN/oc-team-gate"
place "$REPO/scripts/oc_review.py"    "$BIN/oc-team-review"
chmod +x "$REPO/scripts/gate.py" "$REPO/scripts/oc_review.py" 2>/dev/null || true

echo "Synced skill + commands + agents + gate tools ($MODE)."
echo "Prerequisites: OpenCode v2 + @hueyexe/opencode-ensemble@0.23.0, provider auths, bubblewrap (bwrap) for the sandboxed lane."
echo "Config drift check (live vs repo config/):"
for f in ensemble.json opencode.json; do
  if [ ! -f "$OC/$f" ]; then
    echo "  MISSING live: $f"
  elif diff -q "$REPO/config/$f" "$OC/$f" >/dev/null 2>&1; then
    echo "  in sync: $f"
  else
    echo "  DIFFERS: $f — merge manually (configs are machine-specific)"
  fi
done
opencode reload >/dev/null 2>&1 && echo "opencode reloaded." || echo "run 'opencode reload' to pick up changes."
