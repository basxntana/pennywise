# PENNYWISE — System Architecture

**Version:** 1.0  
**Architecture style:** Modular monolith with separately organized data-science code  
**Client:** Responsive bilingual web application

## 1. Architecture Principles

1. Start with a modular monolith; avoid premature microservices.
2. Keep financial business rules in backend services, not in the browser.
3. Enforce workspace isolation on every data access.
4. Separate exploratory notebooks from production Python modules.
5. Treat analytics and ML outputs as derived data with provenance.
6. Make imports reproducible, reviewable, and idempotent where practical.
7. Use explicit contracts between frontend, backend, database, and ML modules.

## 2. High-Level Components

```mermaid
flowchart TD
    U[Web User] --> FE[React + TypeScript]
    FE --> API[FastAPI Application]
    API --> AUTH[Authentication & Authorization]
    API --> DOMAIN[Domain Modules]
    DOMAIN --> DB[(PostgreSQL)]
    DOMAIN --> IMPORT[CSV/XLSX Import Service]
    IMPORT --> VALID[Validation & Normalization]
    VALID --> DB
    DB --> ANALYTICS[Analytics Services]
    ANALYTICS --> FEATURES[Feature Engineering]
    FEATURES --> ML[ML Modules]
    ML --> PRED[(Predictions & Model Metadata)]
    ANALYTICS --> INSIGHT[Insights & Recommendations]
    PRED --> API
    INSIGHT --> API
    API --> FE
```

## 3. Technology Stack

| Layer | Technology | Responsibility |
|---|---|---|
| Frontend | React, TypeScript | User interface |
| UI | CSS framework/design system selected during UI design | Responsive and accessible components |
| Backend | Python, FastAPI | REST API and business logic |
| ORM/migrations | SQLAlchemy, Alembic | Persistence and schema evolution |
| Database | PostgreSQL | Financial and application records |
| Validation | Pydantic | Request and import schemas |
| Data processing | Pandas, NumPy | Data transformation and analysis |
| ML | Scikit-learn, XGBoost | Forecasting, anomaly detection, clustering |
| Visualization | Plotly | Interactive analytics |
| Experiment tracking | MLflow (Advanced phase) | Parameters, metrics, artifacts |
| Testing | Pytest, frontend test framework | Unit/integration/UI tests |
| Packaging | Docker, Docker Compose | Reproducible local/deployment environments |

## 4. Backend Modules

Suggested FastAPI modules:

- `auth`: registration, login, token/session lifecycle.
- `users`: profile and preferences.
- `workspaces`: personal/household workspace lifecycle.
- `members`: invitations, roles, membership.
- `accounts`: account metadata and opening balances.
- `categories`: workspace categories.
- `transactions`: income, expense, transfer records.
- `imports`: upload, mapping, preview, validation, commit, import history.
- `budgets`: monthly and category budgets.
- `goals`: savings goals and contributions.
- `analytics`: KPI and aggregation endpoints.
- `insights`: rules, explanations, dismissals.
- `ml`: forecast/anomaly/segmentation endpoints and model metadata.
- `audit`: security-relevant activity records.

Each module should expose routers, schemas, services, and repositories. Routers should remain thin.

## 5. Data Flow

### Manual transaction
1. Client submits a typed transaction request.
2. API authenticates the user and resolves workspace membership.
3. Service validates account, category, amount, type, and date.
4. Database transaction persists the record.
5. Analytics caches/materialized views, if introduced, are invalidated or refreshed.
6. API returns the normalized transaction.

### CSV/XLSX import
1. Upload file to a temporary, non-public location.
2. Validate extension, MIME/signature, size, and workbook structure.
3. Parse into a staging representation.
4. User maps source columns to canonical fields.
5. Normalize dates, decimal separators, signs, and category labels.
6. Validate each row and generate row-level errors.
7. Compute potential duplicate fingerprints.
8. Show preview; no financial rows are committed yet.
9. User confirms.
10. Commit accepted rows in a database transaction or bounded batches.
11. Store import job summary and audit event.
12. Delete temporary file according to retention policy.

### Analytics
1. Query authorized workspace transactions for the requested period.
2. Aggregate using documented formulas.
3. Return metrics with period, currency, and data coverage.
4. Frontend renders values and charts.

### ML
1. Extract an eligible, time-bounded feature dataset.
2. Validate completeness and minimum history.
3. Apply time-based train/validation/test split.
4. Train and evaluate against baseline.
5. Store model artifact and metadata.
6. Generate predictions for eligible workspaces.
7. Return prediction, horizon, model version, timestamp, and limitations.

## 6. Data Science Architecture

Production modules live under `data-science/src/`; notebooks are for exploration only.

```text
data-science/
  data/
    raw/              # local-only; never commit private data
    processed/
    synthetic/
  notebooks/
  src/
    ingestion/
    preprocessing/
    features/
    forecasting/
    anomaly/
    clustering/
    recommendation/
    evaluation/
  models/             # artifacts excluded from Git if large/sensitive
  experiments/
```

Recommended interfaces:
- `build_transaction_features(workspace_id, as_of_date)`
- `forecast_expenses(features, horizon)`
- `detect_unusual_transactions(transactions, reference_window)`
- `segment_spending_behavior(features)`
- `generate_recommendations(metrics, goals, budgets)`

Production functions must be deterministic where feasible, typed, unit-tested, and independent of notebook state.

## 7. API and Model Serving

Initially, ML functionality can run inside the same backend process through service interfaces. If inference load or deployment needs justify separation later, extract an ML service behind an internal API.

Do not expose model artifact paths or raw feature data to clients. Return only the result and explanation fields required by the product.

## 8. Localization

- Store canonical values independent of display language.
- Use ISO dates/timestamps and explicit timezone handling.
- Store monetary values as decimal amounts plus currency code.
- Translate labels and validation messages at the presentation/API boundary.
- Do not store localized category names as the only category identifier.

## 9. Observability

Log:
- Request correlation ID.
- Endpoint, status, latency.
- Import job identifiers and counts.
- Model version and inference status.
- Security-relevant events.

Do not log passwords, tokens, full bank/account credentials, uploaded file contents, or unnecessary transaction descriptions.

## 10. Deployment Topology

MVP deployment:
- One frontend deployment.
- One FastAPI application deployment.
- Managed or containerized PostgreSQL.
- HTTPS reverse proxy/load balancer.
- Private object/temp storage only if file upload requires it.
- Scheduled backup and tested restore procedure.

Docker Compose is suitable for local development. Production secrets must be injected through the hosting environment or a secrets manager, not committed to source control.

## 11. Scalability Path

Scale only when measured needs justify it:
1. Add database indexes and query optimization.
2. Introduce cached/materialized analytics.
3. Move long imports and model jobs to a background worker.
4. Separate inference into an internal service.
5. Add a queue and object storage if volume requires it.

## 12. Architecture Decisions

| Decision | Choice | Reason |
|---|---|---|
| Application style | Modular monolith | Lower operational complexity |
| API | REST / FastAPI | Typed, documented interfaces |
| Storage | PostgreSQL | Relational integrity and transactions |
| ML integration | Internal Python modules initially | Shared stack and simpler deployment |
| Import | Staging + preview + confirm | Avoid accidental bad imports |
| Workspaces | Tenant-scoped records | Personal and household support |
