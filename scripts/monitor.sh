#!/bin/bash
# Status monitor for a running x_node_search pull. Emits one line every 2 minutes.
# Usage: ./monitor.sh <jsonl> <target> [interval_seconds]
set -u
OUT="${1:?jsonl path required}"
TARGET="${2:?target count required}"
INTERVAL="${3:-120}"
LOG="${OUT}.monitor.log"

prev=0
prev_ts=$(date +%s)

echo "monitor started $(date '+%H:%M:%S') target=$TARGET interval=${INTERVAL}s" | tee -a "$LOG"

while pgrep -f "run_pull.sh|pull_following.py" >/dev/null 2>&1; do
  sleep "$INTERVAL"
  now=$(date +%s)
  count=$(wc -l < "$OUT" 2>/dev/null | tr -d ' ')
  [ -z "$count" ] && count=0

  delta=$((count - prev))
  elapsed=$((now - prev_ts))
  if [ "$elapsed" -gt 0 ]; then rate=$((delta * 60 / elapsed)); else rate=0; fi
  remaining=$((TARGET - count))
  [ "$remaining" -lt 0 ] && remaining=0
  if [ "$rate" -gt 0 ]; then eta_min=$((remaining / rate)); else eta_min=-1; fi

  if [ "$TARGET" -gt 0 ]; then
    pct=$((count * 100 / TARGET))
  else
    pct=0
  fi

  if pgrep -f "pull_following.py" >/dev/null 2>&1; then
    state="fetching"
  elif pgrep -f "run_pull.sh" >/dev/null 2>&1; then
    state="restarting-or-backoff"
  else
    state="stopped"
  fi

  if [ "$eta_min" -ge 0 ]; then eta="${eta_min}m"; else eta="unknown"; fi

  line=$(printf "[%s] %s/%s (%s%%) +%s in %ss  %s/min  remaining %s  eta %s  %s" \
    "$(date '+%H:%M:%S')" "$count" "$TARGET" "$pct" "$delta" "$elapsed" \
    "$rate" "$remaining" "$eta" "$state")

  echo "$line" | tee -a "$LOG"

  prev=$count
  prev_ts=$now
done

count=$(wc -l < "$OUT" 2>/dev/null | tr -d ' ')
echo "[$(date '+%H:%M:%S')] pull finished at $count/$TARGET" | tee -a "$LOG"
