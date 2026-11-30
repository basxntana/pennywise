#!/usr/bin/env bash
# Known-vulnerability scan of the locked dependencies (PyPI advisories via pip-audit, npm audit).
# Exits non-zero if anything is found. Run before every release.
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
for d in backend data-science; do
  echo "== $d"
  (cd "$d" && uv export --frozen --no-dev --no-emit-project --no-hashes) \
    | grep -v -e '^-e' -e '^\.' -e 'pennywise-ml' > "$tmp/$d.txt"
  uvx pip-audit -r "$tmp/$d.txt" --disable-pip --no-deps --progress-spinner off 2>&1 | grep -v "^WARNING"
done
echo "== frontend"
(cd frontend && npm audit --audit-level=low)
