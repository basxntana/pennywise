"""Cross-workspace access must be denied (SECURITY.md section 4)."""

import pytest


@pytest.fixture
def alice_data(alice):
    acc = alice.post(alice.w("/accounts"), {"name": "Cash", "account_type": "cash"})
    tx = alice.post(alice.w("/transactions"), {
        "account_id": acc["id"], "category_id": alice.category("food"), "transaction_type": "expense",
        "amount": "10000", "transaction_date": "2026-11-01",
    })
    return acc, tx


@pytest.mark.parametrize("path", [
    "", "/accounts", "/categories", "/transactions", "/budgets", "/goals", "/members",
    "/analytics/summary", "/analytics/trends", "/analytics/categories", "/analytics/budgets",
    "/analytics/behavior", "/ml/forecast", "/ml/anomalies", "/insights",
])
def test_outsider_cannot_read(alice, bob, path):
    bob.get(alice.w(path), expect=403)


def test_outsider_cannot_write_update_delete(alice, bob, alice_data):
    _acc, tx = alice_data
    bob.post(alice.w("/accounts"), {"name": "x", "account_type": "cash"}, expect=403)
    bob.patch(alice.w(f"/transactions/{tx['id']}"), {}, expect=403)
    bob.delete(alice.w(f"/transactions/{tx['id']}"), expect=403)
    bob.delete(alice.w(), expect=403)


def test_ids_from_other_workspace_are_rejected(alice, bob, alice_data):
    acc, tx = alice_data
    # Bob references Alice's account/category from inside his own workspace.
    bob.post(bob.w("/transactions"), {
        "account_id": acc["id"], "transaction_type": "income", "amount": "1",
        "transaction_date": "2026-11-01",
    }, expect=422)
    bob_acc = bob.post(bob.w("/accounts"), {"name": "B", "account_type": "cash"})
    bob.post(bob.w("/transactions"), {
        "account_id": bob_acc["id"], "category_id": alice.category("food"),
        "transaction_type": "expense", "amount": "1", "transaction_date": "2026-11-01",
    }, expect=422)
    # Alice's transaction is not reachable through Bob's workspace path either.
    bob.get(bob.w(f"/transactions/{tx['id']}"), expect=404)
    bob.delete(bob.w(f"/accounts/{acc['id']}"), expect=404)


def test_household_roles_and_invitation(alice, bob, client):
    hh = alice.post("/workspaces", {"name": "Home", "workspace_type": "household"})
    w = f"/workspaces/{hh['id']}"
    # personal workspaces cannot be shared
    alice.post(alice.w("/invitations"), {"email": "bob@example.com"}, expect=409)
    m = alice.post(f"{w}/invitations", {"email": "bob@example.com", "role": "viewer"})
    # invited is not yet active
    bob.get(f"{w}/accounts", expect=403)
    assert any(x["status"] == "invited" for x in bob.get("/workspaces"))
    bob.post(f"{w}/invitations/accept", expect=204)
    bob.get(f"{w}/accounts")
    # viewer is read-only
    bob.post(f"{w}/accounts", {"name": "x", "account_type": "cash"}, expect=403)
    bob.post(f"{w}/invitations", {"email": "alice@example.com"}, expect=403)
    # promote to member -> can write
    alice.patch(f"{w}/members/{m['id']}", {"role": "member"})
    bob.post(f"{w}/accounts", {"name": "Shared", "account_type": "bank"})
    # members cannot manage members; owner is protected
    owner = next(x for x in alice.get(f"{w}/members") if x["role"] == "owner")
    bob.delete(f"{w}/members/{owner['id']}", expect=403)
    alice.delete(f"{w}/members/{owner['id']}", expect=409)
    # suspended -> no access; removed -> no access
    alice.patch(f"{w}/members/{m['id']}", {"status": "suspended"})
    bob.get(f"{w}/accounts", expect=403)
    alice.delete(f"{w}/members/{m['id']}")
    bob.get(f"{w}/accounts", expect=403)


def test_owner_can_delete_workspace_with_data(alice, alice_data):
    alice.delete(alice.w())
    assert alice.get("/workspaces") == []
