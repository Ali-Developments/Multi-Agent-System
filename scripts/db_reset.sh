#!/usr/bin/env bash
# Destroy and rebuild the local database: drop schema -> migrate to head -> seed.
# Usage: scripts/db_reset.sh --yes
source "$(dirname "$0")/_common.sh"
require_venv

[[ "${1:-}" == "--yes" ]] || die "This deletes all local data. Re-run with --yes to confirm."

compose up -d postgres >/dev/null
wait_for_postgres

info "Dropping and recreating the public schema"
compose exec -T postgres psql -v ON_ERROR_STOP=1 -U workplace -d workplace \
    -c 'DROP SCHEMA public CASCADE; CREATE SCHEMA public AUTHORIZATION workplace;' >/dev/null

info "Migrating to head"
"$PY" -m alembic upgrade head

info "Seeding"
"$PY" -m scripts.seed_database
info "Database reset complete"
