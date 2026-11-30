import csv
import io

from app.config import settings


def _export(api, expect=200, **body):
    r = api.c.post(f"/api/v1{api.w('/exports')}", headers=api.h, json=body)
    assert r.status_code == expect, r.text
    return r


def test_export_csv_filters_and_neutralizes_formulas(alice, bob):
    cash = alice.post(alice.w("/accounts"), {"name": "=Cash", "account_type": "cash"})
    bank = alice.post(alice.w("/accounts"), {"name": "Bank", "account_type": "bank"})
    base = {"account_id": cash["id"], "amount": "1500.50"}
    alice.post(alice.w("/transactions"), {**base, "transaction_type": "expense",
               "transaction_date": "2026-10-02", "description": "=HYPERLINK(\"x\")",
               "category_id": alice.category("food")})
    alice.post(alice.w("/transactions"), {**base, "transaction_type": "transfer",
               "transaction_date": "2026-10-03", "to_account_id": bank["id"]})
    alice.post(alice.w("/transactions"), {**base, "transaction_type": "income",
               "transaction_date": "2026-12-01"})

    r = _export(alice, date_from="2026-10-01", date_to="2026-10-31")
    assert r.headers["content-type"].startswith("text/csv")
    assert "attachment" in r.headers["content-disposition"]
    rows = list(csv.DictReader(io.StringIO(r.content.decode("utf-8-sig"))))
    assert [x["transaction_type"] for x in rows] == ["expense", "transfer"]  # December excluded
    assert rows[0]["description"] == "'=HYPERLINK(\"x\")" and rows[0]["account"] == "'=Cash"
    assert rows[0]["amount"] == "1500.50" and rows[0]["category"]
    assert rows[1]["to_account"] == "Bank"

    _export(alice, expect=422, date_from="2026-10-31", date_to="2026-10-01")
    _export(bob, expect=200)  # bob's own (empty) workspace is fine...
    r = bob.c.post(f"/api/v1{alice.w('/exports')}", headers=bob.h, json={})
    assert r.status_code == 403  # ...alice's is not


def test_login_is_rate_limited(client, monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    bad = {"email": "nobody@example.com", "password": "wrong-pass-1"}
    codes = [client.post("/api/v1/auth/login", json=bad).status_code for _ in range(11)]
    assert codes[:10] == [401] * 10 and codes[10] == 429
    assert client.post("/api/v1/auth/login", json=bad).json()["error"]["code"] == "RATE_LIMITED"
