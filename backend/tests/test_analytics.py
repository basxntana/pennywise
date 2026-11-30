"""Dashboard numbers must reconcile with the raw ledger (TASKS.md section 7)."""

import random
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import text

from app.db import engine


def test_dashboard_reconciles_with_sql(alice):
    rng = random.Random(7)
    acc = alice.post(alice.w("/accounts"), {"name": "Cash", "account_type": "cash"})
    other = alice.post(alice.w("/accounts"), {"name": "Bank", "account_type": "bank"})
    cats = {k: alice.category(k) for k in ("food", "transportation", "salary", "shopping")}
    for _ in range(60):
        typ = rng.choice(["expense", "expense", "expense", "income", "transfer"])
        body = {"account_id": acc["id"], "transaction_type": typ,
                "amount": f"{rng.randint(1, 900000)}.{rng.randint(0, 99):02d}",
                "transaction_date": (date(2026, 8, 1) + timedelta(days=rng.randint(0, 121))).isoformat()}
        if typ == "transfer":
            body["to_account_id"] = other["id"]
        elif rng.random() < 0.8:  # some uncategorized rows
            body["category_id"] = cats["salary" if typ == "income" else rng.choice(["food", "transportation", "shopping"])]
        alice.post(alice.w("/transactions"), body)

    frm, to = "2026-09-01", "2026-10-31"
    with engine.connect() as c:
        def q(sql):
            return c.execute(text(sql), {"ws": alice.ws, "f": frm, "t": to}).scalar() or Decimal(0)
        base = "FROM transactions WHERE workspace_id = :ws AND transaction_date BETWEEN :f AND :t"
        income = q(f"SELECT sum(amount) {base} AND transaction_type = 'income'")
        expense = q(f"SELECT sum(amount) {base} AND transaction_type = 'expense'")
        weekend = q(f"SELECT sum(amount) {base} AND transaction_type = 'expense' AND extract(isodow FROM transaction_date) >= 6")
        n_exp = q(f"SELECT count(*) {base} AND transaction_type = 'expense'")

    money = lambda v: f"{Decimal(v):.2f}"
    s = alice.get(alice.w("/analytics/summary"), params={"from": frm, "to": to})
    assert (s["total_income"], s["total_expense"]) == (money(income), money(expense))
    assert s["net_cash_flow"] == money(income - expense)

    tr = alice.get(alice.w("/analytics/trends"), params={"from": frm, "to": to, "group_by": "week"})
    assert sum(Decimal(p["expense"] or 0) for p in tr["points"]) == expense
    assert sum(Decimal(p["income"] or 0) for p in tr["points"]) == income

    cat = alice.get(alice.w("/analytics/categories"), params={"from": frm, "to": to})
    assert sum(Decimal(i["amount"]) for i in cat["items"]) == expense == Decimal(cat["total"])

    b = alice.get(alice.w("/analytics/behavior"), params={"from": frm, "to": to})
    assert sum(Decimal(d["amount"]) for d in b["weekdays"]) == expense
    assert b["expense_count"] == n_exp
    assert b["weekend_expense_share"] == money(weekend / expense * 100)


def test_behavior_income_regularity_and_gaps(alice):
    acc = alice.post(alice.w("/accounts"), {"name": "Cash", "account_type": "cash"})

    def tx(typ, amount, day):
        alice.post(alice.w("/transactions"), {"account_id": acc["id"], "transaction_type": typ,
                                              "amount": amount, "transaction_date": day})

    params = {"from": "2026-06-01", "to": "2026-06-30"}
    b = alice.get(alice.w("/analytics/behavior"), params=params)
    assert b["expense_count"] == 0 and b["average_expense"] is None
    assert b["weekend_expense_share"] is None  # undefined, not 0
    assert b["income_regularity"]["status"] == "INSUFFICIENT_HISTORY"

    # Window Jan-Jun 2026: Feb has no data at all (missing, skipped); Mar has activity but
    # no income (a true zero). Incomes: 100, 0, 100, 100, 100 -> mean 80, pstdev 40 -> 50%.
    for m in ("01", "04", "05", "06"):
        tx("income", "100", f"2026-{m}-10")
    tx("expense", "10", "2026-03-14")  # a Saturday
    tx("expense", "30", "2026-06-13")  # Saturday
    tx("expense", "10", "2026-06-15")  # Monday
    b = alice.get(alice.w("/analytics/behavior"), params=params)
    r = b["income_regularity"]
    assert r["window"] == {"from": "2026-01-01", "to": "2026-06-30"}
    assert (r["months_observed"], r["status"], r["coefficient_of_variation_pct"]) == (5, "OK", "50.00")
    assert b["weekend_expense_share"] == "75.00" and b["active_days"] == 2
    assert b["weekdays"][5] == {"iso_weekday": 6, "amount": "30.00", "transaction_count": 1, "share_pct": "75.00"}

    s = alice.get(alice.w("/analytics/summary"), params=params)
    assert s["coverage"] == {"first_transaction_date": "2026-01-10", "last_transaction_date": "2026-06-15"}
