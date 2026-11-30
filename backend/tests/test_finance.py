"""Financial calculation rules (DATABASE.md section 5)."""

from datetime import date

import pytest


@pytest.fixture
def ledger(alice):
    cash = alice.post(alice.w("/accounts"), {"name": "Cash", "account_type": "cash",
                                             "opening_balance": "100000"})
    bank = alice.post(alice.w("/accounts"), {"name": "Bank", "account_type": "bank"})

    def tx(typ, amount, day, cat=None, acc=cash, to=None, desc=None):
        body = {"account_id": acc["id"], "transaction_type": typ, "amount": amount,
                "transaction_date": day, "description": desc}
        if cat:
            body["category_id"] = alice.category(cat)
        if to:
            body["to_account_id"] = to["id"]
        return alice.post(alice.w("/transactions"), body)

    tx("income", "5000000", "2026-10-01", "salary", bank)
    tx("expense", "1000000", "2026-10-31", "food", desc="Groceries")  # last day of Oct
    tx("expense", "250000", "2026-11-01", "transportation")  # first day of Nov
    tx("income", "50000", "2026-10-15", "refund")  # refunds are income, not negative expense
    tx("transfer", "2000000", "2026-10-05", acc=bank, to=cash)
    return cash, bank


def test_totals_exclude_transfers_and_respect_date_boundaries(alice, ledger):
    s = alice.get(alice.w("/analytics/summary"), params={"from": "2026-10-01", "to": "2026-10-31"})
    assert s["total_income"] == "5050000.00"
    assert s["total_expense"] == "1000000.00"
    assert s["net_cash_flow"] == "4050000.00"
    assert s["savings_rate"] == "80.20"
    assert s["currency_code"] == "IDR" and s["period"] == {"from": "2026-10-01", "to": "2026-10-31"}


def test_savings_rate_undefined_without_income(alice, ledger):
    s = alice.get(alice.w("/analytics/summary"), params={"from": "2026-11-01", "to": "2026-11-30"})
    assert s["total_income"] == "0.00" and s["savings_rate"] is None
    assert s["expense_to_income_ratio"] is None


def test_account_balances_include_transfers(alice, ledger):
    bal = {a["name"]: a["balance"] for a in alice.get(alice.w("/accounts"))}
    # cash: 100k + 2M in - 1M - 250k + 50k refund ; bank: 5M - 2M out
    assert bal == {"Cash": "900000.00", "Bank": "3000000.00"}


def test_transfer_shape_is_validated(alice, ledger):
    cash, _ = ledger
    alice.post(alice.w("/transactions"), {"account_id": cash["id"], "to_account_id": cash["id"],
               "transaction_type": "transfer", "amount": "1", "transaction_date": "2026-10-01"},
               expect=422)
    # expense category on an income transaction
    alice.post(alice.w("/transactions"), {"account_id": cash["id"], "transaction_type": "income",
               "category_id": alice.category("food"), "amount": "1",
               "transaction_date": "2026-10-01"}, expect=422)
    alice.post(alice.w("/transactions"), {"account_id": cash["id"], "transaction_type": "income",
               "amount": "-5", "transaction_date": "2026-10-01"}, expect=422)


def test_filter_search_pagination(alice, ledger):
    p = alice.get(alice.w("/transactions"), params={"limit": 2})
    assert p["total"] == 5 and len(p["items"]) == 2
    assert alice.get(alice.w("/transactions"), params={"q": "grocer"})["total"] == 1
    assert alice.get(alice.w("/transactions"), params={"transaction_type": "transfer"})["total"] == 1
    p = alice.get(alice.w("/transactions"), params={"from": "2026-11-01"})
    assert [t["amount"] for t in p["items"]] == ["250000.00"]


def test_category_breakdown_and_trends(alice, ledger):
    c = alice.get(alice.w("/analytics/categories"), params={"from": "2026-10-01", "to": "2026-11-30"})
    assert [(i["system_key"], i["share_pct"]) for i in c["items"]] == [
        ("food", "80.00"), ("transportation", "20.00")]
    t = alice.get(alice.w("/analytics/trends"),
                  params={"from": "2026-09-01", "to": "2026-11-30", "group_by": "month"})
    sep, octo, nov = t["points"]
    assert sep["expense"] is None and sep["transaction_count"] == 0  # gap, not zero
    assert octo["expense"] == "1000000.00" and nov["income"] == "0.00"


def test_category_in_use_cannot_be_deleted(alice, ledger):
    alice.delete(alice.w(f"/categories/{alice.category('food')}"), expect=409)
    cash, _ = ledger
    alice.delete(alice.w(f"/accounts/{cash['id']}"), expect=409)


def test_budget_utilization(alice, ledger):
    food = alice.category("food")
    alice.post(alice.w("/budgets"), {"month": "2026-10", "amount": "1200000", "category_id": food,
                                     "alert_threshold_pct": 80})
    alice.post(alice.w("/budgets"), {"month": "2026-10", "amount": "900000"})
    alice.post(alice.w("/budgets"), {"month": "2026-10", "amount": "1"}, expect=409)  # duplicate
    alice.post(alice.w("/budgets"), {"month": "2026-10", "amount": "1",
                                     "category_id": alice.category("salary")}, expect=422)
    b = {i["category_id"]: i for i in alice.get(alice.w("/analytics/budgets"),
                                                  params={"month": "2026-10"})["items"]}
    assert (b[food]["utilization_pct"], b[food]["status"]) == ("83.33", "approaching")
    assert (b[None]["remaining"], b[None]["status"]) == ("-100000.00", "exceeded")


def test_zero_budget_has_undefined_utilization(alice, ledger):
    alice.post(alice.w("/budgets"), {"month": "2026-11", "amount": "0"})
    item = alice.get(alice.w("/analytics/budgets"), params={"month": "2026-11"})["items"][0]
    assert item["utilization_pct"] is None and item["status"] == "exceeded"


def test_goal_progress_from_explicit_contributions(alice):
    g = alice.post(alice.w("/goals"), {"name": "Laptop", "target_amount": "1000000",
                                       "target_date": f"{date.today().year + 1}-12-31"})
    assert g["progress_pct"] == "0.00" and g["required_monthly_contribution"] is not None
    g = alice.post(alice.w(f"/goals/{g['id']}/contributions"),
                   {"amount": "400000", "contribution_date": "2026-11-01"})
    assert g["current_allocated_amount"] == "400000.00" and g["progress_pct"] == "40.00"
    g = alice.post(alice.w(f"/goals/{g['id']}/contributions"),
                   {"amount": "600000", "contribution_date": "2026-11-02"})
    assert g["status"] == "completed" and g["required_monthly_contribution"] is None
    assert len(alice.get(alice.w(f"/goals/{g['id']}/contributions"))) == 2
