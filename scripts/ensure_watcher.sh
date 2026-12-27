#!/usr/bin/env bash
# Make sure the auto-sync watcher for this agent registry is running.
#
# Configuration (environment variables, all optional):
#   AGENT_REPO_DIR   Registry clone. Default: the repository containing this script.
#   AGENT_STATE_DIR  Where the PID file and log go. Default: the system temp dir.
# Other AGENT_* variables are passed through to scripts/auto_sync_watcher.py.
set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="${AGENT_REPO_DIR:-$(dirname "$SCRIPT_DIR")}"
STATE_DIR="${AGENT_STATE_DIR:-${TMPDIR:-/tmp}}"
STATE_DIR="${STATE_DIR%/}"
WATCHER="$REPO_DIR/scripts/auto_sync_watcher.py"

repo_key="$(printf '%s' "$REPO_DIR" | tr -c 'A-Za-z0-9' '-' | sed 's/^-*//; s/-*$//')"
repo_key="$(printf "%s" "$repo_key" | tail -c 80)"
PID_FILE="$STATE_DIR/agent-overlord-watcher-$repo_key.pid"
LOG_FILE="$STATE_DIR/agent-overlord-watcher-$repo_key.log"

is_running() {
  local pid="$1"
  [ -n "$pid" ] || return 1
  kill -0 "$pid" 2>/dev/null || return 1
  ps -p "$pid" -o args= 2>/dev/null | grep -q "auto_sync_watcher.py"
}

pid=""
if [ -f "$PID_FILE" ]; then
  pid="$(cat "$PID_FILE" 2>/dev/null || true)"
fi

if is_running "$pid"; then
  echo "watcher already running (pid $pid). Log: $LOG_FILE"
  exit 0
fi

# Fall back to a process scan in case the pid file is missing or stale.
existing="$(pgrep -f "python3 $WATCHER$" | head -n 1 || true)"
if is_running "$existing"; then
  echo "$existing" > "$PID_FILE"
  echo "watcher already running (pid $existing, pid file refreshed). Log: $LOG_FILE"
  exit 0
fi

AGENT_REPO_DIR="$REPO_DIR" nohup python3 "$WATCHER" >> "$LOG_FILE" 2>&1 &
new_pid=$!
echo "$new_pid" > "$PID_FILE"
sleep 1
if is_running "$new_pid"; then
  echo "watcher started (pid $new_pid). Log: $LOG_FILE"
  exit 0
fi
echo "watcher failed to start. See $LOG_FILE" >&2
exit 1
