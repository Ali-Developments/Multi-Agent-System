#!/usr/bin/env bash
# One-time (and idempotent) Linux setup: Python 3.12 venv, backend deps, .env, frontend deps.
source "$(dirname "$0")/_common.sh"

need uv
need npm

if [[ ! -x "$PY" ]]; then
    info "Creating .venv with Python $PYTHON_VERSION (uv)"
    uv venv --python "$PYTHON_VERSION" "$VENV"
fi

info "Installing backend dependencies"
uv pip install --python "$PY" -e '.[test,voice-api]'

if [[ ! -f .env ]]; then
    cp .env.example .env
    warn "Created .env from .env.example. Set LLM_API_KEY (or GROQ_API_KEY) before running agents."
fi

info "Installing frontend dependencies"
(cd frontend && npm ci)

mkdir -p "$LOG_DIR"
info "Setup complete. Next: scripts/dev_up.sh"
