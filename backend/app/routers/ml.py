"""Forecast and unusual-transaction endpoints (API.md section 8).

Models live in the `pennywise_ml` package (data-science/); this router only loads the
workspace's transactions, calls it, stores the run, and returns results with version,
timestamp and limitations. Raw features and artifacts are never returned.
"""

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Literal

import pandas as pd
from fastapi import APIRouter
from pennywise_ml import anomaly, forecasting
from pydantic import BaseModel
from sqlalchemy import select

from app.deps import Ctx, Viewer, Writer
from app.errors import AppError
from app.models import AnomalyFlag, Category, ModelRun, Transaction

router = APIRouter(prefix="/workspaces/{workspace_id}/ml", tags=["ml"])

ANOMALY_SCAN_DAYS = 90


def _frame(ctx: Ctx) -> pd.DataFrame:
    t = Transaction
    rows = ctx.db.execute(
        select(t.id, t.transaction_date, t.transaction_type, t.amount, t.category_id)
        .where(t.workspace_id == ctx.workspace.id, t.transaction_type != "transfer")
    ).all()
    df = pd.DataFrame(rows, columns=["id", "transaction_date", "transaction_type", "amount",
                                     "category"])
    df["amount"] = df["amount"].astype(float)
    df["category"] = df["category"].astype(str)  # uncategorized ("None") is its own group
    return df


def _limitations(r: dict) -> list[str]:
    """Codes the client translates; they travel with every forecast."""
    out = ["VALIDATED_ON_SYNTHETIC_DATA", "INTERVAL_APPROXIMATE"]
    if r["months_used"] < 12:
        out.append("SHORT_HISTORY")
    if r.get("backtest") and not r["backtest"]["beats_naive"]:
        out.append("NOT_BETTER_THAN_NAIVE")
    return out


def _forecast_out(ctx: Ctx, run: ModelRun) -> dict:
    return {
        **run.result,
        "generated_at": run.created_at,
        "model_name": run.model_name,
        "currency_code": ctx.workspace.currency_code,
        # Stale once the month it forecast has started being the past.
        "stale": run.result["target_period"] != f"{date.today():%Y-%m}",
    }


@router.post("/forecast/run", status_code=201)
def run_forecast(ctx: Writer):
    r = forecasting.forecast_expenses(_frame(ctx), date.today())
    if r["status"] == "OK":
        r["limitations"] = _limitations(r)
    run = ModelRun(workspace_id=ctx.workspace.id, task="expense_forecast",
                   model_name=r.get("model_name"), model_version=r["model_version"],
                   status=r["status"], as_of=date.today(), result=r, created_by=ctx.user.id)
    ctx.db.add(run)
    ctx.db.commit()
    return _forecast_out(ctx, run)


@router.get("/forecast")
def latest_forecast(ctx: Viewer):
    run = ctx.db.scalar(
        select(ModelRun).where(ModelRun.workspace_id == ctx.workspace.id,
                               ModelRun.task == "expense_forecast")
        .order_by(ModelRun.created_at.desc()).limit(1)
    )
    if not run:
        return {"task": "expense_forecast", "status": "NOT_RUN"}
    return _forecast_out(ctx, run)


@router.post("/anomalies/run", status_code=201)
def run_anomalies(ctx: Writer):
    """Scan the last 90 days. Earlier transactions are only used as the reference."""
    today = date.today()
    since = anomaly.default_since(today, ANOMALY_SCAN_DAYS)
    scored = anomaly.robust_z_scores(_frame(ctx))
    flags = anomaly.flag(scored, since)
    seen = set(ctx.db.scalars(select(AnomalyFlag.transaction_id).where(
        AnomalyFlag.workspace_id == ctx.workspace.id)))
    new = [f for f in flags.itertuples() if f.id not in seen]
    for f in new:
        ctx.db.add(AnomalyFlag(
            workspace_id=ctx.workspace.id, transaction_id=f.id,
            score=Decimal(str(round(f.score, 2))),
            typical_amount=Decimal(str(round(f.typical_amount, 2))),
            reference_count=int(f.reference_n), model_version=anomaly.MODEL_VERSION))
    recent = scored[scored["transaction_date"] >= pd.Timestamp(since)]
    result = {"task": "anomaly_scan", "model_version": anomaly.MODEL_VERSION,
              "window": {"from": str(since), "to": str(today)},
              # scored < recent expenses means some categories lack history for a verdict
              "recent_expenses": len(recent), "scored": int(recent["score"].notna().sum()),
              "new_flags": len(new), "threshold": anomaly.THRESHOLD}
    ctx.db.add(ModelRun(workspace_id=ctx.workspace.id, task="anomaly_scan",
                        model_name="robust_z", model_version=anomaly.MODEL_VERSION,
                        status="OK", as_of=today, result=result, created_by=ctx.user.id))
    ctx.db.commit()
    return result


@router.get("/anomalies")
def list_anomalies(ctx: Viewer, status: Literal["open", "confirmed", "dismissed"] = "open"):
    a, t, c = AnomalyFlag, Transaction, Category
    rows = ctx.db.execute(
        select(a, t.transaction_date, t.amount, t.description, c.id, c.name, c.system_key)
        .join(t, t.id == a.transaction_id)
        .outerjoin(c, c.id == t.category_id)
        .where(a.workspace_id == ctx.workspace.id, a.review_status == status)
        .order_by(t.transaction_date.desc())
    ).all()
    return {
        "model_version": anomaly.MODEL_VERSION,
        "currency_code": ctx.workspace.currency_code,
        "items": [{
            "id": f.id, "transaction_id": f.transaction_id, "transaction_date": d,
            "amount": str(amt), "description": desc,
            "category": {"id": cid, "name": cname, "system_key": key} if cid else None,
            "score": str(f.score), "typical_amount": str(f.typical_amount),
            "ratio": str((amt / f.typical_amount).quantize(Decimal("0.1"))),
            "reference_count": f.reference_count, "model_version": f.model_version,
            "review_status": f.review_status, "created_at": f.created_at,
        } for f, d, amt, desc, cid, cname, key in rows],
    }


class FeedbackIn(BaseModel):
    review_status: Literal["confirmed", "dismissed", "open"]


@router.post("/anomalies/{flag_id}/feedback")
def anomaly_feedback(flag_id: uuid.UUID, body: FeedbackIn, ctx: Writer):
    f = ctx.db.scalar(select(AnomalyFlag).where(AnomalyFlag.id == flag_id,
                                                AnomalyFlag.workspace_id == ctx.workspace.id))
    if not f:
        raise AppError(404, "NOT_FOUND")
    f.review_status, f.reviewed_by, f.reviewed_at = body.review_status, ctx.user.id, datetime.now(UTC)
    ctx.db.commit()
    return {"id": f.id, "review_status": f.review_status}
