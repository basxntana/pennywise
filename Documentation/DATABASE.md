# PENNYWISE — Database Design

**Version:** 1.0  
**Database:** PostgreSQL  
**Primary design:** workspace-scoped relational model

## 1. Conventions

- Use UUID primary keys for externally referenced entities.
- Store timestamps in UTC (`timestamptz`); preserve transaction local date where needed.
- Store money as `NUMERIC(18,2)` (or suitable configured precision), never binary floating point.
- Store an explicit ISO 4217 currency code, MVP default `IDR`.
- Use `created_at` and `updated_at` on mutable entities.
- Financial records are workspace-scoped.
- Use soft deletion only where audit/business requirements need it; define deletion behavior explicitly.
- Use database constraints as well as application validation.

## 2. Entity Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ WORKSPACE_MEMBERS : has
    WORKSPACES ||--o{ WORKSPACE_MEMBERS : contains
    WORKSPACES ||--o{ ACCOUNTS : owns
    WORKSPACES ||--o{ CATEGORIES : defines
    WORKSPACES ||--o{ TRANSACTIONS : records
    ACCOUNTS ||--o{ TRANSACTIONS : references
    CATEGORIES ||--o{ TRANSACTIONS : classifies
    WORKSPACES ||--o{ BUDGETS : sets
    CATEGORIES o|--o{ BUDGETS : scopes
    WORKSPACES ||--o{ SAVINGS_GOALS : creates
    SAVINGS_GOALS ||--o{ GOAL_CONTRIBUTIONS : receives
    WORKSPACES ||--o{ IMPORT_JOBS : imports
    IMPORT_JOBS ||--o{ IMPORT_ROWS : stages
    WORKSPACES ||--o{ INSIGHTS : produces
    WORKSPACES ||--o{ MODEL_RUNS : evaluates

    USERS {
      uuid id PK
      text email UK
      text password_hash
      text preferred_language
      timestamptz created_at
    }
    WORKSPACES {
      uuid id PK
      text name
      text workspace_type
      text currency_code
      uuid created_by FK
      timestamptz created_at
    }
    WORKSPACE_MEMBERS {
      uuid id PK
      uuid workspace_id FK
      uuid user_id FK
      text role
      text status
    }
    ACCOUNTS {
      uuid id PK
      uuid workspace_id FK
      text name
      text account_type
      numeric opening_balance
      text currency_code
    }
    CATEGORIES {
      uuid id PK
      uuid workspace_id FK
      text name
      text transaction_type
      boolean is_system
    }
    TRANSACTIONS {
      uuid id PK
      uuid workspace_id FK
      uuid account_id FK
      uuid category_id FK
      text transaction_type
      numeric amount
      text currency_code
      date transaction_date
      text description
      uuid import_job_id FK
    }
    BUDGETS {
      uuid id PK
      uuid workspace_id FK
      uuid category_id FK
      date period_start
      numeric amount
      text currency_code
    }
    SAVINGS_GOALS {
      uuid id PK
      uuid workspace_id FK
      text name
      numeric target_amount
      date target_date
    }
```

## 3. Tables

### `users`
- `id UUID PRIMARY KEY`
- `email CITEXT UNIQUE NOT NULL`
- `password_hash TEXT NOT NULL`
- `display_name TEXT`
- `preferred_language TEXT NOT NULL DEFAULT 'id'`
- `is_active BOOLEAN NOT NULL DEFAULT TRUE`
- `created_at`, `updated_at TIMESTAMPTZ`

### `workspaces`
- `id UUID PRIMARY KEY`
- `name TEXT NOT NULL`
- `workspace_type TEXT CHECK IN ('personal','household')`
- `currency_code CHAR(3) NOT NULL DEFAULT 'IDR'`
- `timezone TEXT NOT NULL DEFAULT 'Asia/Jakarta'`
- `created_by UUID REFERENCES users(id)`
- `created_at`, `updated_at`

### `workspace_members`
- `id UUID PRIMARY KEY`
- `workspace_id UUID REFERENCES workspaces(id)`
- `user_id UUID REFERENCES users(id)`
- `role TEXT CHECK IN ('owner','admin','member','viewer')`
- `status TEXT CHECK IN ('invited','active','suspended')`
- `joined_at TIMESTAMPTZ`
- Unique constraint: `(workspace_id, user_id)`

### `accounts`
- `id UUID PRIMARY KEY`
- `workspace_id UUID NOT NULL`
- `name TEXT NOT NULL`
- `account_type TEXT CHECK IN ('cash','bank','ewallet','other')`
- `opening_balance NUMERIC(18,2) NOT NULL DEFAULT 0`
- `currency_code CHAR(3) NOT NULL`
- `is_active BOOLEAN NOT NULL DEFAULT TRUE`
- Composite FK/constraint should ensure the referenced workspace matches.

### `categories`
- `id UUID PRIMARY KEY`
- `workspace_id UUID NOT NULL`
- `name TEXT NOT NULL`
- `transaction_type TEXT CHECK IN ('income','expense')`
- `is_system BOOLEAN NOT NULL DEFAULT FALSE`
- `parent_category_id UUID NULL`
- Unique category name per workspace/type, subject to case-insensitive normalization.

### `transactions`
- `id UUID PRIMARY KEY`
- `workspace_id UUID NOT NULL`
- `account_id UUID NOT NULL`
- `category_id UUID NULL`
- `transaction_type TEXT CHECK IN ('income','expense','transfer')`
- `amount NUMERIC(18,2) NOT NULL CHECK (amount > 0)`
- `currency_code CHAR(3) NOT NULL`
- `transaction_date DATE NOT NULL`
- `description TEXT`
- `notes TEXT NULL`
- `transfer_group_id UUID NULL`
- `source TEXT CHECK IN ('manual','import')`
- `import_job_id UUID NULL`
- `external_fingerprint TEXT NULL`
- `created_by UUID REFERENCES users(id)`
- `created_at`, `updated_at`
- Transfer records must have paired debit/credit legs or use a dedicated transfer table; never count transfers as income or expense.
- Enforce workspace consistency for account/category references.

### `budgets`
- `id UUID PRIMARY KEY`
- `workspace_id UUID NOT NULL`
- `category_id UUID NULL` (NULL means overall budget)
- `period_start DATE NOT NULL`
- `period_end DATE NOT NULL`
- `amount NUMERIC(18,2) NOT NULL CHECK (amount >= 0)`
- `currency_code CHAR(3) NOT NULL`
- Unique logical budget key to prevent accidental duplicates.

### `savings_goals`
- `id UUID PRIMARY KEY`
- `workspace_id UUID NOT NULL`
- `name TEXT NOT NULL`
- `target_amount NUMERIC(18,2) NOT NULL CHECK (target_amount > 0)`
- `current_allocated_amount NUMERIC(18,2) NOT NULL DEFAULT 0`
- `target_date DATE NULL`
- `status TEXT CHECK IN ('active','completed','paused','cancelled')`

### `goal_contributions`
- `id UUID PRIMARY KEY`
- `goal_id UUID NOT NULL`
- `workspace_id UUID NOT NULL`
- `amount NUMERIC(18,2) NOT NULL CHECK (amount > 0)`
- `contribution_date DATE NOT NULL`
- `account_id UUID NULL`
- `created_by UUID NOT NULL`
- Contributions are explicit allocations; do not infer them from leftover account balance.

### Import tables
`import_jobs` stores workspace, uploader, original filename (sanitized), file hash, status, row counts, mapping configuration, and timestamps.  
`import_rows` stores row number, normalized preview payload, validation status, error codes, and potential duplicate reference. Avoid retaining raw file content longer than needed.

### Analytics and ML tables
- `insights`: workspace, type, period, explanation, evidence JSON, status, generated timestamp.
- `model_runs`: task, model name/version, dataset window, parameters/metrics JSON, artifact reference, run timestamp.
- `predictions`: workspace, task, target period, predicted value, currency, model version, generated timestamp, optional lower/upper interval.
- `anomaly_flags`: transaction reference, score, model version, review status, user feedback.

## 4. Indexing

Initial indexes:
- `transactions(workspace_id, transaction_date DESC)`
- `transactions(workspace_id, transaction_type, transaction_date)`
- `transactions(account_id, transaction_date)`
- `transactions(category_id, transaction_date)`
- `workspace_members(user_id, status)`
- `budgets(workspace_id, period_start)`
- `insights(workspace_id, generated_at DESC)`
- `import_jobs(workspace_id, created_at DESC)`

Use `EXPLAIN ANALYZE` before adding more indexes.

## 5. Financial Calculation Rules

- Income total = sum of posted income transactions in the selected period.
- Expense total = sum of posted expense transactions in the selected period.
- Net cash flow = income minus expense.
- Savings rate = (income minus expense) / income × 100, only when income > 0; clearly label it as a cash-flow proxy, not necessarily allocated savings.
- Budget utilization = eligible expense total / budget amount × 100; handle zero budget explicitly.
- Goal progress = explicit contributions / target amount × 100.
- Transfers are excluded from income and expense totals.
- Refunds should have an explicit representation and documented treatment, rather than silently rewriting historic expense records.

## 6. Data Integrity and Tenant Isolation

- Every tenant-owned table includes `workspace_id` directly or through a verifiable parent relation.
- Use composite foreign keys where practical to ensure related records belong to the same workspace.
- Consider PostgreSQL Row-Level Security as defense in depth.
- Backend authorization remains mandatory even when RLS is enabled.
- Test cross-workspace read, update, delete, import, and export attempts.

## 7. Migrations and Seed Data

Use Alembic migrations. Seed default categories per workspace through controlled application logic. Do not hard-code user-specific transaction records in migrations.

## 8. Retention and Deletion

Define retention for import staging files, audit events, model artifacts, and deleted accounts. Workspace deletion must consider ownership transfer and member access. Document backup retention separately from live-data deletion.
