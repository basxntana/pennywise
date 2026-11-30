# PENNYWISE — Security and Privacy Requirements

**Version:** 1.0  
**Scope:** Web application, API, database, imports, analytics, and ML workflows

## 1. Security Objectives

- Protect financial records from unauthorized access.
- Ensure strict separation between personal and household workspaces.
- Prevent malicious or malformed file imports.
- Protect credentials, tokens, and secrets.
- Minimize collection and retention of personal data.
- Make sensitive operations auditable.
- Communicate ML limitations without presenting outputs as financial certainty.

## 2. Threat Model

| Asset | Threat | Required control |
|---|---|---|
| User credentials | Credential theft, brute force | Strong password hashing, rate limits, secure auth |
| Transactions | Cross-tenant data exposure | Workspace authorization, tenant-scoped queries, tests |
| Household membership | Unauthorized access escalation | Role checks, invitation controls, audit events |
| Import files | Malicious files, parser abuse | File limits, signature checks, safe parsers, staging |
| Database | Injection, data exfiltration | Parameterized queries, least privilege, backups |
| API tokens | Theft/replay | Secure storage, expiry, rotation/revocation |
| ML outputs | Misleading or overconfident claims | Evaluation, provenance, limitations |
| Logs | Sensitive data leakage | Redaction and minimal logging |

## 3. Authentication

- Hash passwords with Argon2id or an appropriately configured bcrypt implementation.
- Never store plaintext passwords or reversible password encryption.
- Use short-lived access credentials and a controlled refresh/session strategy.
- If using cookies, set `HttpOnly`, `Secure`, and appropriate `SameSite` attributes.
- Protect state-changing cookie-authenticated requests against CSRF.
- Rate-limit registration, login, password reset, and invitation endpoints.
- Provide session revocation and logout behavior.
- Avoid revealing whether an email address exists during authentication flows.

## 4. Authorization and Workspace Isolation

- Deny access by default.
- Resolve workspace membership from the authenticated identity on every request.
- Never trust a `workspace_id` supplied by the client without checking membership and role.
- Check resource ownership through workspace-scoped queries.
- Define role permissions explicitly:
  - `owner`: full workspace control, including ownership transfer/deletion.
  - `admin`: manage workspace records and members, subject to policy.
  - `member`: create and manage permitted financial records.
  - `viewer`: read-only access.
- Add automated tests for cross-workspace reads, writes, updates, deletes, imports, and exports.
- Consider PostgreSQL Row-Level Security as defense in depth; it does not replace backend authorization.

## 5. File Import Security

- Accept only supported CSV and XLSX formats.
- Validate file extension, MIME type, and file signature where possible.
- Enforce file-size, row-count, sheet-count, and processing-time limits.
- Parse files in a constrained process where feasible.
- Never execute macros, formulas, scripts, or embedded content.
- Treat all cell values as untrusted input.
- Neutralize spreadsheet formula injection in exported CSV values (e.g. values beginning with `=`, `+`, `-`, or `@` where applicable).
- Store uploads outside public web roots with random internal names.
- Use staging and preview before committing records.
- Delete temporary uploads according to a documented retention period.
- Do not include uploaded file contents in application logs.

## 6. Application and Database Security

- Use HTTPS in all deployed environments.
- Validate and normalize all input with typed schemas.
- Use parameterized queries/ORM APIs; do not concatenate SQL from user input.
- Apply least-privilege database roles.
- Keep dependencies updated and scan for known vulnerabilities.
- Use secure CORS allowlists.
- Apply security headers and appropriate content security policy.
- Keep secrets outside source control and rotate exposed credentials.
- Back up the database and periodically test restoration.
- Use migrations with review and rollback planning.

## 7. Data Privacy

- Collect only information needed for finance management and analytics.
- Avoid collecting bank login credentials, government identifiers, or unnecessary personal details.
- Explain what data is stored and why.
- Provide data export and deletion workflows.
- Use anonymized or pseudonymized data for research where appropriate.
- Do not use private user transactions for model training without a clear lawful basis, transparent notice, and required consent.
- Define retention periods for transactions, import staging, audit records, exports, and model artifacts.
- Restrict internal access to production financial data.

## 8. ML and Recommendation Safety

- Predictions are estimates, not guarantees.
- Show data coverage, forecast horizon, model version, and limitations.
- Do not make creditworthiness, fraud, or mental/personality judgments.
- Anomaly flags are prompts for user review, not fraud declarations.
- Recommendations must be explainable and optional.
- Do not recommend reducing essential expenses without context.
- Avoid training/evaluating on leaked future information.
- Monitor model error and drift before presenting results as reliable.

## 9. Audit Events

Record security-relevant events such as:
- Login success/failure and session revocation.
- Workspace creation and membership changes.
- Role changes and ownership transfer.
- Bulk imports and exports.
- Sensitive account/workspace deletion actions.

Audit logs should record actor, action, target, timestamp, and request correlation ID. Avoid copying transaction descriptions or secrets into audit logs.

## 10. Incident Response

1. Identify and triage the incident.
2. Contain affected credentials, sessions, endpoints, or data access.
3. Preserve relevant logs and evidence.
4. Assess data exposure and affected users.
5. Remediate the root cause.
6. Restore from verified backups if needed.
7. Notify affected parties and authorities where legally required.
8. Document lessons and preventive actions.

## 11. Security Checklist

- [ ] Authentication and password hashing configured.
- [ ] Workspace role matrix implemented.
- [ ] Cross-tenant authorization tests pass.
- [ ] Upload limits and parser validation enabled.
- [ ] Temporary file cleanup implemented.
- [ ] Secrets excluded from Git.
- [ ] HTTPS and secure headers enabled.
- [ ] Rate limiting enabled on sensitive endpoints.
- [ ] Logs redact sensitive information.
- [ ] Backup and restore tested.
- [ ] Export/deletion workflows reviewed.
- [ ] ML outputs include limitations and provenance.
