"""Workspace setup and financial calculations (DATABASE.md section 5, DATA_DICTIONARY.md section 4).

Rules:
- Transfers are excluded from income and expense totals.
- Refunds are recorded as income in the "Refund" category; historic expenses are never rewritten.
- Ratios are None (undefined) when the denominator is <= 0, never silently 0.
"""

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models import (
    Account,
    Budget,
    Category,
    SavingsGoal,
    Transaction,
    Workspace,
    WorkspaceMember,
)

DEFAULT_CATEGORIES = {
    "expense": [
        ("housing", "Housing"),
        ("food", "Food & Groceries"),
        ("transportation", "Transportation"),
        ("utilities", "Utilities"),
        ("health", "Health"),
        ("education", "Education"),
        ("family", "Family"),
        ("communication", "Communication"),
        ("entertainment", "Entertainment"),
        ("shopping", "Shopping"),
        ("debt_payment", "Debt Payment"),
        ("other_expense", "Other"),
    ],
    "income": [
        ("salary", "Salary"),
        ("allowance", "Allowance"),
        ("freelance", "Freelance"),
        ("business", "Business"),
        ("gift", "Gift"),
        ("refund", "Refund"),
        ("other_income", "Other"),
    ],
}

TWO = Decimal("0.01")


def create_workspace(
    db: Session, owner_id: uuid.UUID, name: str, workspace_type: str, currency: str = "IDR",
    timezone: str = "Asia/Jakarta",
) -> Workspace:
    ws = Workspace(
        name=name, workspace_type=workspace_type, currency_code=currency, timezone=timezone,
        created_by=owner_id,
    )
    db.add(ws)
    db.flush()
    db.add(
        WorkspaceMember(
            workspace_id=ws.id, user_id=owner_id, role="owner", status="active",
            joined_at=datetime.now(UTC),
        )
    )
    for tx_type, items in DEFAULT_CATEGORIES.items():
        for key, label in items:
            db.add(
                Category(
                    workspace_id=ws.id, name=label, transaction_type=tx_type, is_system=True,
                    system_key=key,
                )
            )
    return ws


def ratio(num: Decimal, den: Decimal) -> Decimal | None:
    return (num / den * 100).quantize(TWO) if den > 0 else None


def account_balances(db: Session, workspace_id: uuid.UUID) -> dict[uuid.UUID, Decimal]:
    """opening + income - expense - transfers out + transfers in, per account."""
    t = Transaction
    out_delta = (
        select(
            t.account_id.label("acc"),
            func.sum(
                case(
                    (t.transaction_type == "income", t.amount),
                    else_=-t.amount,  # expense and transfer-out both leave the account
                )
            ).label("d"),
        )
        .where(t.workspace_id == workspace_id)
        .group_by(t.account_id)
    )
    in_delta = (
        select(t.to_account_id.label("acc"), func.sum(t.amount).label("d"))
        .where(t.workspace_id == workspace_id, t.transaction_type == "transfer")
        .group_by(t.to_account_id)
    )
    balances = {
        a.id: a.opening_balance
        for a in db.scalars(select(Account).where(Account.workspace_id == workspace_id))
    }
    for acc, d in [*db.execute(out_delta), *db.execute(in_delta)]:
        balances[acc] += d
    return balances


def totals(db: Session, workspace_id: uuid.UUID, start: date, end: date) -> dict:
    t = Transaction
    rows = db.execute(
        select(t.transaction_type, func.sum(t.amount), func.count())
        .where(
            t.workspace_id == workspace_id,
            t.transaction_date.between(start, end),
            t.transaction_type != "transfer",
        )
        .group_by(t.transaction_type)
    ).all()
    by = {r[0]: (r[1], r[2]) for r in rows}
    income = by.get("income", (Decimal(0), 0))[0]
    expense = by.get("expense", (Decimal(0), 0))[0]
    return {
        "total_income": income,
        "total_expense": expense,
        "net_cash_flow": income - expense,
        "savings_rate": ratio(income - expense, income),
        "expense_to_income_ratio": ratio(expense, income),
        "transaction_count": sum(c for _, c in by.values()),
    }


def months_between(start: date, end: date) -> int:
    """Whole calendar months from start's month to end's month, inclusive of the end month."""
    return (end.year - start.year) * 12 + end.month - start.month + 1


def goal_view(goal: SavingsGoal, today: date) -> dict:
    remaining = max(goal.target_amount - goal.current_allocated_amount, Decimal(0))
    required = None
    if goal.target_date and goal.status == "active" and remaining > 0:
        months = months_between(today, goal.target_date) if goal.target_date >= today else 0
        # Past-due goals report the full remaining amount as due now.
        required = (remaining / max(months, 1)).quantize(TWO)
    return {
        "progress_pct": ratio(goal.current_allocated_amount, goal.target_amount),
        "required_monthly_contribution": required,
    }


def category_belongs(db: Session, workspace_id: uuid.UUID, category_id, tx_type: str) -> bool:
    return bool(
        db.scalar(
            select(Category.id).where(
                Category.id == category_id,
                Category.workspace_id == workspace_id,
                Category.transaction_type == tx_type,
            )
        )
    )


def account_belongs(db: Session, workspace_id: uuid.UUID, account_id) -> bool:
    return bool(
        db.scalar(
            select(Account.id).where(Account.id == account_id, Account.workspace_id == workspace_id)
        )
    )


def budget_usage(db: Session, workspace_id: uuid.UUID, start: date, end: date) -> list[dict]:
    """Utilization of each budget for the month starting at `start`."""
    t = Transaction
    spent_by_cat = dict(
        db.execute(
            select(t.category_id, func.sum(t.amount))
            .where(t.workspace_id == workspace_id, t.transaction_type == "expense",
                   t.transaction_date.between(start, end))
            .group_by(t.category_id)
        ).all()
    )
    overall_spent = sum(spent_by_cat.values(), Decimal(0))
    items = []
    for b in db.scalars(
        select(Budget).where(Budget.workspace_id == workspace_id, Budget.period_start == start)
    ):
        used = spent_by_cat.get(b.category_id, Decimal(0)) if b.category_id else overall_spent
        util = ratio(used, b.amount)  # None when the budget is zero
        status = ("exceeded" if used > b.amount else
                  "approaching" if util is not None and util >= b.alert_threshold_pct else "safe")
        items.append({
            "budget_id": b.id, "category_id": b.category_id, "amount": b.amount, "used": used,
            "remaining": b.amount - used, "utilization_pct": util,
            "alert_threshold_pct": b.alert_threshold_pct, "status": status,
        })
    return items
