"""Fill a user's personal workspace with synthetic history for demos.

    uv run python -m scripts.seed_demo demo@example.com [--scenario salaried] [--months 14]

Refuses to touch a workspace that already has transactions. The data is synthetic
(pennywise_ml.synthetic), ending with last month, so every page has something to show.
"""

import argparse
import sys
from datetime import date
from decimal import Decimal

from pennywise_ml.synthetic import SCENARIOS, generate_workspace
from sqlalchemy import func, select

from app.db import SessionLocal
from app.models import Account, Category, Transaction, User, Workspace, WorkspaceMember


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("email")
    p.add_argument("--scenario", default="salaried", choices=list(SCENARIOS))
    p.add_argument("--months", type=int, default=14)
    a = p.parse_args()

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == a.email.lower()))
        if not user:
            print(f"No user {a.email}", file=sys.stderr)
            return 1
        ws = db.scalar(select(Workspace).join(WorkspaceMember).where(
            WorkspaceMember.user_id == user.id, WorkspaceMember.role == "owner",
            Workspace.workspace_type == "personal"))
        if db.scalar(select(func.count()).select_from(Transaction)
                     .where(Transaction.workspace_id == ws.id)):
            print("Workspace already has transactions; not seeding.", file=sys.stderr)
            return 1
        cats = {c.system_key: c.id for c in db.scalars(
            select(Category).where(Category.workspace_id == ws.id, Category.system_key.is_not(None)))}
        acc = Account(workspace_id=ws.id, name="Bank (demo)", account_type="bank",
                      opening_balance=Decimal(5000000), currency_code=ws.currency_code)
        db.add(acc)
        db.flush()
        m = date.today().year * 12 + date.today().month - 1 - a.months
        df = generate_workspace("demo", a.scenario, a.months, date(m // 12, m % 12 + 1, 1),
                                seed=7)
        db.add_all(Transaction(
            workspace_id=ws.id, account_id=acc.id, category_id=cats.get(r.category),
            transaction_type=r.transaction_type, amount=Decimal(str(r.amount)),
            currency_code=ws.currency_code, transaction_date=r.transaction_date,
            description=f"Demo · {r.category}", source="manual", created_by=user.id,
        ) for r in df.itertuples())
        db.commit()
        print(f"Seeded {len(df)} synthetic transactions into '{ws.name}' ({a.scenario}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
