#!/bin/bash
# Install x_node_search into every agent that loads SKILL.md skills.
#
# Supported agents (detected by parent config directory):
#   Claude Code  ~/.claude/skills/x_node_search/SKILL.md
#   Codex        ~/.codex/skills/x_node_search/SKILL.md
#   Antigravity  ~/.gemini/config/skills/x_node_search/SKILL.md
#   pi           ~/.pi/agent/skills/x_node_search/SKILL.md
#
# Usage: ./install.sh [--force]
set -u
NAME="x_node_search"
SRC="$(cd "$(dirname "$0")" && pwd)"
FORCE="${1:-}"

PARENT_DIRS=(
  "$HOME/.claude"
  "$HOME/.codex"
  "$HOME/.gemini/config"
  "$HOME/.pi/agent"
)

if [ ! -f "$SRC/SKILL.md" ]; then
  echo "error: run this from inside the repo/skill directory (no SKILL.md at $SRC)" >&2
  exit 1
fi

for parent in "${PARENT_DIRS[@]}"; do
  if [ ! -d "$parent" ]; then
    echo "skip (no such config dir): $parent"
    continue
  fi
  base="$parent/skills"
  mkdir -p "$base"
  dest="$base/$NAME"
  if [ -e "$dest" ] && [ "$SRC" != "$dest" ]; then
    if [ "$FORCE" != "--force" ]; then
      echo "exists, use --force to overwrite: $dest"
      continue
    fi
    rm -rf "$dest"
  fi
  if [ "$SRC" = "$dest" ]; then
    echo "ok (already installed): $dest"
    continue
  fi
  mkdir -p "$dest"
  rsync -a \
    --exclude '.git' \
    --exclude 'runs' \
    --exclude 'output' \
    --exclude '__pycache__' \
    --exclude '*.pyc' \
    --exclude '.DS_Store' \
    "$SRC/" "$dest/"
  echo "installed: $dest"
done

for parent in "${PARENT_DIRS[@]}"; do
  f="$parent/skills/$NAME/SKILL.md"
  [ -f "$f" ] && echo "verified: $f"
done
