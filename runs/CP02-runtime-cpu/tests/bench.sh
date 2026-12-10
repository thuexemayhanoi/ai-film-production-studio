#!/usr/bin/env bash
# Usage: bench.sh <tool_id> <label> -- <command...>
# Runs the command under /usr/bin/time -v, appends one JSON line to logs/benchmarks.jsonl
set -u
TOOL="$1"; LABEL="$2"; shift 3
LOG=/home/claude/studio/logs/bench_${TOOL}_$(date +%s).log
/usr/bin/time -v "$@" >"$LOG" 2>&1
RC=$?
WALL=$(grep -m1 "Elapsed (wall clock)" "$LOG" | awk '{print $NF}')
RSS=$(grep -m1 "Maximum resident set size" "$LOG" | awk '{print $NF}')
CPU=$(grep -m1 "Percent of CPU" "$LOG" | awk '{print $NF}')
printf '{"tool":"%s","label":"%s","rc":%s,"wall":"%s","max_rss_mb":%s,"cpu":"%s","log":"%s","ts":"%s"}\n' \
  "$TOOL" "$LABEL" "$RC" "$WALL" "$(( ${RSS:-0} / 1024 ))" "$CPU" "$LOG" "$(date -Iseconds)" >> /home/claude/studio/logs/benchmarks.jsonl
tail -1 /home/claude/studio/logs/benchmarks.jsonl
exit $RC
