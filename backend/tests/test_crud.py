import os
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app

SAMPLE_CSV = Path(__file__).resolve().parents[2] / "sample_data" / "sample_sales.csv"
client = TestClient(app)
PASSWORD = "rahasia-123"


def new_user(tag: str) -> tuple[dict, str]:
    email = f"{tag}-{uuid4().hex[:8]}@example.com"
    response = client.post("/api/v1/auth/register", json={"name": "Uji CRUD", "email": email, "password": PASSWORD})
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}, email


def upload_validated(headers: dict) -> str:
    with SAMPLE_CSV.open("rb") as handle:
        upload = client.post("/api/v1/datasets/upload", files={"file": ("sample_sales.csv", handle, "text/csv")}, headers=headers)
    dataset_id = upload.json()["id"]
    mapping = {
        "transaction_date": "date",
        "product_name": "product_name",
        "quantity": "quantity",
        "unit_price": "unit_price",
        "total_amount": "total_amount",
        "category": "category",
    }
    validate = client.post(f"/api/v1/datasets/{dataset_id}/validate", json={"mapping": mapping}, headers=headers)
    assert validate.json()["is_valid"] is True
    return dataset_id


def test_health_reports_database_connected():
    body = client.get("/health").json()
    assert body["database"] == "connected"
    from sqlalchemy.engine import make_url

    assert body["database_engine"] == make_url(os.environ["DATABASE_URL"]).get_backend_name()


def test_product_crud_cycle():
    headers, _ = new_user("produk")
    created = client.post(
        "/api/v1/products",
        json={"name": "Kopi Arabica 250g", "sku": "KPI-001", "category": "Kopi", "unit_price": 85000},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    product_id = created.json()["id"]

    listed = client.get("/api/v1/products?q=arabica", headers=headers).json()
    assert listed["total"] == 1

    updated = client.patch(f"/api/v1/products/{product_id}", json={"unit_price": 90000, "sku": "  "}, headers=headers)
    assert updated.status_code == 200
    assert updated.json()["unit_price"] == 90000
    assert updated.json()["sku"] is None

    assert client.get(f"/api/v1/products/{product_id}", headers=headers).status_code == 200
    assert client.delete(f"/api/v1/products/{product_id}", headers=headers).status_code == 204
    assert client.get(f"/api/v1/products/{product_id}", headers=headers).status_code == 404


def test_product_validation_and_isolation():
    owner, _ = new_user("pemilik-produk")
    other, _ = new_user("lain-produk")
    negative = client.post("/api/v1/products", json={"name": "Teh", "unit_price": -5}, headers=owner)
    assert negative.status_code == 422

    created = client.post("/api/v1/products", json={"name": "Teh Melati", "unit_price": 15000}, headers=owner).json()
    assert client.get(f"/api/v1/products/{created['id']}", headers=other).status_code == 404
    assert client.get("/api/v1/products", headers=other).json()["total"] == 0


def test_profile_and_password_update():
    headers, email = new_user("profil")
    renamed = client.patch("/api/v1/me", json={"workspace_name": "Toko Kopi Nusantara"}, headers=headers)
    assert renamed.json()["workspace"]["name"] == "Toko Kopi Nusantara"

    wrong = client.post(
        "/api/v1/me/password",
        json={"current_password": "salah-salah", "new_password": "baru-12345"},
        headers=headers,
    )
    assert wrong.status_code == 400

    changed = client.post(
        "/api/v1/me/password",
        json={"current_password": PASSWORD, "new_password": "baru-12345"},
        headers=headers,
    )
    assert changed.status_code == 200
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "baru-12345"})
    assert login.status_code == 200
    assert login.json()["user"]["workspace_name"] == "Toko Kopi Nusantara"


def test_dataset_rename_and_delete():
    headers, _ = new_user("dataset-crud")
    dataset_id = upload_validated(headers)

    renamed = client.patch(f"/api/v1/datasets/{dataset_id}", json={"filename": "laporan-q1"}, headers=headers)
    assert renamed.status_code == 200
    assert renamed.json()["filename"] == "laporan-q1.csv"

    assert client.delete(f"/api/v1/datasets/{dataset_id}", headers=headers).status_code == 204
    assert client.get(f"/api/v1/datasets/{dataset_id}", headers=headers).status_code == 404


def test_campaign_delete():
    headers, _ = new_user("campaign-crud")
    dataset_id = upload_validated(headers)
    campaign = client.post(
        "/api/v1/campaigns",
        json={"dataset_id": dataset_id, "goal": "Uji hapus kampanye"},
        headers=headers,
    ).json()
    assert client.delete(f"/api/v1/campaigns/{campaign['id']}", headers=headers).status_code == 204
    assert client.get(f"/api/v1/campaigns/{campaign['id']}", headers=headers).status_code == 404
