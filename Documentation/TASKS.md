# PENNYWISE — Implementation Tasks

**Version:** 1.0  
**Planning horizon:** 16 weeks (indicative)  
**Approach:** incremental delivery; finish and test each vertical slice

## 1. Project Setup and Governance

- [x] Create GitHub repository and branch protection. (main requires all five CI jobs; no force-push or deletion)
- [x] Add README, license decision, contribution notes, and `.gitignore`.
- [x] Add issue templates and milestone labels. (templates in .github/; labels and milestones M1–M6 on GitHub)
- [x] Define code formatting, linting, and type-checking.
- [x] Configure environment variables and `.env.example`.
- [x] Add Docker Compose for local frontend, backend, and PostgreSQL. (built and smoke-tested in CI)
- [x] Establish database migration workflow.

## 2. Product and UX Foundation — Weeks 1–2

- [x] Finalize MVP scope and acceptance criteria.
- [x] Define personal and household workspace journeys.
- [x] Define roles and permission matrix.
- [ ] Create bilingual terminology glossary. (terms live in the i18n dictionaries; no separate glossary)
- [ ] Design responsive navigation and dashboard wireframes. (built directly from UI_UX.md; no separate wireframes)
- [x] Design transaction form and import wizard.
- [x] Design empty, loading, error, and insufficient-data states.
- [x] Review accessibility and mobile layouts.

## 3. Backend Foundation — Weeks 2–4

- [x] Initialize FastAPI application.
- [x] Configure SQLAlchemy and Alembic.
- [x] Create PostgreSQL development database.
- [x] Implement user registration and authentication.
- [x] Implement user preferences and language setting.
- [x] Implement workspace creation and listing.
- [x] Implement membership and role authorization.
- [x] Add request validation and consistent error responses.
- [x] Add structured logging with sensitive-field redaction. (request logs carry no bodies, tokens or query strings)
- [x] Add unit and integration test setup.

## 4. Core Financial Features — Weeks 4–6

- [x] Implement account CRUD.
- [x] Implement default and custom categories.
- [x] Implement transaction CRUD.
- [x] Implement transfer representation and validation.
- [x] Implement transaction filtering, search, and pagination.
- [x] Implement budget CRUD.
- [x] Implement savings goals and explicit contributions.
- [x] Document financial calculation rules.
- [x] Add tests for totals, refunds, transfers, and date boundaries.

## 5. CSV/XLSX Import — Weeks 5–7

- [x] Define supported CSV encodings and delimiters.
- [x] Implement XLSX sheet selection and parsing.
- [x] Add file size, row count, and format limits.
- [x] Implement column mapping UI/API.
- [x] Implement date and decimal normalization.
- [x] Implement row-level validation and error codes.
- [x] Implement duplicate fingerprint generation.
- [x] Implement preview and explicit commit.
- [x] Add idempotency protection to import commit.
- [x] Add temporary-file cleanup.
- [x] Test malformed, oversized, duplicate, and formula-injection cases.

## 6. Frontend and Localization — Weeks 3–7

- [x] Initialize React and TypeScript application.
- [x] Configure routing and API client.
- [x] Implement registration/login screens.
- [x] Implement workspace switcher.
- [x] Implement account and category screens.
- [x] Implement transaction list and form.
- [x] Implement CSV/XLSX import wizard.
- [x] Implement budget and savings-goal screens.
- [x] Implement Indonesian and English dictionaries.
- [x] Implement responsive states and accessible controls.

## 7. Analytics — Weeks 7–8

- [x] Implement income, expense, and net cash-flow aggregations.
- [x] Implement savings-rate definition and edge cases.
- [x] Implement category distribution.
- [x] Implement budget utilization.
- [x] Implement month-over-month comparisons.
- [x] Implement trend and time-series endpoints.
- [x] Build dashboard charts and filters.
- [x] Validate dashboard outputs against SQL fixtures.
- [x] Add data coverage and empty-state messaging.

## 8. Data Science Foundations — Weeks 8–10

- [x] Define synthetic user/workspace scenarios.
- [x] Build synthetic transaction generator.
- [x] Create data dictionary and feature specifications.
- [x] Create EDA notebook.
- [x] Profile missingness, duplicates, outliers, and category consistency.
- [x] Build reusable preprocessing modules.
- [x] Create time-based dataset split utilities.
- [x] Establish reproducible experiment configuration.

## 9. Advanced ML — Weeks 10–12

- [x] Build naive expense forecasting baseline.
- [x] Evaluate moving-average and regression baselines.
- [x] Evaluate Random Forest/XGBoost candidates.
- [x] Implement rolling-origin backtesting.
- [x] Implement Isolation Forest anomaly experiment.
- [x] Implement statistical anomaly baseline.
- [x] Implement K-Means segmentation experiment.
- [x] Evaluate cluster stability and interpretability.
- [x] Persist model metadata and metrics.
- [x] Add model eligibility/data-sufficiency checks.
- [x] Integrate inference through backend service interfaces.

## 10. Insights and Research — Weeks 12–14

- [x] Implement explainable rule-based insights.
- [x] Implement budget and savings recommendations.
- [x] Add user feedback for insight usefulness.
- [x] Define behavioral research questions and hypotheses. (synthetic data: data-science/research/results/report.md)
- [x] Analyze spending timing and frequency. (synthetic data: data-science/research/results/report.md)
- [x] Analyze income regularity and saving patterns. (synthetic data: data-science/research/results/report.md)
- [x] Compare individual and household aggregates carefully. (synthetic data: data-science/research/results/report.md)
- [x] Document confounders and limitations. (synthetic data: data-science/research/results/report.md)
- [x] Produce model comparison and research report. (synthetic data: data-science/research/results/report.md)
- [x] Avoid causal claims without an appropriate study design. (applied in notebook and report wording)

## 11. Security, Quality, and Deployment — Weeks 14–16

- [x] Complete workspace-isolation test suite.
- [x] Review role permissions and invitation flows.
- [x] Review upload and export security.
- [x] Add rate limits and secure headers.
- [x] Add dependency and container vulnerability checks. (ops/audit_deps.sh and Trivy, both in CI)
- [ ] Configure production secrets securely.
- [x] Configure database backup and test restore.
- [x] Add end-to-end tests for key user journeys.
- [x] Add Docker production configuration. (built, smoke-tested and scanned in CI)
- [ ] Deploy frontend and backend.
- [ ] Configure HTTPS and allowed origins.
- [ ] Write deployment and operations documentation. (operations done: OPERATIONS.md; deployment pending)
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
