from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect

from app.main import app, ensure_schema_upgrades
from app.services import agent_service

client = TestClient(app)
PASSWORD = "rahasia-123"


def new_user(tag: str = "ops") -> tuple[dict, str]:
    email = f"{tag}-{uuid4().hex[:8]}@example.com"
    response = client.post("/api/v1/auth/register", json={"name": "Citra Uji", "email": email, "password": PASSWORD})
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}, email


def seeded_user() -> dict:
    headers, _ = new_user("seeded")
    response = client.post("/api/v1/demo/seed", headers=headers)
    assert response.status_code == 201, response.text
    return headers


@pytest.fixture(autouse=True)
def no_gemini(monkeypatch):
    # Tanpa kunci API, agent memakai jawaban lokal. Test tidak memanggil layanan eksternal.
    monkeypatch.setattr(agent_service, "GEMINI_API_KEY", "")


def test_seed_populates_demo_data_and_matches_notebook_figures():
    headers = seeded_user()

    dashboard = client.get("/api/v1/dashboard", headers=headers).json()
    assert dashboard["total_revenue"] == 103_750_000
    assert dashboard["total_transactions"] == 9
    assert dashboard["total_products"] == 5
    assert dashboard["low_stock_products"] == 1
    assert dashboard["pending_approvals"] == 1


def test_seed_is_refused_when_workspace_already_has_products():
    headers = seeded_user()
    response = client.post("/api/v1/demo/seed", headers=headers)
    assert response.status_code == 409


def test_seed_codes_do_not_collide_between_accounts():
    first = seeded_user()
    second = seeded_user()  # Kode TRX-1001 dan APR-001 dipakai dua akun sekaligus.

    assert len(client.get("/api/v1/sales", headers=first).json()["items"]) == 9
    assert len(client.get("/api/v1/sales", headers=second).json()["items"]) == 9
    assert {item["code"] for item in client.get("/api/v1/sales", headers=first).json()["items"]} == {
        item["code"] for item in client.get("/api/v1/sales", headers=second).json()["items"]
    }


def test_data_is_isolated_between_accounts():
    seeded_user()
    empty_headers, _ = new_user("empty")
    assert client.get("/api/v1/dashboard", headers=empty_headers).json()["total_revenue"] == 0
    assert client.get("/api/v1/approvals", headers=empty_headers).json()["total"] == 0


def test_approve_records_actor_and_activity_and_cannot_repeat():
    headers = seeded_user()
    pending = client.get("/api/v1/approvals?status=pending", headers=headers).json()["items"]
    assert len(pending) == 1
    approval_id = pending[0]["id"]

    approved = client.post(f"/api/v1/approvals/{approval_id}/approve", headers=headers)
    assert approved.status_code == 200
    body = approved.json()
    assert body["status"] == "approved"
    assert body["approved_by"] == "Citra Uji"
    assert body["decided_at"] is not None

    assert client.post(f"/api/v1/approvals/{approval_id}/reject", headers=headers).status_code == 409
    actions = [item["action"] for item in client.get("/api/v1/activity", headers=headers).json()["items"]]
    assert "approval_approved" in actions


def test_reject_and_other_account_cannot_touch_approval():
    owner = seeded_user()
    intruder, _ = new_user("intruder")
    approval_id = client.get("/api/v1/approvals?status=pending", headers=owner).json()["items"][0]["id"]

    assert client.post(f"/api/v1/approvals/{approval_id}/reject", headers=intruder).status_code == 404
    rejected = client.post(f"/api/v1/approvals/{approval_id}/reject", headers=owner)
    assert rejected.json()["status"] == "rejected"


def test_create_approval_and_reject_unknown_status_filter():
    headers, _ = new_user("create")
    created = client.post(
        "/api/v1/approvals",
        json={"type": "discount", "title": "Diskon 10% paket training", "risk": "low"},
        headers=headers,
    )
    assert created.status_code == 201
    assert created.json()["status"] == "pending"
    assert created.json()["code"] == "APR-001"
    assert client.get("/api/v1/approvals?status=salah", headers=headers).status_code == 422


def test_agent_answers_locally_from_real_data_and_logs_activity():
    headers = seeded_user()
    response = client.post(
        "/api/v1/agent/chat",
        json={"message": "Produk mana yang stoknya perlu diisi ulang?"},
        headers=headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["generator"] == "local"
    assert "NEXUS Enterprise" in body["reply"]
    assert "PRD-003" in body["reply"]
    actions = [item["action"] for item in client.get("/api/v1/activity", headers=headers).json()["items"]]
    assert "agent_chat_local" in actions


def test_agent_uses_gemini_reply_when_available(monkeypatch):
    headers = seeded_user()
    captured = {}

    def fake_call(context, message):
        captured["context"] = context
        return "Jawaban uji dari Gemini."

    monkeypatch.setattr(agent_service, "call_gemini", fake_call)
    body = client.post("/api/v1/agent/chat", json={"message": "Halo"}, headers=headers).json()

    assert body["reply"] == "Jawaban uji dari Gemini."
    assert body["generator"] == "gemini"
    assert captured["context"]["sales_summary"]["total_revenue"] == 103_750_000


def test_agent_falls_back_when_gemini_fails(monkeypatch):
    headers = seeded_user()
    monkeypatch.setattr(agent_service, "GEMINI_API_KEY", "kunci-uji")

    def broken(context, message):
        raise TimeoutError("timeout uji")

    monkeypatch.setattr(agent_service, "call_gemini", broken)
    body = client.post("/api/v1/agent/chat", json={"message": "Halo"}, headers=headers).json()
    assert body["generator"] == "local"
    assert "TimeoutError" in body["note"]


def test_agent_explains_missing_api_key():
    headers = seeded_user()
    body = client.post("/api/v1/agent/chat", json={"message": "Halo"}, headers=headers).json()
    assert body["generator"] == "local"
    assert body["note"] == "GEMINI_API_KEY belum diatur."


def test_agent_rejects_empty_message():
    headers = seeded_user()
    assert client.post("/api/v1/agent/chat", json={"message": "   "}, headers=headers).status_code == 422


def test_product_stock_fields_are_saved_and_flag_low_stock():
    headers, _ = new_user("stock")
    created = client.post(
        "/api/v1/products",
        json={"name": "Paket Uji", "unit_price": 1000, "stock": 3, "reorder_level": 5},
        headers=headers,
    ).json()
    assert created["is_low_stock"] is True
    assert created["status"] == "active"

    updated = client.patch(f"/api/v1/products/{created['id']}", json={"stock": 20}, headers=headers).json()
    assert updated["stock"] == 20
    assert updated["is_low_stock"] is False


def test_sales_endpoint_has_no_write_route():
    headers = seeded_user()
    assert client.post("/api/v1/sales", json={}, headers=headers).status_code in (404, 405)


def test_products_table_gets_stock_columns_on_old_database(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'old-products.db'}")
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE products (id VARCHAR(36) PRIMARY KEY, owner_id VARCHAR(36) NOT NULL, "
            "name VARCHAR(160) NOT NULL, sku VARCHAR(64), category VARCHAR(80), unit_price FLOAT NOT NULL, "
            "created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL)"
        )
    added = ensure_schema_upgrades(engine)
    assert {"products.stock", "products.reorder_level", "products.status"} <= set(added)
    assert {"stock", "reorder_level", "status"} <= {column["name"] for column in inspect(engine).get_columns("products")}
