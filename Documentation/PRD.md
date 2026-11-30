# PENNYWISE — Product Requirements Document

**Version:** 1.0  
**Status:** Initial product specification  
**Product:** Personal Financial Intelligence Platform  
**Platform:** Responsive web application  
**Languages:** Bahasa Indonesia and English  
**Transaction input:** Manual entry and CSV/Excel import

## 1. Product Overview

Pennywise is a bilingual personal and household finance web application that helps users record income and expenses, manage budgets and savings goals, understand spending patterns, and make better financial decisions through descriptive analytics and progressively introduced machine-learning capabilities.

Pennywise is designed as one product with two workspace types:
- **Personal workspace:** finances belonging to an individual.
- **Household workspace:** shared financial records and budgets managed by authorized household members.

The product evolves through three capability levels: financial management and analytics (Intermediate), predictive intelligence (Advanced), and behavioral/research analytics (Research-grade). These are development stages of one platform, not separate products.

## 2. Problem Statement

People often record transactions inconsistently or rely on memory to understand where their money goes. Basic expense trackers may show totals but provide limited context about budget performance, changing spending patterns, upcoming expenses, or household-level visibility.

Pennywise aims to make financial records useful by turning them into understandable summaries, trends, forecasts, and explainable suggestions.

## 3. Goals

### Product goals
1. Let users record and import income and expense transactions.
2. Support personal and household financial workspaces.
3. Help users define budgets and savings goals.
4. Provide accurate, understandable financial summaries.
5. Introduce predictions and anomaly signals only when sufficient data exists.
6. Give users control over their data and workspace access.

### Data Science goals
1. Establish a reproducible transaction data pipeline.
2. Build transparent descriptive financial indicators.
3. Evaluate expense forecasting against simple baselines.
4. Explore unusual-spending detection and spending segmentation.
5. Produce explainable, non-prescriptive recommendations.
6. Document dataset limitations and model performance.

## 4. Non-Goals for MVP

The first release will not:
- Connect directly to banks or payment providers.
- Initiate payments or move money.
- Provide investment, tax, credit, or debt underwriting advice.
- Claim to diagnose a user's personality or financial health.
- Guarantee future expenses or savings outcomes.
- Include an AI chatbot, OCR receipt scanning, or real-time bank synchronization.
- Treat synthetic or public benchmark data as a substitute for a user's own transaction history.

## 5. Target Users and Personas

### Individual
Students, salaried workers, freelancers, and people receiving regular or irregular allowances/income who want to track their own finances.

### Household
Couples, families, or shared households that need a common view of income, expenses, budgets, and savings goals.

### Workspace model
A user may belong to more than one workspace. Each workspace has a type (`personal` or `household`), members, roles, accounts, transactions, budgets, and goals. Data is scoped to the workspace.

## 6. MVP Functional Requirements

### FR-01 Authentication and profile
- Users can register, sign in, sign out, and manage basic profile settings.
- Passwords are never stored in plaintext.
- User-facing interface supports Indonesian and English.

### FR-02 Workspace management
- Users can create a personal or household workspace.
- Household owners/admins can invite or add members through a controlled invitation flow.
- Workspace roles determine access.
- Users can switch between workspaces.

### FR-03 Accounts
- Users can define cash, bank, e-wallet, or other account labels.
- Account balances are derived from opening balance and posted transactions, with clear handling of transfers.
- Account data belongs to one workspace.

### FR-04 Transaction management
- Users can create, view, edit, and delete income and expense transactions.
- A transaction includes amount, type, date, account, category, description, and optional notes.
- Amounts use decimal-safe storage and a defined workspace currency (MVP default: IDR).
- Transfers between accounts are represented separately from income/expense to avoid double-counting.
- Users can filter and search transactions.

### FR-05 CSV/Excel import
- Users can upload CSV or XLSX files.
- The import flow previews rows and lets users map source columns to Pennywise fields.
- Validation reports invalid rows and reasons before commit.
- Duplicate detection uses a configurable fingerprint and user confirmation; it must not silently discard valid transactions.
- Import summary shows accepted, rejected, and potential duplicate counts.
- File size, row count, and supported formats are bounded by server configuration.

### FR-06 Categories
- Default categories are available for common income and expense types.
- Users can create and manage workspace-specific categories.
- Category type must match transaction type.

### FR-07 Budgets
- Users can create monthly budgets, optionally by category.
- Dashboard shows used amount, remaining amount, and utilization percentage.
- Alerts are informational and configurable.

### FR-08 Savings goals
- Users can create goals with target amount, target date, and optional linked account.
- Progress is calculated from explicitly allocated contributions, not inferred from unspent balance.
- The system can estimate required periodic contributions.

### FR-09 Financial analytics
- Dashboard displays income, expenses, net cash flow, savings rate (where meaningful), budget utilization, category breakdown, and period comparisons.
- Every metric has a documented formula and defined handling for missing/zero income.
- Users can select date ranges and workspace context.

### FR-10 Insights and recommendations
- MVP uses explainable rules and descriptive statistics.
- Recommendations include the underlying evidence and a reason.
- Users can dismiss or mark an insight as not relevant.
- The system must not label a user as irresponsible, impulsive, or financially unhealthy.

### FR-11 Forecasting and anomaly signals
- Forecast and anomaly features are introduced after data-quality and history sufficiency checks.
- Predictions include a horizon, model/version, generation date, and uncertainty or limitations where available.
- An anomaly is a review signal, not a fraud accusation.
- Users can confirm, dismiss, or annotate flagged items.

### FR-12 Export and privacy controls
- Users can export workspace transactions and key reports.
- Users can request account/workspace deletion subject to ownership and retention rules.
- Sensitive data is excluded from application logs.

## 7. Non-Functional Requirements

- **Security:** enforce authentication, workspace-level authorization, input validation, and secure session/token handling.
- **Privacy:** collect only data needed for the product; provide transparent data-use information.
- **Reliability:** database migrations and backups are documented.
- **Performance:** common dashboard queries should be indexed and paginated where appropriate.
- **Accessibility:** keyboard navigation, readable contrast, and responsive layouts.
- **Localization:** currency, dates, number formats, and UI copy support Indonesian and English.
- **Maintainability:** modular monolith, typed API schemas, automated tests, and documented business rules.
- **Auditability:** important membership and financial-record changes are traceable without logging secrets.

## 8. Core User Journeys

### Personal
1. Register and create personal workspace.
2. Add account and opening balance.
3. Record transactions manually or import a file.
4. Review monthly dashboard.
5. Set a budget and savings goal.
6. Review evidence-based insights.

### Household
1. Create household workspace.
2. Invite household members and assign roles.
3. Add shared accounts and categories.
4. Record/import shared transactions.
5. Set household budgets and goals.
6. Review consolidated household analytics.

### CSV/XLSX import
1. Upload file.
2. Select sheet (XLSX) and identify header row.
3. Map columns.
4. Preview normalized rows.
5. Review validation errors and possible duplicates.
6. Confirm import.
7. View import summary and imported transactions.

## 9. Success Metrics

### Product
- Transaction creation and import completion rate.
- Percentage of imported rows accepted.
- Active workspaces and returning users.
- Budget and savings-goal usage.
- User-reported usefulness of insights.

### Data quality
- Percentage of transactions with valid amount/date/type/category.
- Duplicate rate after import review.
- Reconciliation consistency between transactions and account balances.

### Machine learning
- Forecast MAE/RMSE/sMAPE against naive baselines using chronological backtesting.
- Anomaly precision/recall on appropriately labeled evaluation data.
- Cluster stability and interpretability.
- Recommendation usefulness measured through user feedback or controlled evaluation.

No universal target accuracy is assumed before baseline experiments.

## 10. Data and Model Readiness Rules

- A model must not run on insufficient or malformed history.
- Forecasting should require a configurable minimum number of complete periods; initial default proposal: six complete monthly periods, subject to validation.
- Use time-ordered train/validation/test splits and rolling-origin backtesting.
- Compare against seasonal-naive and moving-average baselines.
- Avoid leakage from future transactions, future category totals, or post-period information.
- Synthetic data is suitable for pipeline tests and controlled experiments, not proof of real-world model performance.
- Public datasets must be assessed for population, feature, and task compatibility before use.

## 11. Risks and Mitigations

| Risk | Mitigation |
|---|---|
| Inconsistent manual entry | Validation, defaults, editable categories |
| Messy imports | Preview, mapping, row-level errors |
| Duplicate transactions | Fingerprints plus user review |
| Sparse user history | Show descriptive analytics; defer ML |
| Misleading predictions | Baselines, uncertainty, limitations |
| Household privacy leakage | Workspace-scoped authorization and tests |
| Overly prescriptive advice | Explainable suggestions and user control |

## 12. Release Plan

- **MVP / Intermediate:** authentication, workspaces, accounts, transactions, CSV/XLSX import, budgets, goals, analytics, rule-based insights.
- **Advanced:** expense forecasting, anomaly detection, clustering, model-serving API, model evaluation and monitoring.
- **Research-grade:** behavioral research, hypothesis testing, explainability, model comparisons, reproducible research reports.

## 13. Open Product Decisions

The following should be confirmed during implementation:
- Invitation mechanism and household role policy.
- Whether multiple currencies are deferred entirely or supported in the schema.
- Import limits and supported CSV/XLSX templates.
- Data retention and account deletion policy.
- Minimum history requirements per ML task.
