#!/usr/bin/env bash
# Lint + tests. DB tests run when PostgreSQL is reachable (or RUN_DATABASE_TESTS is set explicitly).
# Usage: scripts/run_tests.sh [extra pytest args]
source "$(dirname "$0")/_common.sh"
require_venv

info "ruff"
"$PY" -m ruff check core services agents database api sandbox scripts voice tests main.py

if [[ -z "${RUN_DATABASE_TESTS:-}" ]] && port_open 55432; then
    export RUN_DATABASE_TESTS=1
fi
info "pytest (RUN_DATABASE_TESTS=${RUN_DATABASE_TESTS:-0}, RUN_LLM_TESTS=${RUN_LLM_TESTS:-0})"
"$PY" -m pytest -q "$@"
