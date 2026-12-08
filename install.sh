#!/bin/bash
# Install x_node_search and ef-candidate-review into every coding agent that loads SKILL.md skills.
#
# Supported agents (detected by parent config directory):
#   Claude Code  ~/.claude/skills/
#   Codex        ~/.codex/skills/
#   Antigravity  ~/.gemini/config/skills/
#   pi           ~/.pi/agent/skills/
#
# Usage: ./install.sh [--force]
set -u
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

install_one() {
  local skill_name="$1"
  local src_dir="$2"
  shift 2
  local excludes=("$@")

  if [ ! -f "$src_dir/SKILL.md" ]; then
    echo "skip (missing SKILL.md): $src_dir"
    return 0
  fi

  for parent in "${PARENT_DIRS[@]}"; do
    if [ ! -d "$parent" ]; then
      echo "skip (no such config dir): $parent"
      continue
    fi
    local base="$parent/skills"
    mkdir -p "$base"
    local dest="$base/$skill_name"
    if [ -e "$dest" ] && [ "$src_dir" != "$dest" ]; then
      if [ "$FORCE" != "--force" ]; then
        echo "exists, use --force to overwrite: $dest"
        continue
      fi
      rm -rf "$dest"
    fi
    if [ "$src_dir" = "$dest" ]; then
      echo "ok (already installed): $dest"
      continue
    fi
    mkdir -p "$dest"
    rsync -a "${excludes[@]}" "$src_dir/" "$dest/"
    echo "installed: $dest"
  done
}

install_one "x_node_search" "$SRC" \
  --exclude '.git' \
  --exclude 'runs' \
  --exclude 'output' \
  --exclude 'results' \
  --exclude 'profiles' \
  --exclude 'docs/*.pdf' \
  --exclude '__pycache__' \
  --exclude '*.pyc' \
  --exclude '.DS_Store'

if [ -d "$SRC/decision_system/review" ]; then
  install_one "ef-candidate-review" "$SRC/decision_system/review" \
    --exclude '__pycache__' \
    --exclude '*.pyc' \
    --exclude '.DS_Store'
fi

for parent in "${PARENT_DIRS[@]}"; do
  for skill_name in "x_node_search" "ef-candidate-review"; do
    f="$parent/skills/$skill_name/SKILL.md"
    [ -f "$f" ] && echo "verified: $f"
  done
done
