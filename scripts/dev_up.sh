#!/usr/bin/env bash
# Start the local stack: PostgreSQL 17 -> migrations -> seed -> API (:8000) -> worker -> Vite (:5173).
# Usage: scripts/dev_up.sh [--no-frontend] [--no-worker] [--skip-seed]
source "$(dirname "$0")/_common.sh"

FRONTEND=1 WORKER=1 SEED=1
for arg in "$@"; do
    case "$arg" in
        --no-frontend) FRONTEND=0 ;;
        --no-worker) WORKER=0 ;;
        --skip-seed) SEED=0 ;;
        *) die "unknown option: $arg" ;;
    esac
done

require_venv
[[ -f .env ]] || warn "No .env file; using defaults from core/config.py (agents need LLM_API_KEY)."
mkdir -p "$LOG_DIR"

info "Starting PostgreSQL 17 (127.0.0.1:55432)"
compose up -d postgres >/dev/null
wait_for_postgres

info "Applying migrations"
"$PY" -m alembic upgrade head

if [[ $SEED == 1 ]]; then
    info "Seeding company, projects and scenarios"
    "$PY" -m scripts.seed_database
fi

if port_open 8000; then
    info "Something is already listening on :8000; not starting the API"
else
    start_bg api "$PY" -m uvicorn main:app --host 127.0.0.1 --port 8000
fi

[[ $WORKER == 1 ]] && start_bg worker "$PY" -m scripts.worker

if [[ $FRONTEND == 1 ]]; then
    [[ -d frontend/node_modules ]] || (cd frontend && npm ci)
    if port_open 5173; then
        info "Something is already listening on :5173; not starting Vite"
    else
        start_bg frontend npm --prefix frontend run dev
    fi
fi

info "Waiting for the API"
for _ in $(seq 1 30); do
    if curl -fsS http://127.0.0.1:8000/ready >/dev/null 2>&1; then
        info "Ready: API http://127.0.0.1:8000/docs  UI http://127.0.0.1:5173"
        exit 0
    fi
    sleep 1
done
die "API did not become ready; see logs/api.log"
