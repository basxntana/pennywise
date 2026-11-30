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


def test_refresh_and_logout_revokes_tokens(client, alice):
    r = client.post("/api/v1/auth/refresh", json={"refresh_token": alice.tokens["refresh_token"]})
    assert r.status_code == 200
    # an access token is not accepted as a refresh token
    r = client.post("/api/v1/auth/refresh", json={"refresh_token": alice.tokens["access_token"]})
    assert r.status_code == 401
    alice.post("/auth/logout", expect=204)
    alice.get("/users/me", expect=401)
    r = client.post("/api/v1/auth/refresh", json={"refresh_token": alice.tokens["refresh_token"]})
    assert r.status_code == 401


def test_profile_update(alice):
    me = alice.patch("/users/me", {"preferred_language": "en", "display_name": "Alice"})
    assert me["preferred_language"] == "en" and me["display_name"] == "Alice"
