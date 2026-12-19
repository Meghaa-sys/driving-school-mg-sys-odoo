#!/usr/bin/env bash
set -euo pipefail

if [[ -z "${DATABASE_URL:-}" ]]; then
  echo "DATABASE_URL is required" >&2
  exit 1
fi

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

for migration in "$ROOT_DIR"/db/migrations/*.sql; do
  echo "Applying $(basename "$migration")"
  psql "$DATABASE_URL" --set ON_ERROR_STOP=1 --file "$migration"
done