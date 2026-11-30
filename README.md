# Pennywise

Bilingual (Bahasa Indonesia / English) personal & household finance app with an 8-bit retro UI.
Specs live in [`Documentation/`](Documentation/).

## Status: MVP core (milestones M1–M2)

Done:
- **Backend** (`backend/`, FastAPI + SQLAlchemy + Alembic + PostgreSQL): register/login/refresh/logout
  (Argon2id, JWT, logout revokes all sessions), profile & language, personal/household workspaces,
  invitations and role checks (owner/admin/member/viewer), accounts with derived balances,
  default + custom categories, transactions (income/expense/transfer) with search/filter/pagination,
  monthly budgets, savings goals with explicit contributions, analytics (summary, trends,
  category breakdown, budget utilization, savings), audit events, localized error codes,
  request IDs, redacted request logs.
- **Frontend** (`frontend/`, React + TypeScript + Vite): login/register, dashboard (status screen),
  transactions, budgets, savings goals, workspace settings (accounts, categories, members,
  invitations), workspace/month/language switchers, responsive layout with mobile bottom nav.
- **Tests**: 31 backend tests, incl. cross-workspace isolation, roles, transfers, refunds,
  date boundaries, undefined ratios.

Not yet (next milestones, see `Documentation/TASKS.md`): CSV/XLSX import (M3), insights,
export & account deletion, rate limiting, Docker, data-science pipeline and ML (M4–M5), deployment (M6).

## Financial rules (as implemented)

- Amounts are positive `NUMERIC(18,2)`; direction comes from `transaction_type`. API returns decimal strings.
- A transfer is one row from `account_id` to `to_account_id`; never counted as income or expense.
- Refunds are recorded as **income** in the "Refund" category; past expenses are never rewritten.
- Savings rate = (income − expense) / income × 100, `null` when income ≤ 0 (cash-flow proxy).
- Budget utilization = expense / budget × 100, `null` when the budget is 0.
- Goal progress = explicit contributions / target × 100.
- Trends return `null` (a gap) for periods with no transactions instead of inventing zeros.
- MVP is single-currency per workspace (default IDR).

## Run locally

Requires Python 3.13 + [uv], Node 20+, PostgreSQL 15+.

```bash
createdb pennywise && createdb pennywise_test

cd backend
cp .env.example .env            # then set JWT_SECRET
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000   # API docs: http://localhost:8000/api/docs
uv run pytest                   # uses pennywise_test (override with TEST_DATABASE_URL)

cd ../frontend
npm install
npm run dev                     # http://localhost:5173 (proxies /api to :8000)
```

[uv]: https://docs.astral.sh/uv/
