"""Database models. See Documentation/DATABASE.md.

Tenant isolation: every financial row carries workspace_id, and references to
accounts/categories use composite FKs (id, workspace_id) so the database itself
rejects a transaction pointing at another workspace's account or category.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import BYTEA, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

Money = Numeric(18, 2)


def _pk() -> Mapped[uuid.UUID]:
    return mapped_column(primary_key=True, default=uuid.uuid4)


def _created() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


def _updated() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


def _in(col: str, *values: str) -> CheckConstraint:
    allowed = ",".join(f"'{v}'" for v in values)
    return CheckConstraint(f"{col} IN ({allowed})", name=f"ck_{col}")


class User(Base):
    __tablename__ = "users"
    __table_args__ = (_in("preferred_language", "id", "en"),)

    id: Mapped[uuid.UUID] = _pk()
    email: Mapped[str] = mapped_column(Text, unique=True)  # stored lowercased by the API
    password_hash: Mapped[str] = mapped_column(Text)
    display_name: Mapped[str | None] = mapped_column(Text)
    preferred_language: Mapped[str] = mapped_column(Text, server_default="id")
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
    # Bumped on logout: invalidates every access/refresh token issued before.
    token_version: Mapped[int] = mapped_column(server_default="0", default=0)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()


class Workspace(Base):
    __tablename__ = "workspaces"
    __table_args__ = (_in("workspace_type", "personal", "household"),)

    id: Mapped[uuid.UUID] = _pk()
    name: Mapped[str] = mapped_column(Text)
    workspace_type: Mapped[str] = mapped_column(Text)
    currency_code: Mapped[str] = mapped_column(CHAR(3), server_default="IDR")
    timezone: Mapped[str] = mapped_column(Text, server_default="Asia/Jakarta")
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()


class WorkspaceMember(Base):
    __tablename__ = "workspace_members"
    __table_args__ = (
        UniqueConstraint("workspace_id", "user_id"),
        _in("role", "owner", "admin", "member", "viewer"),
        _in("status", "invited", "active", "suspended"),
        Index("ix_members_user_status", "user_id", "status"),
    )

    id: Mapped[uuid.UUID] = _pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    role: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    joined_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = (
        UniqueConstraint("id", "workspace_id"),
        _in("account_type", "cash", "bank", "ewallet", "other"),
    )

    id: Mapped[uuid.UUID] = _pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(Text)
    account_type: Mapped[str] = mapped_column(Text)
    opening_balance: Mapped[Decimal] = mapped_column(Money, server_default="0")
    currency_code: Mapped[str] = mapped_column(CHAR(3))
    is_active: Mapped[bool] = mapped_column(server_default=text("true"), default=True)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()


class Category(Base):
    __tablename__ = "categories"
    __table_args__ = (
        UniqueConstraint("id", "workspace_id"),
        UniqueConstraint("id", "workspace_id", "transaction_type"),
        _in("transaction_type", "income", "expense"),
        Index(
            "uq_category_name",
            "workspace_id",
            "transaction_type",
            func.lower(text("name")),
            unique=True,
        ),
    )

    id: Mapped[uuid.UUID] = _pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(Text)
    transaction_type: Mapped[str] = mapped_column(Text)
    is_system: Mapped[bool] = mapped_column(server_default=text("false"), default=False)
    # Stable key for default categories so the UI can translate them; NULL for custom ones.
    system_key: Mapped[str | None] = mapped_column(String(40))
    created_at: Mapped[datetime] = _created()


class Transaction(Base):
    """Amounts are positive magnitudes; direction comes from transaction_type.

    A transfer is one row moving `amount` from account_id to to_account_id. It has
    no category and is never counted as income or expense (DATABASE.md section 5).
    """

    __tablename__ = "transactions"
    __table_args__ = (
        _in("transaction_type", "income", "expense", "transfer"),
        _in("source", "manual", "import"),
        CheckConstraint("amount > 0", name="ck_amount_positive"),
        CheckConstraint(
            "(transaction_type = 'transfer' AND to_account_id IS NOT NULL AND category_id IS NULL"
            " AND to_account_id <> account_id)"
            " OR (transaction_type <> 'transfer' AND to_account_id IS NULL)",
            name="ck_transfer_shape",
        ),
        ForeignKeyConstraint(["account_id", "workspace_id"], ["accounts.id", "accounts.workspace_id"]),
        ForeignKeyConstraint(
            ["to_account_id", "workspace_id"], ["accounts.id", "accounts.workspace_id"]
        ),
        # Category must belong to the same workspace AND match the transaction type.
        ForeignKeyConstraint(
            ["category_id", "workspace_id", "transaction_type"],
            ["categories.id", "categories.workspace_id", "categories.transaction_type"],
        ),
        Index("ix_tx_ws_date", "workspace_id", text("transaction_date DESC")),
        Index("ix_tx_ws_type_date", "workspace_id", "transaction_type", "transaction_date"),
        Index("ix_tx_account_date", "account_id", "transaction_date"),
        Index("ix_tx_category_date", "category_id", "transaction_date"),
    )

    id: Mapped[uuid.UUID] = _pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    account_id: Mapped[uuid.UUID]
    to_account_id: Mapped[uuid.UUID | None]
    category_id: Mapped[uuid.UUID | None]
    transaction_type: Mapped[str] = mapped_column(Text)
    amount: Mapped[Decimal] = mapped_column(Money)
    currency_code: Mapped[str] = mapped_column(CHAR(3))
    transaction_date: Mapped[date] = mapped_column(Date)
    description: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(Text, server_default="manual", default="manual")
    import_job_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("import_jobs.id", ondelete="SET NULL")
    )
    external_fingerprint: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()


class Budget(Base):
    __tablename__ = "budgets"
    __table_args__ = (
        CheckConstraint("amount >= 0", name="ck_budget_amount"),
        CheckConstraint("period_end >= period_start", name="ck_budget_period"),
        UniqueConstraint(
            "workspace_id", "category_id", "period_start", postgresql_nulls_not_distinct=True
        ),
        ForeignKeyConstraint(
            ["category_id", "workspace_id"], ["categories.id", "categories.workspace_id"],
            ondelete="CASCADE",
        ),
        Index("ix_budgets_ws_period", "workspace_id", "period_start"),
    )

    id: Mapped[uuid.UUID] = _pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    category_id: Mapped[uuid.UUID | None]  # NULL = overall budget
    period_start: Mapped[date] = mapped_column(Date)
    period_end: Mapped[date] = mapped_column(Date)
    amount: Mapped[Decimal] = mapped_column(Money)
    currency_code: Mapped[str] = mapped_column(CHAR(3))
    alert_threshold_pct: Mapped[int] = mapped_column(server_default="80", default=80)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()


class SavingsGoal(Base):
    __tablename__ = "savings_goals"
    __table_args__ = (
        UniqueConstraint("id", "workspace_id"),
        CheckConstraint("target_amount > 0", name="ck_goal_target"),
        _in("status", "active", "completed", "paused", "cancelled"),
        ForeignKeyConstraint(["account_id", "workspace_id"], ["accounts.id", "accounts.workspace_id"]),
    )

    id: Mapped[uuid.UUID] = _pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(Text)
    target_amount: Mapped[Decimal] = mapped_column(Money)
    current_allocated_amount: Mapped[Decimal] = mapped_column(Money, server_default="0", default=0)
    currency_code: Mapped[str] = mapped_column(CHAR(3))
    target_date: Mapped[date | None] = mapped_column(Date)
    account_id: Mapped[uuid.UUID | None]
    status: Mapped[str] = mapped_column(Text, server_default="active", default="active")
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()


class GoalContribution(Base):
    __tablename__ = "goal_contributions"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_contribution_amount"),
        ForeignKeyConstraint(
            ["goal_id", "workspace_id"], ["savings_goals.id", "savings_goals.workspace_id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(["account_id", "workspace_id"], ["accounts.id", "accounts.workspace_id"]),
    )

    id: Mapped[uuid.UUID] = _pk()
    goal_id: Mapped[uuid.UUID]
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    amount: Mapped[Decimal] = mapped_column(Money)
    contribution_date: Mapped[date] = mapped_column(Date)
    account_id: Mapped[uuid.UUID | None]
    note: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = _created()


class AuditEvent(Base):
    """Security-relevant events (SECURITY.md section 9). Never store descriptions or secrets."""

    __tablename__ = "audit_events"

    id: Mapped[uuid.UUID] = _pk()
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    workspace_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("workspaces.id", ondelete="SET NULL")
    )
    action: Mapped[str] = mapped_column(Text)
    target: Mapped[str | None] = mapped_column(Text)
    detail: Mapped[dict | None] = mapped_column(JSONB)
    request_id: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _created()


class ImportJob(Base):
    """One uploaded CSV/XLSX file moving through upload -> mapping -> preview -> commit.

    The file bytes live here (never in a public path) only until commit, cancel or expiry.
    """

    __tablename__ = "import_jobs"
    __table_args__ = (
        _in("status", "uploaded", "mapped", "previewed", "committed", "cancelled", "expired"),
        _in("file_type", "csv", "xlsx"),
        Index("ix_import_jobs_ws_created", "workspace_id", text("created_at DESC")),
    )

    id: Mapped[uuid.UUID] = _pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    uploaded_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    filename: Mapped[str] = mapped_column(Text)  # sanitized
    file_type: Mapped[str] = mapped_column(Text)
    file_hash: Mapped[str] = mapped_column(Text)
    file_data: Mapped[bytes | None] = mapped_column(BYTEA, deferred=True)
    sheets: Mapped[list | None] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(Text, default="uploaded")
    mapping: Mapped[dict | None] = mapped_column(JSONB)
    total_rows: Mapped[int] = mapped_column(default=0)
    ready_rows: Mapped[int] = mapped_column(default=0)
    invalid_rows: Mapped[int] = mapped_column(default=0)
    duplicate_rows: Mapped[int] = mapped_column(default=0)
    committed_rows: Mapped[int] = mapped_column(default=0)
    idempotency_key: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()
    committed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ImportRow(Base):
    """Staged, normalized row. Deleted after commit/cancel; only job counts are kept."""

    __tablename__ = "import_rows"
    __table_args__ = (
        _in("status", "ready", "invalid", "duplicate"),
        UniqueConstraint("job_id", "row_number"),
    )

    id: Mapped[uuid.UUID] = _pk()
    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("import_jobs.id", ondelete="CASCADE"))
    row_number: Mapped[int]  # 1-based row number in the source sheet
    payload: Mapped[dict] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(Text)
    errors: Mapped[list] = mapped_column(JSONB, default=list)
    warnings: Mapped[list] = mapped_column(JSONB, default=list)
    fingerprint: Mapped[str | None] = mapped_column(Text)
    duplicate_of: Mapped[str | None] = mapped_column(Text)  # "row:<n>" or "tx:<uuid>"


class ModelRun(Base):
    """One model execution for a workspace: what ran, on which window, and its output.
    Kept as history so any shown prediction can be traced to a model version and time."""

    __tablename__ = "model_runs"
    __table_args__ = (
        _in("task", "expense_forecast", "anomaly_scan"),
        Index("ix_model_runs_ws_task_created", "workspace_id", "task", text("created_at DESC")),
    )

    id: Mapped[uuid.UUID] = _pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    task: Mapped[str] = mapped_column(Text)
    model_name: Mapped[str | None] = mapped_column(Text)
    model_version: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)  # OK | INSUFFICIENT_HISTORY
    as_of: Mapped[date] = mapped_column(Date)
    result: Mapped[dict] = mapped_column(JSONB)  # metrics, window, value; never raw features
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = _created()


class AnomalyFlag(Base):
    """An expense flagged as unusually high for its category, awaiting user review."""

    __tablename__ = "anomaly_flags"
    __table_args__ = (
        _in("review_status", "open", "confirmed", "dismissed"),
        UniqueConstraint("transaction_id"),  # re-scans never duplicate or reopen a flag
        Index("ix_anomaly_flags_ws_status", "workspace_id", "review_status"),
    )

    id: Mapped[uuid.UUID] = _pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    transaction_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("transactions.id", ondelete="CASCADE"))
    score: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    typical_amount: Mapped[Decimal] = mapped_column(Money)
    reference_count: Mapped[int]
    model_version: Mapped[str] = mapped_column(Text)
    review_status: Mapped[str] = mapped_column(Text, default="open")
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _created()


class InsightFeedback(Base):
    """A workspace's reaction to one rule-based insight, keyed by the insight's stable key
    ("<rule>:<YYYY-MM>:<subject>"). Insights themselves are recomputed, never stored."""

    __tablename__ = "insight_feedback"
    __table_args__ = (
        _in("feedback", "useful", "not_useful", "dismissed"),
        UniqueConstraint("workspace_id", "insight_key"),
    )

    id: Mapped[uuid.UUID] = _pk()
    workspace_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    insight_key: Mapped[str] = mapped_column(Text)
    rule: Mapped[str] = mapped_column(Text)  # kept separately for usefulness-by-rule analysis
    feedback: Mapped[str] = mapped_column(Text)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = _updated()
