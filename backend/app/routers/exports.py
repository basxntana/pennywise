"""CSV export of a workspace's transactions (API.md section 9, PRD FR-12).

The file is generated in the request and streamed back to the authorized caller; nothing is
stored, so there is no download URL to leak or expire.
shortcut: synchronous and capped at MAX_ROWS; switch to the async POST -> GET /exports/{id}
job flow from API.md if exports grow past what one request can build.
"""

import csv
import io
from datetime import date

from fastapi import APIRouter, Request
from fastapi.responses import Response
from pydantic import BaseModel, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import aliased

from app.deps import Viewer, audit
from app.errors import AppError
from app.models import Account, Category, Transaction

router = APIRouter(prefix="/workspaces/{workspace_id}/exports", tags=["exports"])

MAX_ROWS = 50_000
HEADER = ["transaction_date", "transaction_type", "amount", "currency_code", "account",
          "to_account", "category", "description", "notes", "source"]


class ExportIn(BaseModel):
    date_from: date | None = None
    date_to: date | None = None

    @model_validator(mode="after")
    def check(self):
        if self.date_from and self.date_to and self.date_to < self.date_from:
            raise ValueError("date_to is before date_from")
        return self


def safe_cell(v) -> str:
    """Neutralize spreadsheet formula injection (SECURITY.md section 5)."""
    s = "" if v is None else str(v)
    return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s


@router.post("")
def export_transactions(body: ExportIn, ctx: Viewer, request: Request):
    t, acc, to_acc, cat = Transaction, Account, aliased(Account), Category
    conds = [t.workspace_id == ctx.workspace.id]
    if body.date_from:
        conds.append(t.transaction_date >= body.date_from)
    if body.date_to:
        conds.append(t.transaction_date <= body.date_to)
    if ctx.db.scalar(select(func.count()).select_from(t).where(*conds)) > MAX_ROWS:
        raise AppError(422, "EXPORT_TOO_LARGE")
    rows = ctx.db.execute(
        select(t.transaction_date, t.transaction_type, t.amount, t.currency_code, acc.name,
               to_acc.name, cat.name, t.description, t.notes, t.source)
        .join(acc, acc.id == t.account_id)
        .outerjoin(to_acc, to_acc.id == t.to_account_id)
        .outerjoin(cat, cat.id == t.category_id)
        .where(*conds)
        .order_by(t.transaction_date, t.created_at)
    ).all()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(HEADER)
    w.writerows([safe_cell(v) for v in r] for r in rows)
    audit(ctx.db, request, "export.transactions", ctx.user.id, ctx.workspace.id, None,
          {"rows": len(rows)})
    ctx.db.commit()
    name = f"pennywise-transactions-{date.today():%Y%m%d}.csv"
    # BOM so Excel opens UTF-8 (e.g. "Rp", accented names) correctly.
    return Response("﻿" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{name}"',
                             "Cache-Control": "no-store"})
