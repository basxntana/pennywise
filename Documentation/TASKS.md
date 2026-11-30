# PENNYWISE — Implementation Tasks

**Version:** 1.0  
**Planning horizon:** 16 weeks (indicative)  
**Approach:** incremental delivery; finish and test each vertical slice

## 1. Project Setup and Governance

- [ ] Create GitHub repository and branch protection.
- [ ] Add README, license decision, contribution notes, and `.gitignore`.
- [ ] Add issue templates and milestone labels.
- [ ] Define code formatting, linting, and type-checking.
- [ ] Configure environment variables and `.env.example`.
- [ ] Add Docker Compose for local frontend, backend, and PostgreSQL.
- [ ] Establish database migration workflow.

## 2. Product and UX Foundation — Weeks 1–2

- [ ] Finalize MVP scope and acceptance criteria.
- [ ] Define personal and household workspace journeys.
- [ ] Define roles and permission matrix.
- [ ] Create bilingual terminology glossary.
- [ ] Design responsive navigation and dashboard wireframes.
- [ ] Design transaction form and import wizard.
- [ ] Design empty, loading, error, and insufficient-data states.
- [ ] Review accessibility and mobile layouts.

## 3. Backend Foundation — Weeks 2–4

- [ ] Initialize FastAPI application.
- [ ] Configure SQLAlchemy and Alembic.
- [ ] Create PostgreSQL development database.
- [ ] Implement user registration and authentication.
- [ ] Implement user preferences and language setting.
- [ ] Implement workspace creation and listing.
- [ ] Implement membership and role authorization.
- [ ] Add request validation and consistent error responses.
- [ ] Add structured logging with sensitive-field redaction.
- [ ] Add unit and integration test setup.

## 4. Core Financial Features — Weeks 4–6

- [ ] Implement account CRUD.
- [ ] Implement default and custom categories.
- [ ] Implement transaction CRUD.
- [ ] Implement transfer representation and validation.
- [ ] Implement transaction filtering, search, and pagination.
- [ ] Implement budget CRUD.
- [ ] Implement savings goals and explicit contributions.
- [ ] Document financial calculation rules.
- [ ] Add tests for totals, refunds, transfers, and date boundaries.

## 5. CSV/XLSX Import — Weeks 5–7

- [ ] Define supported CSV encodings and delimiters.
- [ ] Implement XLSX sheet selection and parsing.
- [ ] Add file size, row count, and format limits.
- [ ] Implement column mapping UI/API.
- [ ] Implement date and decimal normalization.
- [ ] Implement row-level validation and error codes.
- [ ] Implement duplicate fingerprint generation.
- [ ] Implement preview and explicit commit.
- [ ] Add idempotency protection to import commit.
- [ ] Add temporary-file cleanup.
- [ ] Test malformed, oversized, duplicate, and formula-injection cases.

## 6. Frontend and Localization — Weeks 3–7

- [ ] Initialize React and TypeScript application.
- [ ] Configure routing and API client.
- [ ] Implement registration/login screens.
- [ ] Implement workspace switcher.
- [ ] Implement account and category screens.
- [ ] Implement transaction list and form.
- [ ] Implement CSV/XLSX import wizard.
- [ ] Implement budget and savings-goal screens.
- [ ] Implement Indonesian and English dictionaries.
- [ ] Implement responsive states and accessible controls.

## 7. Analytics — Weeks 7–8

- [ ] Implement income, expense, and net cash-flow aggregations.
- [ ] Implement savings-rate definition and edge cases.
- [ ] Implement category distribution.
- [ ] Implement budget utilization.
- [ ] Implement month-over-month comparisons.
- [ ] Implement trend and time-series endpoints.
- [ ] Build dashboard charts and filters.
- [ ] Validate dashboard outputs against SQL fixtures.
- [ ] Add data coverage and empty-state messaging.

## 8. Data Science Foundations — Weeks 8–10

- [ ] Define synthetic user/workspace scenarios.
- [ ] Build synthetic transaction generator.
- [ ] Create data dictionary and feature specifications.
- [ ] Create EDA notebook.
- [ ] Profile missingness, duplicates, outliers, and category consistency.
- [ ] Build reusable preprocessing modules.
- [ ] Create time-based dataset split utilities.
- [ ] Establish reproducible experiment configuration.

## 9. Advanced ML — Weeks 10–12

- [ ] Build naive expense forecasting baseline.
- [ ] Evaluate moving-average and regression baselines.
- [ ] Evaluate Random Forest/XGBoost candidates.
- [ ] Implement rolling-origin backtesting.
- [ ] Implement Isolation Forest anomaly experiment.
- [ ] Implement statistical anomaly baseline.
- [ ] Implement K-Means segmentation experiment.
- [ ] Evaluate cluster stability and interpretability.
- [ ] Persist model metadata and metrics.
- [ ] Add model eligibility/data-sufficiency checks.
- [ ] Integrate inference through backend service interfaces.

## 10. Insights and Research — Weeks 12–14

- [ ] Implement explainable rule-based insights.
- [ ] Implement budget and savings recommendations.
- [ ] Add user feedback for insight usefulness.
- [ ] Define behavioral research questions and hypotheses.
- [ ] Analyze spending timing and frequency.
- [ ] Analyze income regularity and saving patterns.
- [ ] Compare individual and household aggregates carefully.
- [ ] Document confounders and limitations.
- [ ] Produce model comparison and research report.
- [ ] Avoid causal claims without an appropriate study design.

## 11. Security, Quality, and Deployment — Weeks 14–16

- [ ] Complete workspace-isolation test suite.
- [ ] Review role permissions and invitation flows.
- [ ] Review upload and export security.
- [ ] Add rate limits and secure headers.
- [ ] Add dependency and container vulnerability checks.
- [ ] Configure production secrets securely.
- [ ] Configure database backup and test restore.
- [ ] Add end-to-end tests for key user journeys.
- [ ] Add Docker production configuration.
- [ ] Deploy frontend and backend.
- [ ] Configure HTTPS and allowed origins.
- [ ] Write deployment and operations documentation.
- [ ] Record demo walkthrough and portfolio screenshots.

## 12. Acceptance Criteria

### MVP
- A user can create and access a personal workspace.
- An authorized user can create a household workspace and manage members.
- Transactions can be created manually and imported from CSV/XLSX.
- Import rows are previewed and validated before commit.
- Budgets and savings goals work with documented calculations.
- Dashboard metrics reconcile with source transactions.
- Unauthorized cross-workspace access is denied and tested.
- Both Indonesian and English UI are usable.

### Advanced
- Forecasting is compared with simple baselines using chronological backtesting.
- Anomaly flags can be reviewed and dismissed.
- Segmentation has documented feature definitions and evaluation.
- Model outputs include version, timestamp, and limitations.
- ML inference is integrated through tested API/service contracts.

### Research-grade
- Research questions and hypotheses are documented.
- Experiments are reproducible.
- Model comparisons and limitations are reported.
- Behavioral analyses distinguish association from causation.
- Findings are supported by documented data coverage and methodology.

## 13. Suggested GitHub Milestones

1. `M1 — Product Foundation`
2. `M2 — Financial Core`
3. `M3 — Import and Analytics`
4. `M4 — Predictive Intelligence`
5. `M5 — Behavioral Research`
6. `M6 — Production Release`

## 14. Definition of Done for Every Task

- Code reviewed.
- Tests added or updated.
- Input validation and authorization considered.
- Documentation updated.
- No secrets or private transaction data committed.
- Error and empty states handled.
- Acceptance criteria verified.
