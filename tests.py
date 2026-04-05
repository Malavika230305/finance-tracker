"""
Unit + integration tests for the Finance Tracker API.

Run with:  pytest tests.py -v
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database import Base, get_db
from main import app

# ── In-memory SQLite for tests ────────────────────────────────────────────────
TEST_DB_URL = "sqlite:///./test_finance.db"

test_engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def reset_db():
    """Fresh tables before every test."""
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def client():
    return TestClient(app)


# ── Helpers ───────────────────────────────────────────────────────────────────

def register_and_login(client, username="testuser", password="pass123", role=None):
    client.post("/auth/register", json={
        "username": username,
        "email": f"{username}@test.com",
        "password": password,
    })
    if role and role != "viewer":
        # promote via a second admin account
        _promote_user(client, username, role)
    resp = client.post("/auth/login", data={"username": username, "password": password})
    return resp.json()["access_token"]


def _promote_user(client, target_username, role):
    """Create an admin and use it to promote target_username."""
    client.post("/auth/register", json={
        "username": "superadmin",
        "email": "superadmin@test.com",
        "password": "adminpass",
    })
    # Directly set role via DB
    db = TestSessionLocal()
    from models.user import Role, User
    user = db.query(User).filter(User.username == target_username).first()
    if user:
        user.role = Role(role)
        db.commit()
    db.close()


def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}


def make_transaction(client, token, **kwargs):
    payload = {
        "amount": 100.0,
        "type": "income",
        "category": "Salary",
        "date": "2024-06-15",
        **kwargs,
    }
    return client.post("/transactions/", json=payload, headers=auth_headers(token))


# ── Auth tests ────────────────────────────────────────────────────────────────

class TestAuth:
    def test_register_success(self, client):
        resp = client.post("/auth/register", json={
            "username": "alice", "email": "alice@test.com", "password": "secret123"
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["username"] == "alice"
        assert data["role"] == "viewer"

    def test_register_duplicate_username(self, client):
        payload = {"username": "alice", "email": "alice@test.com", "password": "secret123"}
        client.post("/auth/register", json=payload)
        resp = client.post("/auth/register", json={**payload, "email": "alice2@test.com"})
        assert resp.status_code == 409

    def test_register_short_password(self, client):
        resp = client.post("/auth/register", json={
            "username": "bob", "email": "bob@test.com", "password": "abc"
        })
        assert resp.status_code == 422

    def test_login_success(self, client):
        client.post("/auth/register", json={
            "username": "alice", "email": "alice@test.com", "password": "secret123"
        })
        resp = client.post("/auth/login", data={"username": "alice", "password": "secret123"})
        assert resp.status_code == 200
        assert "access_token" in resp.json()

    def test_login_wrong_password(self, client):
        client.post("/auth/register", json={
            "username": "alice", "email": "alice@test.com", "password": "secret123"
        })
        resp = client.post("/auth/login", data={"username": "alice", "password": "wrong"})
        assert resp.status_code == 401

    def test_me_returns_current_user(self, client):
        token = register_and_login(client)
        resp = client.get("/auth/me", headers=auth_headers(token))
        assert resp.status_code == 200
        assert resp.json()["username"] == "testuser"

    def test_me_requires_auth(self, client):
        resp = client.get("/auth/me")
        assert resp.status_code == 401


# ── Transaction tests ─────────────────────────────────────────────────────────

class TestTransactions:
    def test_create_requires_admin(self, client):
        token = register_and_login(client)  # viewer by default
        resp = make_transaction(client, token)
        assert resp.status_code == 403

    def test_create_success_as_admin(self, client):
        token = register_and_login(client, role="admin")
        resp = make_transaction(client, token, amount=250.0, category="Freelance")
        assert resp.status_code == 201
        data = resp.json()
        assert data["amount"] == 250.0
        assert data["category"] == "Freelance"

    def test_create_negative_amount_rejected(self, client):
        token = register_and_login(client, role="admin")
        resp = make_transaction(client, token, amount=-50.0)
        assert resp.status_code == 422

    def test_list_empty(self, client):
        token = register_and_login(client)
        resp = client.get("/transactions/", headers=auth_headers(token))
        assert resp.status_code == 200
        assert resp.json()["total"] == 0

    def test_list_with_items(self, client):
        token = register_and_login(client, role="admin")
        make_transaction(client, token, amount=100)
        make_transaction(client, token, amount=200, type="expense")
        resp = client.get("/transactions/", headers=auth_headers(token))
        assert resp.json()["total"] == 2

    def test_filter_by_type(self, client):
        token = register_and_login(client, role="admin")
        make_transaction(client, token, type="income")
        make_transaction(client, token, type="expense")
        resp = client.get("/transactions/?type=income", headers=auth_headers(token))
        items = resp.json()["items"]
        assert all(t["type"] == "income" for t in items)

    def test_filter_by_category(self, client):
        token = register_and_login(client, role="admin")
        make_transaction(client, token, category="Salary")
        make_transaction(client, token, category="Rent")
        resp = client.get("/transactions/?category=sal", headers=auth_headers(token))
        items = resp.json()["items"]
        assert len(items) == 1
        assert items[0]["category"] == "Salary"

    def test_pagination(self, client):
        token = register_and_login(client, role="admin")
        for _ in range(5):
            make_transaction(client, token)
        resp = client.get("/transactions/?page=1&per_page=2", headers=auth_headers(token))
        data = resp.json()
        assert len(data["items"]) == 2
        assert data["total"] == 5
        assert data["pages"] == 3

    def test_update_requires_admin(self, client):
        token = register_and_login(client, role="admin")
        tx_id = make_transaction(client, token).json()["id"]

        viewer_token = register_and_login(client, username="viewer2")
        resp = client.patch(f"/transactions/{tx_id}", json={"amount": 999}, headers=auth_headers(viewer_token))
        assert resp.status_code == 403

    def test_update_success(self, client):
        token = register_and_login(client, role="admin")
        tx_id = make_transaction(client, token, amount=100).json()["id"]
        resp = client.patch(f"/transactions/{tx_id}", json={"amount": 500, "notes": "updated"}, headers=auth_headers(token))
        assert resp.status_code == 200
        assert resp.json()["amount"] == 500.0

    def test_delete_removes_transaction(self, client):
        token = register_and_login(client, role="admin")
        tx_id = make_transaction(client, token).json()["id"]
        del_resp = client.delete(f"/transactions/{tx_id}", headers=auth_headers(token))
        assert del_resp.status_code == 204
        get_resp = client.get(f"/transactions/{tx_id}", headers=auth_headers(token))
        assert get_resp.status_code == 404

    def test_export_csv(self, client):
        token = register_and_login(client, role="admin")
        make_transaction(client, token, amount=300, category="Bonus")
        resp = client.get("/transactions/export", headers=auth_headers(token))
        assert resp.status_code == 200
        assert "text/csv" in resp.headers["content-type"]
        assert "Bonus" in resp.text


# ── Analytics tests ───────────────────────────────────────────────────────────

class TestAnalytics:
    def _setup_data(self, client):
        token = register_and_login(client, role="admin")
        make_transaction(client, token, amount=1000, type="income", category="Salary", date="2024-01-10")
        make_transaction(client, token, amount=200, type="expense", category="Rent", date="2024-01-15")
        make_transaction(client, token, amount=500, type="income", category="Freelance", date="2024-02-05")
        return token

    def test_summary(self, client):
        token = self._setup_data(client)
        resp = client.get("/analytics/summary", headers=auth_headers(token))
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_income"] == 1500.0
        assert data["total_expenses"] == 200.0
        assert data["balance"] == 1300.0
        assert data["transaction_count"] == 3

    def test_by_category_requires_analyst(self, client):
        token = register_and_login(client)  # viewer
        resp = client.get("/analytics/by-category", headers=auth_headers(token))
        assert resp.status_code == 403

    def test_by_category(self, client):
        token = self._setup_data(client)
        resp = client.get("/analytics/by-category", headers=auth_headers(token))
        assert resp.status_code == 200
        categories = [item["category"] for item in resp.json()]
        assert "Salary" in categories

    def test_monthly_totals(self, client):
        token = self._setup_data(client)
        resp = client.get("/analytics/monthly?year=2024", headers=auth_headers(token))
        assert resp.status_code == 200
        months = {m["month"]: m for m in resp.json()}
        assert months[1]["income"] == 1000.0
        assert months[1]["expenses"] == 200.0
        assert months[2]["income"] == 500.0

    def test_recent(self, client):
        token = self._setup_data(client)
        resp = client.get("/analytics/recent?limit=2", headers=auth_headers(token))
        assert resp.status_code == 200
        assert len(resp.json()) == 2

    def test_dashboard_requires_analyst(self, client):
        token = register_and_login(client)  # viewer
        resp = client.get("/analytics/dashboard", headers=auth_headers(token))
        assert resp.status_code == 403

    def test_dashboard_structure(self, client):
        token = self._setup_data(client)
        resp = client.get("/analytics/dashboard", headers=auth_headers(token))
        assert resp.status_code == 200
        data = resp.json()
        assert "summary" in data
        assert "by_category" in data
        assert "monthly" in data
        assert "recent" in data


# ── Admin tests ───────────────────────────────────────────────────────────────

class TestAdmin:
    def test_list_users_requires_admin(self, client):
        token = register_and_login(client, role="analyst")
        resp = client.get("/admin/users", headers=auth_headers(token))
        assert resp.status_code == 403

    def test_list_users(self, client):
        token = register_and_login(client, role="admin")
        resp = client.get("/admin/users", headers=auth_headers(token))
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    def test_update_role(self, client):
        admin_token = register_and_login(client, username="admin1", role="admin")
        register_and_login(client, username="targetuser")
        db = TestSessionLocal()
        from models.user import User
        target = db.query(User).filter(User.username == "targetuser").first()
        target_id = target.id
        db.close()

        resp = client.patch(
            f"/admin/users/{target_id}/role",
            json={"role": "analyst"},
            headers=auth_headers(admin_token),
        )
        assert resp.status_code == 200
        assert resp.json()["role"] == "analyst"

    def test_toggle_active(self, client):
        admin_token = register_and_login(client, username="admin1", role="admin")
        register_and_login(client, username="user2")
        db = TestSessionLocal()
        from models.user import User
        user = db.query(User).filter(User.username == "user2").first()
        uid = user.id
        db.close()

        resp = client.patch(f"/admin/users/{uid}/toggle-active", headers=auth_headers(admin_token))
        assert resp.status_code == 200
        assert resp.json()["is_active"] is False
