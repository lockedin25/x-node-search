#!/bin/bash
# Supervisor for a long pull. X rate-limits the Following endpoint hard, and the
# python client can die on an unhandled 429 even with retries. This restarts it,
# resuming from the checkpointed cursor each time.
#
# Usage: ./run_pull.sh <handle> <out.jsonl> [delay] [max_attempts] [target_count]
set -u
HANDLE="${1:?handle required}"
HANDLE="${HANDLE#@}"
OUT="${2:?out path required}"
DELAY="${3:-2.5}"
MAX_ATTEMPTS="${4:-40}"
TARGET="${5:-0}"

HERE="$(cd "$(dirname "$0")" && pwd)"
LOG="${OUT}.log"

resolve_python() {
  if [ -n "${XNS_PYTHON:-}" ] && [ -x "${XNS_PYTHON}" ]; then
    printf '%s\n' "$XNS_PYTHON"
    return 0
  fi

  local twitter_bin shebang cand
  twitter_bin="$(command -v twitter 2>/dev/null || true)"
  if [ -n "$twitter_bin" ] && [ -r "$twitter_bin" ]; then
    IFS= read -r shebang < "$twitter_bin" || true
    case "$shebang" in
      "#!"*)
        cand="${shebang#\#!}"
        cand="${cand#"${cand%%[![:space:]]*}"}"
        case "$cand" in
          "/usr/bin/env "*|"env "*)
            cand="${cand#env }"
            cand="${cand#/usr/bin/env }"
            cand="${cand%% *}"
            cand="$(command -v "$cand" 2>/dev/null || true)"
            ;;
          *)
            cand="${cand%% *}"
            ;;
        esac
        if [ -n "$cand" ] && [ -x "$cand" ] && "$cand" -c "import twitter_cli" >/dev/null 2>&1; then
          printf '%s\n' "$cand"
          return 0
        fi
        ;;
    esac
  fi

  for cand in \
    "$HOME/.local/pipx/venvs/twitter-cli/bin/python" \
    "$HOME/.local/share/uv/tools/twitter-cli/bin/python"; do
    if [ -x "$cand" ] && "$cand" -c "import twitter_cli" >/dev/null 2>&1; then
      printf '%s\n' "$cand"
      return 0
    fi
  done

  if command -v python3 >/dev/null 2>&1 && python3 -c "import twitter_cli" >/dev/null 2>&1; then
    command -v python3
    return 0
  fi

  return 1
}

if ! PY="$(resolve_python)"; then
  cat >&2 <<'EOF'
error: could not locate a Python interpreter with twitter-cli installed.
Install twitter-cli and authenticate first:
  pipx install twitter-cli   # or: uv tool install twitter-cli
  twitter status
Or point XNS_PYTHON to your virtualenv's python binary.
EOF
  exit 1
fi

mkdir -p "$(dirname "$OUT")"
echo "starting pull for @$HANDLE -> $OUT (log: $LOG)"

for i in $(seq 1 "$MAX_ATTEMPTS"); do
  COUNT=$(wc -l < "$OUT" 2>/dev/null | tr -d ' ' || echo 0)
  [ -z "$COUNT" ] && COUNT=0
  if [ "$TARGET" -gt 0 ] && [ "$COUNT" -ge $((TARGET - 50)) ]; then
    echo "supervisor: reached $COUNT of $TARGET, done" >> "$LOG"
    break
  fi
  echo "supervisor: attempt $i starting at $COUNT accounts" >> "$LOG"
  PULL_DELAY="$DELAY" "$PY" "$HERE/pull_following.py" "$HANDLE" "$OUT" >> "$LOG" 2>&1
  CODE=$?
  echo "supervisor: attempt $i exited $CODE" >> "$LOG"
  [ "$CODE" -eq 0 ] && break
  sleep 90
done

wc -l < "$OUT" 2>/dev/null | tr -d ' ' | xargs -I{} echo "supervisor: final count {}"
