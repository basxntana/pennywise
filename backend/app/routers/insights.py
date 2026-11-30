"""Explainable rule-based insights (API.md section 8, PRD FR-10).

This router aggregates the month's numbers; the rules themselves live in
`pennywise_ml.recommendation`. Insights are recomputed on every read (so they always match
the ledger) and only the user's feedback is stored.
"""

import re
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Query
from pennywise_ml.recommendation import generate_recommendations
from pydantic import BaseModel
from sqlalchemy import func, select

from app.deps import Ctx, Viewer, Writer
from app.errors import AppError
from app.models import Category, InsightFeedback, SavingsGoal, Transaction
from app.routers.analytics import DecimalJSON
from app.routers.planning import month_bounds
from app.services import budget_usage, goal_view, totals

router = APIRouter(prefix="/workspaces/{workspace_id}/insights", tags=["insights"])

RULES = ("category_change", "budget_exceeded", "budget_pace", "negative_net", "goal_gap",
         "suggest_budget")
KEY = re.compile(rf"^({'|'.join(RULES)}):\d{{4}}-\d{{2}}:[\w-]{{1,64}}$")
HIDDEN = ("dismissed", "not_useful")
Month = Query(None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$")


def _prev_month(d: date) -> date:
    return (d - timedelta(days=1)).replace(day=1)


def _by_category(ctx: Ctx, start: date, end: date) -> dict:
    t = Transaction
    return dict(ctx.db.execute(
        select(t.category_id, func.sum(t.amount))
        .where(t.workspace_id == ctx.workspace.id, t.transaction_type == "expense",
               t.transaction_date.between(start, end))
        .group_by(t.category_id)
    ).all())


def _metrics(ctx: Ctx, month: str) -> tuple[dict, list, list]:
    start, end = month_bounds(month)
    today = date.today()
    days_in_month = (end - start).days + 1
    days = days_in_month if end < today else max(0, (today - start).days + 1)
    cur_end = start + timedelta(days=max(days, 1) - 1)
    # Previous month over the same days, so a month in progress is compared fairly.
    pstart = _prev_month(start)
    pend = min(pstart + timedelta(days=max(days, 1) - 1), start - timedelta(days=1))
    cur, prev = totals(ctx.db, ctx.workspace.id, start, cur_end), totals(
        ctx.db, ctx.workspace.id, pstart, pend)

    # Three complete months before this one: averages only when none of them is empty
    # (an empty month is missing history, not a zero month).
    w0, hist_end = _prev_month(_prev_month(pstart)), start - timedelta(days=1)
    t = Transaction
    active_months = ctx.db.scalar(
        select(func.count(func.distinct(func.date_trunc("month", t.transaction_date))))
        .where(t.workspace_id == ctx.workspace.id, t.transaction_date.between(w0, hist_end)))
    full = active_months == 3
    hist = totals(ctx.db, ctx.workspace.id, w0, hist_end) if full else None
    avg_cat = _by_category(ctx, w0, hist_end) if full else {}

    cur_cat, prev_cat = _by_category(ctx, start, cur_end), _by_category(ctx, pstart, pend)
    cats = {c.id: c for c in ctx.db.scalars(select(Category).where(
        Category.workspace_id == ctx.workspace.id, Category.transaction_type == "expense"))}
    zero = Decimal(0)
    categories = [{
        "id": str(cid), "name": c.name, "system_key": c.system_key,
        "current": cur_cat.get(cid, zero), "previous": prev_cat.get(cid, zero),
        "avg_3m": (avg_cat[cid] / 3).quantize(Decimal("0.01")) if cid in avg_cat else None,
    } for cid, c in cats.items()]

    def cat_ref(cid):
        c = cats.get(cid)
        return {"id": str(cid), "name": c.name, "system_key": c.system_key} if c else None

    budgets = [{**b, "budget_id": str(b["budget_id"]),
                "category_id": str(b["category_id"]) if b["category_id"] else None,
                "category": cat_ref(b["category_id"])}
               for b in budget_usage(ctx.db, ctx.workspace.id, start, end)]
    goals = [{"id": str(g.id), "name": g.name, "target_date": g.target_date,
              **goal_view(g, today)}
             for g in ctx.db.scalars(select(SavingsGoal).where(
                 SavingsGoal.workspace_id == ctx.workspace.id, SavingsGoal.status == "active"))]
    metrics = {
        "month": month, "days_elapsed": days, "days_in_month": days_in_month,
        "income": cur["total_income"], "expense": cur["total_expense"],
        "prev_income": prev["total_income"], "prev_expense": prev["total_expense"],
        "categories": categories,
        "avg_net_3m": (hist["net_cash_flow"] / 3).quantize(Decimal("0.01")) if hist else None,
    }
    return metrics, goals, budgets


@router.get("")
def list_insights(ctx: Viewer, month: str | None = Month):
    month = month or f"{date.today():%Y-%m}"
    items = generate_recommendations(*_metrics(ctx, month)) if month <= f"{date.today():%Y-%m}" else []
    feedback = dict(ctx.db.execute(
        select(InsightFeedback.insight_key, InsightFeedback.feedback).where(
            InsightFeedback.workspace_id == ctx.workspace.id,
            InsightFeedback.insight_key.in_([i["key"] for i in items]))
    ).all())
    visible = [{**i, "feedback": feedback.get(i["key"])} for i in items
               if feedback.get(i["key"]) not in HIDDEN]
    return DecimalJSON({"period": month, "currency_code": ctx.workspace.currency_code,
                        "hidden": len(items) - len(visible), "items": visible})


class FeedbackIn(BaseModel):
    feedback: Literal["useful", "not_useful", "dismissed"] | None  # None clears it


@router.post("/{insight_key}/feedback")
def insight_feedback(insight_key: str, body: FeedbackIn, ctx: Writer):
    if not KEY.match(insight_key):
        raise AppError(422, "VALIDATION_ERROR")
    row = ctx.db.scalar(select(InsightFeedback).where(
        InsightFeedback.workspace_id == ctx.workspace.id,
        InsightFeedback.insight_key == insight_key))
    if body.feedback is None:
        if row:
            ctx.db.delete(row)
    elif row:
        row.feedback, row.user_id = body.feedback, ctx.user.id
    else:
        ctx.db.add(InsightFeedback(workspace_id=ctx.workspace.id, insight_key=insight_key,
                                   rule=insight_key.split(":")[0], feedback=body.feedback,
                                   user_id=ctx.user.id))
    ctx.db.commit()
    return {"key": insight_key, "feedback": body.feedback}
