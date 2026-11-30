# Pennywise

Bilingual (Bahasa Indonesia / English) personal & household finance app with an 8-bit retro UI.
Specs live in [`Documentation/`](Documentation/).

## Status: milestones M1–M5 done, M6 (production release) in progress

| Area | What exists |
|---|---|
| **Backend** (`backend/`, FastAPI, SQLAlchemy, Alembic, PostgreSQL) | Auth (Argon2id, JWT access token in memory + HttpOnly refresh cookie with CSRF guard, rate limits, account deletion), personal/household workspaces with roles and invitations, accounts, categories, transactions (incl. transfers), budgets, savings goals, analytics (summary, trends, categories, budgets, savings, behavior, data coverage), CSV/XLSX import (map → preview → idempotent commit), CSV export, ML endpoints, rule-based insights, audit events, localized error codes |
| **Frontend** (`frontend/`, React, TypeScript, Vite) | Dashboard, transactions, budgets, goals, insights (notes, forecast, unusual expenses), import wizard, settings; Indonesian/English; responsive with a mobile "More" menu |
| **Data science** (`data-science/`, package `pennywise-ml`) | Synthetic workspaces, data-quality profiling, next-month expense forecast (MA-3, chosen by rolling-origin backtest), per-category robust-z anomaly detection, K-Means segmentation (research only), explainable insight rules, [EDA notebook](data-science/notebooks/01_eda.ipynb), [model comparison report](data-science/experiments/results/report.md) and [behavioral research report](data-science/research/results/report.md) (pre-specified hypotheses with positive/negative controls, confounding check, household aggregation) |
| **Tests** | 89 backend (incl. workspace isolation for every route, dashboard-vs-SQL reconciliation), 16 data-science, 4 Playwright end-to-end journeys |

Not yet (see `Documentation/TASKS.md` section 11): deployment, HTTPS setup,
container image scanning, demo screenshots. Operations runbook (backups, restore drill,
dependency audit): [`Documentation/OPERATIONS.md`](Documentation/OPERATIONS.md).

The refresh cookie is `Secure`: browsers accept it on `https://` and on `http://localhost`
(Chrome, Firefox). On any other plain-HTTP host, set `COOKIE_SECURE=false` for local testing
only.

## Financial rules (as implemented)

- Amounts are positive `NUMERIC(18,2)`; direction comes from `transaction_type`. API returns decimal strings.
- A transfer is one row from `account_id` to `to_account_id`; never counted as income or expense.
- Refunds are recorded as **income** in the "Refund" category; past expenses are never rewritten.
- Savings rate = (income − expense) / income × 100, `null` when income ≤ 0 (cash-flow proxy).
- Budget utilization = expense / budget × 100, `null` when the budget is 0.
- Goal progress = explicit contributions / target × 100.
- Trends return `null` (a gap) for periods with no transactions instead of inventing zeros.
- MVP is single-currency per workspace (default IDR).

## Run locally (development)

Requires Python 3.13 + [uv], Node 20+, PostgreSQL 15+.

```bash
createdb pennywise && createdb pennywise_test

cd backend
cp .env.example .env            # then set JWT_SECRET
uv sync                         # also installs ../data-science (pennywise-ml) in editable mode
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000   # API docs: http://localhost:8000/api/docs
uv run pytest                   # uses pennywise_test (override with TEST_DATABASE_URL)
uv run python -m scripts.seed_demo you@example.com  # optional: 14 months of synthetic history

cd ../frontend
npm install
npm run dev                     # http://localhost:5173 (proxies /api to :8000)

createdb pennywise_e2e && npx playwright install chromium   # once
npm run e2e                     # starts its own API (:8001) and web (:5174) on pennywise_e2e

cd ../data-science
uv sync && uv run pytest
uv run python experiments/run_experiments.py   # regenerates the model comparison report
```

## Run with Docker (production-like)

```bash
cp .env.example .env            # set POSTGRES_PASSWORD (URL-safe) and JWT_SECRET
docker compose up --build       # http://localhost:8080
```

nginx serves the built frontend and proxies `/api` to the backend, which has no published
port; it overwrites `X-Forwarded-For` so per-IP rate limits cannot be spoofed. Migrations run
when the backend starts. Terminate TLS in front of port 8080 for any real deployment.

## Contributing

Before opening a pull request: `uv run ruff check` and `uv run pytest` in `backend/` and
`data-science/`, `npx tsc -b && npx oxlint src && npm run e2e` in `frontend/`, and
`ops/audit_deps.sh`. CI (`.github/workflows/ci.yml`) runs all of these plus a Docker
Compose build, smoke test and image scan. Never commit `.env`, backups or real transaction data; use the synthetic
generator (`scripts.seed_demo`) for demos. Progress is tracked in
[`Documentation/TASKS.md`](Documentation/TASKS.md).

## License

[MIT](LICENSE)

[uv]: https://docs.astral.sh/uv/
