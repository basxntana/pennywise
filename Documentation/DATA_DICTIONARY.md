# PENNYWISE — Data Dictionary

**Version:** 1.0  
**Purpose:** Canonical definitions for application, analytics, and ML data

## 1. General Conventions

- Monetary values use decimal precision and an explicit ISO 4217 currency code.
- Dates are stored canonically; timestamps use UTC.
- Transaction amounts are positive magnitudes. Direction is represented by `transaction_type`.
- Transfers are not income or expenses.
- Null means unknown/not provided; it must not be silently converted to zero.
- Identifiers are UUIDs.
- Workspace-owned data must carry or inherit a verifiable `workspace_id`.

## 2. Core Entities

### User
| Field | Type | Definition |
|---|---|---|
| `id` | UUID | Unique user identifier |
| `email` | CITEXT | Login/contact email, unique |
| `display_name` | TEXT | User-facing name |
| `preferred_language` | TEXT | `id` or `en` |
| `is_active` | BOOLEAN | Account enabled status |

### Workspace
| Field | Type | Definition |
|---|---|---|
| `id` | UUID | Workspace identifier |
| `name` | TEXT | Workspace display name |
| `workspace_type` | ENUM/TEXT | `personal` or `household` |
| `currency_code` | CHAR(3) | Default workspace currency |
| `timezone` | TEXT | IANA timezone, default `Asia/Jakarta` |

### Transaction
| Field | Type | Definition |
|---|---|---|
| `id` | UUID | Transaction identifier |
| `workspace_id` | UUID | Owning workspace |
| `account_id` | UUID | Account used |
| `category_id` | UUID nullable | Category, if applicable |
| `transaction_type` | TEXT | `income`, `expense`, or `transfer` |
| `amount` | NUMERIC(18,2) | Positive monetary magnitude |
| `currency_code` | CHAR(3) | Transaction currency |
| `transaction_date` | DATE | Date transaction occurred |
| `description` | TEXT | Short transaction label |
| `notes` | TEXT nullable | Optional user notes |
| `source` | TEXT | `manual` or `import` |
| `import_job_id` | UUID nullable | Origin import job, if imported |
| `created_by` | UUID | User who created the record |

### Budget
| Field | Type | Definition |
|---|---|---|
| `id` | UUID | Budget identifier |
| `workspace_id` | UUID | Owning workspace |
| `category_id` | UUID nullable | Category budget; null means overall |
| `period_start` | DATE | Inclusive period start |
| `period_end` | DATE | Inclusive period end |
| `amount` | NUMERIC(18,2) | Budget limit |
| `currency_code` | CHAR(3) | Budget currency |

### Savings Goal
| Field | Type | Definition |
|---|---|---|
| `id` | UUID | Goal identifier |
| `workspace_id` | UUID | Owning workspace |
| `name` | TEXT | Goal label |
| `target_amount` | NUMERIC(18,2) | Target amount |
| `current_allocated_amount` | NUMERIC(18,2) | Explicitly allocated contributions |
| `target_date` | DATE nullable | Desired completion date |
| `status` | TEXT | `active`, `completed`, `paused`, `cancelled` |

## 3. Canonical Transaction Categories

Initial suggested expense categories:
- Housing
- Food & Groceries
- Transportation
- Utilities
- Health
- Education
- Family
- Communication
- Entertainment
- Shopping
- Debt Payment
- Other

Initial suggested income categories:
- Salary
- Allowance
- Freelance
- Business
- Gift
- Refund
- Other

Categories are configurable per workspace. The list is a starting taxonomy, not a required universal classification.

## 4. Derived Financial Metrics

| Metric | Formula / Definition | Notes |
|---|---|---|
| `total_income` | Sum of income transactions in period | Excludes transfers |
| `total_expense` | Sum of expense transactions in period | Treatment of refunds must be explicit |
| `net_cash_flow` | `total_income - total_expense` | Period cash-flow measure |
| `savings_rate` | `(income - expense) / income * 100` | Undefined if income <= 0; proxy, not allocated savings |
| `expense_to_income_ratio` | `expense / income * 100` | Undefined if income <= 0 |
| `budget_utilization` | `eligible_expense / budget_amount * 100` | Undefined if budget is zero |
| `goal_progress` | `contributions / target_amount * 100` | Based on explicit contributions |
| `average_transaction` | `sum(amount) / count(transactions)` | Define transaction types included |
| `spending_volatility` | Standard deviation of period spending | Compare only like-length periods |

## 5. Analytics Feature Definitions

Feature values should be computed using information available as of the prediction cutoff.

| Feature | Definition |
|---|---|
| `monthly_income` | Income total for a complete month |
| `monthly_expense` | Expense total for a complete month |
| `monthly_net_flow` | Income minus expenses |
| `expense_lag_1` | Expense in immediately previous month |
| `expense_lag_2` | Expense two months prior |
| `expense_rolling_mean_3` | Mean expense across prior three complete months |
| `expense_rolling_std_3` | Standard deviation across prior three complete months |
| `category_share_food` | Food expense divided by total expense, if total > 0 |
| `weekend_expense_share` | Weekend expense divided by total expense, if total > 0 |
| `transaction_count` | Number of eligible transactions in period |
| `budget_utilization` | Eligible expense divided by budget |
| `income_regularity` | Defined measure of variation/regularity in income periods |

Feature names must not imply causal meaning. Missing history must remain distinguishable from a true zero.

## 6. Import Canonical Fields

| Canonical field | Required | Accepted source examples | Validation |
|---|---|---|---|
| `transaction_date` | Yes | Date, Tanggal, Transaction Date | Parse supported formats; reject ambiguous dates |
| `amount` | Yes | Amount, Nominal, Debit, Credit | Decimal parse; positive magnitude |
| `transaction_type` | Yes or inferable | Type, Jenis, Debit/Credit | Must resolve to income/expense/transfer |
| `description` | No | Description, Keterangan, Merchant | Trim and length-limit |
| `category` | No | Category, Kategori | Map to workspace category |
| `account` | Yes or selected during import | Account, Source | Must map to workspace account |

If source files use separate debit and credit columns, the import mapping must define precedence and reject rows where both are populated unless the source format explicitly supports that case.

## 7. ML Target Definitions

### Expense forecasting
- Target: total expense for a future calendar month, or a clearly defined category/month target.
- Unit: workspace currency.
- Cutoff: last instant before target period begins.
- Evaluation: chronological backtesting against naive baselines.
- Metrics: MAE, RMSE, sMAPE (with care when actual values are zero).

### Anomaly detection
- Unit: transaction or daily/category aggregate.
- Score: model-specific anomaly score, not a probability unless calibrated.
- Label: user review or synthetic injected anomaly label.
- Output: flag, score, model version, explanation/evidence.

### Spending segmentation
- Unit: workspace-period feature vector.
- Features: normalized, documented behavior metrics.
- Output: cluster ID plus human-readable interpretation after analysis.
- Cluster names are descriptive interpretations, not inherent model labels.

## 8. Data Quality Rules

- Amount must be positive and finite.
- Currency must be supported.
- Transaction date must parse and fall within configured bounds.
- Type must be valid.
- Category must be valid for transaction type.
- Account and category must belong to the same workspace.
- Transfer records must be paired/represented consistently.
- Potential duplicates must be reviewed.
- Imported rows retain source provenance.
- Time periods must be complete before use in monthly forecasting.

## 9. Privacy Classification

| Data | Classification | Handling |
|---|---|---|
| Email | Personal data | Restrict access |
| Transaction amount/date/category | Sensitive financial data | Workspace isolation, encryption, minimization |
| Description/notes | Potentially sensitive | Avoid logging; limit retention |
| Model features | Derived sensitive data | Same access protection as source |
| Aggregated anonymous metrics | Potentially lower risk | Review re-identification risk before sharing |
