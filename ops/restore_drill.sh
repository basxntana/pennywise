#!/usr/bin/env bash
# Restore drill: restore a backup into a throwaway database and compare every table's row
# count with the source. Proves the backup is usable without touching the live database.
# Usage: ops/restore_drill.sh BACKUP_FILE [SOURCE_DATABASE_URL]
set -euo pipefail
file="$1"
src="${2:-${DATABASE_URL:-postgresql://localhost/pennywise}}"
src="${src/postgresql+psycopg:/postgresql:}"
scratch="pennywise_restore_drill_$$"
base="${src%/*}"  # same server, different database name
query="select table_name from information_schema.tables
       where table_schema = 'public' and table_type = 'BASE TABLE' order by 1"
counts() {
  for t in $(psql -qtAX "$1" -c "$query"); do
    echo "$t $(psql -qtAX "$1" -c "select count(*) from \"$t\"")"
  done
}
createdb --maintenance-db="$src" "$scratch"
trap 'dropdb --maintenance-db="$src" --if-exists "$scratch"' EXIT
start=$(date +%s)
pg_restore --no-owner --no-privileges --exit-on-error --dbname="$base/$scratch" "$file"
echo "restored in $(( $(date +%s) - start ))s"
# Counts can differ only if the source changed after the backup was taken.
if diff <(counts "$src") <(counts "$base/$scratch"); then
  echo "OK: every table's row count matches the source"
else
  echo "MISMATCH (expected only if the source changed since the backup)" >&2
  exit 1
fi
