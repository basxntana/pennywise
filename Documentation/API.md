# PENNYWISE — API Specification

**Version:** 1.0  
**Base path:** `/api/v1`  
**Protocol:** HTTPS REST + JSON  
**Authentication:** Bearer access token or secure session strategy, finalized during implementation

## 1. API Conventions

- JSON request and response bodies, except file upload.
- UUID identifiers.
- ISO 8601 timestamps and `YYYY-MM-DD` transaction dates.
- Monetary values serialized as decimal strings to avoid floating-point ambiguity.
- Every workspace-scoped endpoint checks active membership and role.
- Pagination uses `limit` and `cursor` or `page`; choose one convention consistently.
- Errors use a stable machine-readable code and localized message.

Example error:
```json
{
  "error": {
    "code": "WORKSPACE_FORBIDDEN",
    "message": "You do not have access to this workspace.",
    "request_id": "correlation-id"
  }
}
```

## 2. Authentication

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/auth/register` | Create user |
| POST | `/auth/login` | Authenticate |
| POST | `/auth/logout` | End session |
| POST | `/auth/refresh` | Refresh credentials |
| GET | `/users/me` | Current profile |
| PATCH | `/users/me` | Update profile/preferences |
| DELETE | `/users/me` | Delete account (body `{"password"}`) |

Implementation notes:

- Register, login and refresh return `{"access_token"}` in the body and set the refresh token
  as cookie `pw_refresh` (`HttpOnly`, `SameSite=Strict`, `Path=/api/v1/auth`, `Secure` unless
  `COOKIE_SECURE=false`). The client keeps the access token in memory only.
- `refresh` and `logout` are authenticated by that cookie and require the header
  `X-Requested-With` (CSRF guard); without it they return `403 CSRF_REJECTED`. `logout`
  revokes every session of the user and always clears the cookie.
- `DELETE /users/me` re-checks the password (`403 WRONG_PASSWORD`). Workspaces where the user
  is the only member are deleted with their data; shared-workspace memberships are removed and
  the user row is anonymized (email, name and password removed) so shared records keep a valid
  author. Owning a workspace that still has other members returns `409 OWNS_SHARED_WORKSPACE`.

## 3. Workspaces and Members

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/workspaces` | List user's workspaces |
| POST | `/workspaces` | Create personal/household workspace |
| GET | `/workspaces/{workspace_id}` | Workspace detail |
| PATCH | `/workspaces/{workspace_id}` | Update workspace |
| GET | `/workspaces/{workspace_id}/members` | List members |
| POST | `/workspaces/{workspace_id}/invitations` | Invite member |
| PATCH | `/workspaces/{workspace_id}/members/{member_id}` | Change role/status |
| DELETE | `/workspaces/{workspace_id}/members/{member_id}` | Remove member |

Role rules must be enforced server-side. Only authorized owner/admin roles may manage members; ownership transfer should be a dedicated workflow.

## 4. Accounts, Categories, Transactions

| Method | Endpoint | Purpose |
|---|---|---|
| GET/POST | `/workspaces/{id}/accounts` | List/create accounts |
| GET/PATCH/DELETE | `/workspaces/{id}/accounts/{account_id}` | Account operations |
| GET/POST | `/workspaces/{id}/categories` | List/create categories |
| PATCH/DELETE | `/workspaces/{id}/categories/{category_id}` | Category operations |
| GET/POST | `/workspaces/{id}/transactions` | List/create transactions |
| GET/PATCH/DELETE | `/workspaces/{id}/transactions/{transaction_id}` | Transaction operations |

### Create transaction example
```json
{
  "account_id": "uuid",
  "category_id": "uuid",
  "transaction_type": "expense",
  "amount": "45000.00",
  "currency_code": "IDR",
  "transaction_date": "2026-11-30",
  "description": "Lunch",
  "notes": null
}
```

Response includes canonical transaction ID, workspace ID, normalized fields, source, and timestamps.

## 5. Import API

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/workspaces/{id}/imports` | Upload CSV/XLSX |
| GET | `/workspaces/{id}/imports/{job_id}` | Import job status |
| POST | `/workspaces/{id}/imports/{job_id}/mapping` | Save column mapping |
| POST | `/workspaces/{id}/imports/{job_id}/preview` | Validate and preview |
| POST | `/workspaces/{id}/imports/{job_id}/commit` | Commit accepted rows |
| GET | `/workspaces/{id}/imports/{job_id}/errors` | Row-level errors |

Import commit should require an explicit confirmation and an idempotency key. Repeated commit requests must not duplicate transactions.

### Import flow
```mermaid
sequenceDiagram
    participant UI
    participant API
    participant Parser
    participant DB
    UI->>API: Upload file
    API->>Parser: Validate and parse
    Parser-->>API: Staged rows
    API->>DB: Save import job and staging results
    API-->>UI: Preview and errors
    UI->>API: Confirm commit
    API->>DB: Commit accepted rows
    API-->>UI: Import summary
```

## 6. Budgets and Savings Goals

| Method | Endpoint | Purpose |
|---|---|---|
| GET/POST | `/workspaces/{id}/budgets` | List/create budgets |
| PATCH/DELETE | `/workspaces/{id}/budgets/{budget_id}` | Update/delete budget |
| GET/POST | `/workspaces/{id}/goals` | List/create goals |
| PATCH/DELETE | `/workspaces/{id}/goals/{goal_id}` | Update/delete goal |
| POST | `/workspaces/{id}/goals/{goal_id}/contributions` | Add contribution |
| GET | `/workspaces/{id}/goals/{goal_id}/contributions` | Contribution history |

## 7. Analytics API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/workspaces/{id}/analytics/summary` | Income, expense, net flow |
| GET | `/workspaces/{id}/analytics/trends` | Period trend |
| GET | `/workspaces/{id}/analytics/categories` | Category breakdown |
| GET | `/workspaces/{id}/analytics/budgets` | Budget utilization |
| GET | `/workspaces/{id}/analytics/savings` | Savings indicators |
| GET | `/workspaces/{id}/analytics/behavior` | Behavioral summaries |

Common query parameters:
- `from`: inclusive start date.
- `to`: inclusive end date.
- `group_by`: day, week, month, category.
- `currency`: workspace currency unless explicitly supported otherwise.

Every response should include period and currency metadata.

## 8. Insights and Machine Learning API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/workspaces/{id}/insights` | List explainable insights |
| POST | `/workspaces/{id}/insights/{insight_id}/feedback` | Dismiss/mark useful |
| GET | `/workspaces/{id}/ml/forecast` | Expense forecast |
| POST | `/workspaces/{id}/ml/forecast/run` | Request forecast generation |
| POST | `/workspaces/{id}/ml/anomalies/run` | Scan the last 90 days for unusual expenses |
| GET | `/workspaces/{id}/ml/anomalies` | List anomaly flags (`?status=open\|confirmed\|dismissed`) |
| POST | `/workspaces/{id}/ml/anomalies/{flag_id}/feedback` | Review flag |
| GET | `/workspaces/{id}/ml/segments` | Spending segment result |

ML responses should include:
- `task`
- `generated_at`
- `model_name`
- `model_version`
- `target_period`
- `value` and `currency_code`, where relevant
- `baseline_metric` / evaluation metadata where appropriate
- `limitations` or `data_sufficiency` status

Do not return a prediction when the history is insufficient; return a clear status such as `INSUFFICIENT_HISTORY`.

Implemented (M4): forecasts and scans run synchronously and are stored in `model_runs`;
`GET /ml/forecast` returns the latest run (`status: NOT_RUN` before the first one, `stale: true`
once its target month has passed). `limitations` is a list of codes the client translates:
`VALIDATED_ON_SYNTHETIC_DATA`, `INTERVAL_APPROXIMATE`, `SHORT_HISTORY`, `NOT_BETTER_THAN_NAIVE`.
Model choice and evaluation: `data-science/experiments/results/report.md`. `/ml/segments` is intentionally not built:
segmenting needs a population of real users' data, which requires consent (SECURITY.md 7);
segmentation is a research experiment on synthetic data instead.

Insights (`GET /insights?month=YYYY-MM`) are recomputed from the ledger on every read by the
rules in `pennywise_ml.recommendation`; each item has a stable `key`
(`<rule>:<YYYY-MM>:<subject>`), `rule`, `severity`, `kind`, `params` (the evidence) and
`partial_month`. `POST /insights/{key}/feedback` with `useful | not_useful | dismissed`
(or `null` to clear); the latter two hide the insight.

## 9. Export API

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/workspaces/{id}/exports` | CSV of transactions (`date_from`/`date_to`), returned directly |

Exports must be authorized and short-lived. Do not expose public permanent file URLs.

## 10. Validation and Status Codes

- `200`: successful read/update.
- `201`: resource created.
- `202`: asynchronous job accepted.
- `204`: successful deletion with no body.
- `400`: malformed request.
- `401`: unauthenticated.
- `403`: unauthorized workspace/role.
- `404`: resource not found or intentionally concealed.
- `409`: duplicate/conflict/state conflict.
- `413`: upload too large.
- `422`: schema or row validation failure.
- `429`: rate limit exceeded.

## 11. API Documentation and Versioning

- Generate OpenAPI documentation from FastAPI schemas.
- Keep breaking changes under a new major API path.
- Include example requests, response schemas, error codes, and role requirements.
- Test authorization for every workspace-scoped route.
