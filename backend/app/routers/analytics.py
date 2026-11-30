"""Analytics endpoints. Every response carries period + currency metadata (API.md section 7)."""

import statistics
from datetime import date, timedelta
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy import Date, Integer, cast, func, select

from app.deps import Viewer
from app.errors import AppError
from app.models import Budget, Category, SavingsGoal, Transaction
from app.routers.planning import month_bounds
from app.services import TWO, goal_view, ratio, totals


class DecimalJSON(JSONResponse):
    """Money and percentages as 2-decimal strings, never floats (API.md section 1)."""

    def render(self, content) -> bytes:
        return super().render(
            jsonable_encoder(content, custom_encoder={Decimal: lambda d: str(d.quantize(TWO))})
        )


router = APIRouter(
    prefix="/workspaces/{workspace_id}/analytics", tags=["analytics"],
    default_response_class=DecimalJSON,
)

From = Annotated[date | None, Query(alias="from")]
To = Annotated[date | None, Query(alias="to")]


def _period(date_from: date | None, date_to: date | None) -> tuple[date, date]:
    """Defaults to the current calendar month."""
    today = date.today()
    start = date_from or today.replace(day=1)
    end = date_to or month_bounds(f"{start:%Y-%m}")[1]
    if end < start or (end - start).days > 366 * 5:
        raise AppError(422, "VALIDATION_ERROR")
    return start, end


def _meta(ctx, start: date, end: date) -> dict:
    return {"period": {"from": start, "to": end}, "currency_code": ctx.workspace.currency_code}


@router.get("/summary")
def summary(ctx: Viewer, date_from: From = None, date_to: To = None):
    start, end = _period(date_from, date_to)
    # Comparison period: the same number of days immediately before.
    span = (end - start).days + 1
    prev = totals(ctx.db, ctx.workspace.id, start - timedelta(days=span), start - timedelta(days=1))
    cur = totals(ctx.db, ctx.workspace.id, start, end)
    first, last = ctx.db.execute(
        select(func.min(Transaction.transaction_date), func.max(Transaction.transaction_date))
        .where(Transaction.workspace_id == ctx.workspace.id)
    ).one()
    return DecimalJSON({
        **_meta(ctx, start, end),
        **cur,
        # Data coverage: the range of dates the workspace has any transaction for (UI_UX.md 15).
        "coverage": {"first_transaction_date": first, "last_transaction_date": last},
        "previous": prev,
        "expense_change_pct": ratio(cur["total_expense"] - prev["total_expense"],
                                    prev["total_expense"]),
    })


def _bucket(d: date, group_by: str) -> date:
    if group_by == "month":
        return d.replace(day=1)
    if group_by == "week":
        return d - timedelta(days=d.weekday())
    return d


def _next(d: date, group_by: str) -> date:
    if group_by == "month":
        return (d.replace(day=28) + timedelta(days=4)).replace(day=1)
    return d + timedelta(days=7 if group_by == "week" else 1)


@router.get("/trends")
def trends(
    ctx: Viewer,
    date_from: From = None,
    date_to: To = None,
    group_by: Literal["day", "week", "month"] = "month",
):
    """One point per bucket. Buckets without any transaction have null values (a gap),
    not zero, so charts do not invent data."""
    today = date.today()
    start, end = _period(date_from or (today.replace(day=1) - timedelta(days=150)).replace(day=1),
                         date_to or today)
    t = Transaction
    bucket = cast(func.date_trunc(group_by, t.transaction_date), Date)
    rows = ctx.db.execute(
        select(bucket, t.transaction_type, func.sum(t.amount), func.count())
        .where(t.workspace_id == ctx.workspace.id, t.transaction_date.between(start, end),
               t.transaction_type != "transfer")
        .group_by(bucket, t.transaction_type)
    ).all()
    data: dict[date, dict] = {}
    for b, typ, amount, n in rows:
        p = data.setdefault(b, {"income": Decimal(0), "expense": Decimal(0), "transaction_count": 0})
        p[typ] = amount
        p["transaction_count"] += n
    points, b = [], _bucket(start, group_by)
    while b <= end:
        p = data.get(b)
        points.append({
            "period_start": b,
            "income": p["income"] if p else None,
            "expense": p["expense"] if p else None,
            "net_cash_flow": p["income"] - p["expense"] if p else None,
            "savings_rate": ratio(p["income"] - p["expense"], p["income"]) if p else None,
            "transaction_count": p["transaction_count"] if p else 0,
        })
        b = _next(b, group_by)
    return DecimalJSON({**_meta(ctx, start, end), "group_by": group_by, "points": points})


@router.get("/categories")
def categories(
    ctx: Viewer,
    date_from: From = None,
    date_to: To = None,
    transaction_type: Literal["income", "expense"] = "expense",
):
    start, end = _period(date_from, date_to)
    t, c = Transaction, Category
    rows = ctx.db.execute(
        select(c.id, c.name, c.system_key, func.sum(t.amount), func.count())
        .select_from(t)
        .outerjoin(c, c.id == t.category_id)
        .where(t.workspace_id == ctx.workspace.id, t.transaction_type == transaction_type,
               t.transaction_date.between(start, end))
        .group_by(c.id, c.name, c.system_key)
        .order_by(func.sum(t.amount).desc())
    ).all()
    total = sum((r[3] for r in rows), Decimal(0))
    return DecimalJSON({
        **_meta(ctx, start, end),
        "transaction_type": transaction_type,
        "total": total,
        "items": [
            {"category_id": cid, "name": name, "system_key": key, "amount": amt,
             "transaction_count": n, "share_pct": ratio(amt, total)}
            for cid, name, key, amt, n in rows
        ],
    })


@router.get("/budgets")
def budgets(ctx: Viewer, month: str | None = Query(None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$")):
    start, end = month_bounds(month or f"{date.today():%Y-%m}")
    t = Transaction
    spent_by_cat = dict(
        ctx.db.execute(
            select(t.category_id, func.sum(t.amount))
            .where(t.workspace_id == ctx.workspace.id, t.transaction_type == "expense",
                   t.transaction_date.between(start, end))
            .group_by(t.category_id)
        ).all()
    )
    overall_spent = sum(spent_by_cat.values(), Decimal(0))
    items = []
    for b in ctx.db.scalars(
        select(Budget).where(Budget.workspace_id == ctx.workspace.id, Budget.period_start == start)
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
    return DecimalJSON({**_meta(ctx, start, end), "items": items})


@router.get("/savings")
def savings(ctx: Viewer):
    today = date.today()
    goals = ctx.db.scalars(select(SavingsGoal).where(SavingsGoal.workspace_id == ctx.workspace.id))
    items = [
        {"goal_id": g.id, "name": g.name, "status": g.status, "target_amount": g.target_amount,
         "allocated": g.current_allocated_amount, "target_date": g.target_date,
         **goal_view(g, today)}
        for g in goals
    ]
    active = [i for i in items if i["status"] == "active"]
    return DecimalJSON({
        "currency_code": ctx.workspace.currency_code,
        "total_allocated": sum((i["allocated"] for i in items), Decimal(0)),
        "active_goals": len(active),
        "items": items,
    })


REGULARITY_MONTHS = 6
REGULARITY_MIN_MONTHS = 3


def _month_add(d: date, n: int) -> date:
    m = d.year * 12 + d.month - 1 + n
    return date(m // 12, m % 12 + 1, 1)


@router.get("/behavior")
def behavior(ctx: Viewer, date_from: From = None, date_to: To = None):
    """Descriptive spending timing and frequency (DATA_DICTIONARY.md section 5).
    Associations only; nothing here implies a cause."""
    start, end = _period(date_from, date_to)
    t, ws = Transaction, ctx.workspace.id
    exp = (t.workspace_id == ws, t.transaction_type == "expense",
           t.transaction_date.between(start, end))
    dow = cast(func.extract("isodow", t.transaction_date), Integer)  # 1 = Monday ... 7 = Sunday
    by = {d: (amt, n) for d, amt, n in ctx.db.execute(
        select(dow, func.sum(t.amount), func.count()).where(*exp).group_by(dow))}
    total = sum((a for a, _ in by.values()), Decimal(0))
    count = sum(n for _, n in by.values())
    active_days = ctx.db.scalar(select(func.count(func.distinct(t.transaction_date))).where(*exp))
    weekend = sum((by[d][0] for d in (6, 7) if d in by), Decimal(0))

    # Income regularity: coefficient of variation of monthly income over the last complete
    # months up to `to`. Months with no transaction at all are missing history (skipped);
    # months with activity but no income count as a true zero.
    last = min(end, date.today())
    if _month_add(last, 1) - timedelta(days=1) != last:
        last = last.replace(day=1) - timedelta(days=1)
    win_start = _month_add(last, 1 - REGULARITY_MONTHS)
    month = cast(func.date_trunc("month", t.transaction_date), Date)
    monthly = ctx.db.execute(
        select(month, func.coalesce(func.sum(t.amount).filter(t.transaction_type == "income"), 0))
        .where(t.workspace_id == ws, t.transaction_date.between(win_start, last),
               t.transaction_type != "transfer")
        .group_by(month)
    ).all()
    incomes = [Decimal(v) for _, v in monthly]
    mean = statistics.mean(incomes) if incomes else Decimal(0)
    enough = len(incomes) >= REGULARITY_MIN_MONTHS
    cv = (statistics.pstdev(incomes) / mean * 100).quantize(TWO) \
        if enough and mean > 0 else None

    return DecimalJSON({
        **_meta(ctx, start, end),
        "expense_total": total,
        "expense_count": count,
        "active_days": active_days,
        "average_expense": (total / count).quantize(TWO) if count else None,
        "average_daily_expense": (total / ((end - start).days + 1)).quantize(TWO),
        "weekend_expense_share": ratio(weekend, total),
        "weekdays": [
            {"iso_weekday": d, "amount": by.get(d, (Decimal(0), 0))[0],
             "transaction_count": by.get(d, (Decimal(0), 0))[1],
             "share_pct": ratio(by.get(d, (Decimal(0), 0))[0], total)}
            for d in range(1, 8)
        ],
        "income_regularity": {
            "window": {"from": win_start, "to": last},
            "months_observed": len(incomes),
            "status": "OK" if enough else "INSUFFICIENT_HISTORY",
            "coefficient_of_variation_pct": cv,  # lower = steadier; None without enough data
        },
    })
