# Shared helpers for the Linux dev scripts. Source it; do not run it.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

VENV="$ROOT/.venv"
PY="$VENV/bin/python"
LOG_DIR="$ROOT/logs"
PID_DIR="$LOG_DIR/pids"
PYTHON_VERSION="$(cat "$ROOT/.python-version" 2>/dev/null || echo 3.12)"

info() { printf '\033[36m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[33mwarn:\033[0m %s\n' "$*" >&2; }
die() { printf '\033[31merror:\033[0m %s\n' "$*" >&2; exit 1; }

need() { command -v "$1" >/dev/null 2>&1 || die "$1 is required but not installed"; }

# docker compose, falling back to podman compose.
compose() {
    if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
        docker compose "$@"
    elif command -v podman >/dev/null 2>&1; then
        podman compose "$@"
    else
        die "docker compose or podman compose is required"
    fi
}

port_open() { (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }

require_venv() { [[ -x "$PY" ]] || die "No virtualenv at $VENV. Run scripts/dev_setup.sh first."; }

wait_for_postgres() {
    info "Waiting for PostgreSQL on 127.0.0.1:55432"
    for _ in $(seq 1 60); do
        if compose exec -T postgres pg_isready -U workplace >/dev/null 2>&1; then
            return 0
        fi
        sleep 1
    done
    die "PostgreSQL did not become ready within 60 seconds"
}

# start_bg <name> <command...>: start a tracked background process with logs in logs/<name>.log
start_bg() {
    local name="$1"; shift
    mkdir -p "$PID_DIR"
    local pidfile="$PID_DIR/$name.pid"
    if [[ -f "$pidfile" ]] && kill -0 "$(cat "$pidfile")" 2>/dev/null; then
        info "$name already running (pid $(cat "$pidfile"))"
        return 0
    fi
    nohup "$@" >"$LOG_DIR/$name.log" 2>&1 &
    echo $! >"$pidfile"
    info "Started $name (pid $!, log logs/$name.log)"
}
