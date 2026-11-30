from datetime import date, timedelta

from tests.test_ml_api import month_start


def test_rule_insights_with_evidence_and_feedback(alice):
    acc = alice.post(alice.w("/accounts"), {"name": "Cash", "account_type": "cash"})

    def tx(n_back, typ, amount, cat):
        alice.post(alice.w("/transactions"), {
            "account_id": acc["id"], "transaction_type": typ, "amount": amount,
            "category_id": alice.category(cat),
            "transaction_date": (month_start(n_back) + timedelta(days=4)).isoformat()})

    for n in (4, 3, 2):  # three steady months
        tx(n, "income", "10000000", "salary")
        tx(n, "expense", "2000000", "food")
        tx(n, "expense", "3000000", "housing")
    tx(1, "income", "4000000", "salary")  # last month: less income, more food
    tx(1, "expense", "3000000", "food")
    tx(1, "expense", "3000000", "housing")
    last = f"{month_start(1):%Y-%m}"
    alice.post(alice.w("/budgets"), {"month": last, "category_id": alice.category("food"),
                                     "amount": "2500000", "alert_threshold_pct": 80})
    alice.post(alice.w("/goals"), {"name": "Laptop", "target_amount": "20000000",
                                   "target_date": (date.today() + timedelta(days=62)).isoformat()})

    r = alice.get(alice.w("/insights"), params={"month": last})
    by = {i["rule"]: i for i in r["items"]}
    assert set(by) == {"negative_net", "budget_exceeded", "category_change", "goal_gap",
                       "suggest_budget"}
    assert [i["severity"] for i in r["items"]][:2] == ["attention", "attention"]
    food = by["category_change"]["params"]
    assert food["category"]["system_key"] == "food" and food["change_pct"] == "50.00"
    assert (food["current"], food["previous"]) == ("3000000.00", "2000000.00")
    assert by["negative_net"]["params"]["difference"] == "2000000.00"
    assert by["budget_exceeded"]["params"]["over"] == "500000.00"
    assert by["goal_gap"]["params"]["avg_net"] == "5000000.00"
    s = by["suggest_budget"]["params"]
    assert s["category"]["system_key"] == "housing" and s["suggested"] == "3000000.00"
    assert all(i["partial_month"] is False and i["period"] == last for i in r["items"])

    key = by["negative_net"]["key"]
    alice.post(alice.w(f"/insights/{key}/feedback"), {"feedback": "dismissed"}, expect=200)
    alice.post(alice.w(f"/insights/{by['goal_gap']['key']}/feedback"), {"feedback": "useful"},
               expect=200)
    r = alice.get(alice.w("/insights"), params={"month": last})
    assert r["hidden"] == 1 and "negative_net" not in {i["rule"] for i in r["items"]}
    assert next(i for i in r["items"] if i["rule"] == "goal_gap")["feedback"] == "useful"
    alice.post(alice.w(f"/insights/{key}/feedback"), {"feedback": None}, expect=200)
    assert alice.get(alice.w("/insights"), params={"month": last})["hidden"] == 0

    alice.post(alice.w("/insights/bogus:2026-01:x/feedback"), {"feedback": "useful"}, expect=422)


def test_insights_without_history_are_quiet(alice):
    r = alice.get(alice.w("/insights"))
    assert r["items"] == [] and r["hidden"] == 0
