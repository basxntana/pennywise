def test_register_creates_personal_workspace_with_default_categories(alice):
    ws = alice.get("/workspaces")
    assert [(w["workspace_type"], w["role"]) for w in ws] == [("personal", "owner")]
    keys = {c["system_key"] for c in alice.get(alice.w("/categories"))}
    assert {"food", "salary", "refund"} <= keys


def test_email_is_case_insensitive_and_unique(client, alice):
    r = client.post("/api/v1/auth/register", json={"email": "ALICE@example.com", "password": "x" * 8})
    assert r.status_code == 409
    r = client.post("/api/v1/auth/login", json={"email": "Alice@Example.com", "password": "secret-pass-1"})
    assert r.status_code == 200


def test_login_error_does_not_reveal_whether_email_exists(client, alice):
    a = client.post("/api/v1/auth/login", json={"email": "alice@example.com", "password": "wrong-pass"})
    b = client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "wrong-pass"})
    assert a.status_code == b.status_code == 401
    assert a.json()["error"]["code"] == b.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_errors_are_localized(client):
    r = client.get("/api/v1/users/me", headers={"Accept-Language": "en"})
    assert r.status_code == 401 and r.json()["error"]["message"] == "Please sign in again."
    r = client.get("/api/v1/users/me")
    assert r.json()["error"]["message"] == "Silakan masuk kembali."


CSRF = {"X-Requested-With": "pennywise"}


def test_refresh_token_is_an_httponly_cookie_and_logout_revokes(client):
    r = client.post("/api/v1/auth/register", json={"email": "c@example.com", "password": "secret-pass-1"})
    assert "refresh_token" not in r.json()
    cookie = r.headers["set-cookie"]
    assert "pw_refresh=" in cookie and "HttpOnly" in cookie and "SameSite=strict" in cookie
    assert "Path=/api/v1/auth" in cookie
    access = {"Authorization": f"Bearer {r.json()['access_token']}"}

    # without the custom header the cookie alone is not enough (CSRF)
    assert client.post("/api/v1/auth/refresh").status_code == 403
    r = client.post("/api/v1/auth/refresh", headers=CSRF)
    assert r.status_code == 200 and r.json()["access_token"]
    # an access token is not accepted as a refresh token
    refresh_cookie = client.cookies.get("pw_refresh")
    client.cookies.clear()
    client.cookies.set("pw_refresh", access["Authorization"][7:], path="/api/v1/auth")
    assert client.post("/api/v1/auth/refresh", headers=CSRF).status_code == 401

    client.cookies.clear()
    client.post("/api/v1/auth/login", json={"email": "c@example.com", "password": "secret-pass-1"})
    assert refresh_cookie
    assert client.post("/api/v1/auth/logout", headers=CSRF).status_code == 204
    assert client.get("/api/v1/users/me", headers=access).status_code == 401
    client.cookies.clear()
    client.cookies.set("pw_refresh", refresh_cookie, path="/api/v1/auth")
    assert client.post("/api/v1/auth/refresh", headers=CSRF).status_code == 401


def _delete(api, password="secret-pass-1"):
    return api.c.request("DELETE", "/api/v1/users/me", headers=api.h, json={"password": password})


def test_delete_account_removes_solo_workspaces_and_anonymizes(client, alice):
    acc = alice.post(alice.w("/accounts"), {"name": "Cash", "account_type": "cash"})
    assert _delete(alice, "wrong-pass").status_code == 403
    assert _delete(alice).status_code == 204
    r = client.post("/api/v1/auth/login", json={"email": "alice@example.com", "password": "secret-pass-1"})
    assert r.status_code == 401
    from sqlalchemy import func, select

    from app.db import SessionLocal
    from app.models import Account, User
    with SessionLocal() as db:
        assert db.get(Account, acc["id"]) is None
        assert db.scalar(select(func.count()).select_from(User).where(
            User.email == "alice@example.com")) == 0
    # the email can be registered again
    r = client.post("/api/v1/auth/register", json={"email": "alice@example.com", "password": "secret-pass-1"})
    assert r.status_code == 201


def test_owner_of_shared_workspace_cannot_delete_account(client, alice, bob):
    ws = alice.post("/workspaces", {"name": "Rumah", "workspace_type": "household"})
    alice.post(f"/workspaces/{ws['id']}/invitations", {"email": "bob@example.com", "role": "member"})
    assert _delete(alice).status_code == 409
    # a non-owner member can leave by deleting their account; the workspace stays
    assert _delete(bob).status_code == 204
    assert ws["id"] in [w["id"] for w in alice.get("/workspaces")]


def test_profile_update(alice):
    me = alice.patch("/users/me", {"preferred_language": "en", "display_name": "Alice"})
    assert me["preferred_language"] == "en" and me["display_name"] == "Alice"
