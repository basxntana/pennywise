import os

os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://localhost/pennywise_test"
)
os.environ.setdefault("JWT_SECRET", "test-secret-not-for-production-use-0123456789")
os.environ["RATE_LIMIT_ENABLED"] = "false"  # many registrations per test run; tested explicitly
os.environ["COOKIE_SECURE"] = "false"  # TestClient talks plain HTTP

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db import Base, engine
from app.main import app


@pytest.fixture(scope="session", autouse=True)
def schema():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture(autouse=True)
def clean():
    yield
    names = ", ".join(t.name for t in Base.metadata.sorted_tables)
    with engine.begin() as c:
        c.execute(text(f"TRUNCATE {names} CASCADE"))


@pytest.fixture
def client():
    return TestClient(app)


class Api:
    """A signed-in user with their personal workspace."""

    def __init__(self, client: TestClient, email: str):
        self.c = client
        r = client.post("/api/v1/auth/register", json={"email": email, "password": "secret-pass-1"})
        assert r.status_code == 201, r.text
        self.tokens = r.json()
        self.h = {"Authorization": f"Bearer {self.tokens['access_token']}"}
        self.ws = self.get("/workspaces")[0]["id"]

    def _call(self, method, path, expect, **kw):
        r = self.c.request(method, f"/api/v1{path}", headers=self.h, **kw)
        assert r.status_code == expect, f"{method} {path} -> {r.status_code} {r.text}"
        return r.json() if r.content else None

    def get(self, path, expect=200, **kw):
        return self._call("GET", path, expect, **kw)

    def post(self, path, json=None, expect=201):
        return self._call("POST", path, expect, json=json)

    def patch(self, path, json, expect=200):
        return self._call("PATCH", path, expect, json=json)

    def delete(self, path, expect=204):
        return self._call("DELETE", path, expect)

    def upload(self, name, data: bytes, expect=201):
        return self._call("POST", self.w("/imports"), expect, files={"file": (name, data)})

    def commit(self, job_id, key="k1", expect=200, **body):
        r = self.c.post(f"/api/v1{self.w(f'/imports/{job_id}/commit')}",
                        headers={**self.h, "Idempotency-Key": key}, json={"confirm": True, **body})
        assert r.status_code == expect, r.text
        return r.json()

    def w(self, path=""):
        return f"/workspaces/{self.ws}{path}"

    def category(self, key):
        return next(c["id"] for c in self.get(self.w("/categories")) if c["system_key"] == key)


@pytest.fixture
def alice(client):
    return Api(client, "alice@example.com")


@pytest.fixture
def bob(client):
    return Api(client, "bob@example.com")
