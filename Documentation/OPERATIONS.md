# Operations

Runbook for running Pennywise in production. Scripts live in `ops/`.

## 1. Backups

```bash
DATABASE_URL=postgresql://user:pass@host/pennywise KEEP=14 ops/backup.sh "" /secure/backups
```

- `pg_dump` custom format, written as `.partial` then renamed, so an interrupted run never
  looks like a finished backup. Directory `0700`, files `0600`; the oldest beyond `KEEP` are
  removed.
- Schedule daily (cron or the host's scheduler). Backups hold personal financial data: keep
  them encrypted at rest, off the database host, and readable only by operators.
- Docker Compose: `docker compose exec -T db pg_dump -U pennywise -Fc pennywise > backup.dump`.

## 2. Restore drill

```bash
ops/restore_drill.sh backups/pennywise-<timestamp>.dump [SOURCE_DATABASE_URL]
```

Restores into a throwaway database on the same server, compares every table's row count with
the source and drops the copy. Run it monthly and after schema migrations; a backup that has
never been restored is not a backup. Last drill (development data, 2026-12-01): restored in
under 1 s, all tables matched.

Real restore: stop the backend, `pg_restore --clean --if-exists --no-owner -d <url> <file>`,
run `alembic upgrade head`, start the backend, check `/api/health`.

## 3. Dependency scanning

```bash
ops/audit_deps.sh
```

Runs `pip-audit` on the locked backend and data-science dependencies and `npm audit` on the
frontend; exits non-zero on any finding. Run before every release. CI runs it on every push,
and also scans both Docker images with Trivy (HIGH/CRITICAL with a fix available).

## 4. Release checklist

- Set `JWT_SECRET` (48+ random bytes) and `POSTGRES_PASSWORD`; never commit `.env`.
- Serve over HTTPS only. The refresh cookie is `Secure`; leave `COOKIE_SECURE` at its default.
- `CORS_ORIGINS` lists only the real frontend origin (the bundled nginx serves API and app from
  one origin, so cross-origin access is not needed).
- `RATE_LIMIT_ENABLED=true` (default). The limiter is in memory per process: with more than
  one backend process, move it to a shared store.
- Migrations run on container start (`alembic upgrade head`); take a backup first.
- `ops/audit_deps.sh` is clean; backend, data-science and E2E tests pass.

## 5. Account deletion

`DELETE /api/v1/users/me` (Settings → "Hapus akun"). Solo workspaces are deleted with all their
data; shared-workspace records stay with an anonymized author. Backups taken before the
deletion still contain the data until they rotate out (`KEEP` days): state this retention in
the privacy notice.
