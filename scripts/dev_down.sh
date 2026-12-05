#!/usr/bin/env bash
# Stop processes started by dev_up.sh. PostgreSQL keeps its data.
# Usage: scripts/dev_down.sh [--db]   (--db also stops the PostgreSQL container, data volume kept)
source "$(dirname "$0")/_common.sh"

shopt -s nullglob
for pidfile in "$PID_DIR"/*.pid; do
    name="$(basename "$pidfile" .pid)"
    pid="$(cat "$pidfile")"
    if kill -0 "$pid" 2>/dev/null; then
        # Kill the process group too, so npm's Vite child exits.
        pkill -TERM -P "$pid" 2>/dev/null || true
        kill -TERM "$pid" 2>/dev/null || true
        info "Stopped $name (pid $pid)"
    fi
    rm -f "$pidfile"
done

if [[ "${1:-}" == "--db" ]]; then
    info "Stopping PostgreSQL container (volume preserved)"
    compose stop postgres >/dev/null
fi
