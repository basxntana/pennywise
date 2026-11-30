#!/usr/bin/env bash
# Logical backup of the Pennywise database (custom format, compressed).
# Usage: ops/backup.sh [DATABASE_URL] [BACKUP_DIR]   (KEEP=14 backups by default)
# Backups contain personal financial data: store them encrypted and access-controlled.
set -euo pipefail
url="${1:-${DATABASE_URL:-postgresql://localhost/pennywise}}"
url="${url/postgresql+psycopg:/postgresql:}"  # accept the SQLAlchemy form used by the API
dir="${2:-backups}"
keep="${KEEP:-14}"
mkdir -p "$dir"
chmod 700 "$dir"
out="$dir/pennywise-$(date -u +%Y%m%dT%H%M%SZ).dump"
pg_dump --format=custom --no-owner --no-privileges --file="$out.partial" "$url"
mv "$out.partial" "$out"  # a crashed dump never looks like a finished backup
chmod 600 "$out"
ls -1t "$dir"/pennywise-*.dump | tail -n +"$((keep + 1))" | xargs -r rm --
echo "$out"
