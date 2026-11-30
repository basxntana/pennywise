from datetime import date, timedelta


def month_start(n_back: int) -> date:
    d = date.today().replace(day=1)
    for _ in range(n_back):
        d = (d - timedelta(days=1)).replace(day=1)
    return d


def test_forecast_needs_history_then_returns_ma3_with_provenance(alice):
    acc = alice.post(alice.w("/accounts"), {"name": "Cash", "account_type": "cash"})
    assert alice.get(alice.w("/ml/forecast"))["status"] == "NOT_RUN"

    def spend(n_back, amount):
        alice.post(alice.w("/transactions"), {
            "account_id": acc["id"], "transaction_type": "expense", "amount": amount,
            "transaction_date": (month_start(n_back) + timedelta(days=9)).isoformat()})

    for n in range(1, 5):  # onboarding month (dropped) + 3 complete months
        spend(n, "100")
    r = alice.post(alice.w("/ml/forecast/run"))
    assert r["status"] == "INSUFFICIENT_HISTORY" and r["months_used"] == 3 and "value" not in r

    for n, amt in [(8, "999"), (7, "100"), (6, "100"), (5, "100"), (3, "100"), (2, "200")]:
        spend(n, amt)  # adds to the months above where they overlap
    # Complete months now (oldest first, onboarding dropped): 100 100 100 100 200 300 100
    r = alice.post(alice.w("/ml/forecast/run"))
    assert r["status"] == "OK" and r["model_name"] == "moving_average_3"
    assert r["value"] == 200.0 and r["target_period"] == f"{date.today():%Y-%m}"
    assert r["currency_code"] == "IDR" and r["generated_at"] and r["stale"] is False
    assert r["model_version"].startswith("forecast-") and r["months_used"] == 7
    assert "SHORT_HISTORY" in r["limitations"] and "VALIDATED_ON_SYNTHETIC_DATA" in r["limitations"]
    assert {"mae", "rmse", "smape_pct", "n"} <= set(r["backtest"]["naive_baseline"])
    assert alice.get(alice.w("/ml/forecast"))["value"] == 200.0


def test_anomaly_scan_flag_review_cycle(alice, bob):
    acc = alice.post(alice.w("/accounts"), {"name": "Cash", "account_type": "cash"})
    food = alice.category("food")

    def spend(days_ago, amount):
        return alice.post(alice.w("/transactions"), {
            "account_id": acc["id"], "transaction_type": "expense", "amount": amount,
            "category_id": food, "description": "Makan",
            "transaction_date": (date.today() - timedelta(days=days_ago)).isoformat()})

    for i in range(12):
        spend(120 - i * 5, str(50_000 + i * 500))
    spike = spend(10, "800000")
    spend(5, "52000")

    r = alice.post(alice.w("/ml/anomalies/run"))
    # Scored in the 90-day window: 4 older rows with >= 8 earlier references, spike, last one.
    assert r["new_flags"] == 1 and r["scored"] == 6
    assert alice.post(alice.w("/ml/anomalies/run"))["new_flags"] == 0  # no duplicates

    [f] = alice.get(alice.w("/ml/anomalies"))["items"]
    assert f["transaction_id"] == spike["id"] and float(f["ratio"]) > 10
    assert f["category"]["system_key"] == "food" and f["reference_count"] >= 8

    # Another workspace's member cannot review it.
    r = bob.c.post(f"/api/v1{alice.w(f'/ml/anomalies/{f["id"]}/feedback')}", headers=bob.h,
                   json={"review_status": "dismissed"})
    assert r.status_code == 403
    alice.post(alice.w(f"/ml/anomalies/{f['id']}/feedback"), {"review_status": "dismissed"},
               expect=200)
    assert alice.get(alice.w("/ml/anomalies"))["items"] == []
    alice.post(alice.w("/ml/anomalies/run"))
    assert alice.get(alice.w("/ml/anomalies"))["items"] == []  # a re-scan does not reopen it
    assert len(alice.get(alice.w("/ml/anomalies"), params={"status": "dismissed"})["items"]) == 1

    alice.delete(alice.w(f"/transactions/{spike['id']}"))  # flag goes with its transaction
    assert alice.get(alice.w("/ml/anomalies"), params={"status": "dismissed"})["items"] == []


def test_anomaly_scan_on_empty_workspace(alice):
    r = alice.post(alice.w("/ml/anomalies/run"))
    assert r["new_flags"] == 0 and r["scored"] == 0
