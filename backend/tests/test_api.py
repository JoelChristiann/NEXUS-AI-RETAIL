from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

SAMPLE_CSV = Path(__file__).resolve().parents[2] / "sample_data" / "sample_sales.csv"
client = TestClient(app)
PASSWORD = "rahasia-123"


def register(email: str, name: str = "Pengguna Uji") -> dict:
    response = client.post(
        "/api/v1/auth/register",
        json={"name": name, "email": email, "password": PASSWORD},
    )
    assert response.status_code == 201, response.text
    return response.json()


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def upload_and_validate(token: str) -> str:
    with SAMPLE_CSV.open("rb") as handle:
        upload = client.post(
            "/api/v1/datasets/upload",
            files={"file": ("sample_sales.csv", handle, "text/csv")},
            headers=auth_header(token),
        )
    assert upload.status_code == 201, upload.text
    dataset_id = upload.json()["id"]
    mapping = {
        "transaction_date": "date",
        "product_name": "product_name",
        "quantity": "quantity",
        "unit_price": "unit_price",
        "total_amount": "total_amount",
        "category": "category",
    }
    validate = client.post(
        f"/api/v1/datasets/{dataset_id}/validate",
        json={"mapping": mapping},
        headers=auth_header(token),
    )
    assert validate.status_code == 200, validate.text
    assert validate.json()["is_valid"] is True
    return dataset_id


def test_register_then_login_returns_token_and_profile():
    register("login-test@example.com")
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "LOGIN-TEST@example.com", "password": PASSWORD},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["email"] == "login-test@example.com"

    me = client.get("/api/v1/me", headers=auth_header(body["access_token"]))
    assert me.status_code == 200
    assert me.json()["name"] == "Pengguna Uji"


def test_wrong_password_and_duplicate_email_are_rejected():
    register("dup-test@example.com")
    duplicate = client.post(
        "/api/v1/auth/register",
        json={"name": "Lain", "email": "dup-test@example.com", "password": PASSWORD},
    )
    assert duplicate.status_code == 409

    wrong = client.post(
        "/api/v1/auth/login",
        json={"email": "dup-test@example.com", "password": "salah-total"},
    )
    assert wrong.status_code == 401


def test_protected_routes_require_a_valid_token():
    assert client.get("/api/v1/datasets").status_code == 401
    assert client.get("/api/v1/me", headers=auth_header("token-palsu")).status_code == 401


def test_datasets_and_campaigns_are_isolated_per_user():
    owner = register("owner@example.com", "Pemilik Toko")
    other = register("other@example.com", "Pengguna Lain")
    dataset_id = upload_and_validate(owner["access_token"])

    own_list = client.get("/api/v1/datasets", headers=auth_header(owner["access_token"]))
    assert own_list.json()["total"] == 1

    other_list = client.get("/api/v1/datasets", headers=auth_header(other["access_token"]))
    assert other_list.json()["total"] == 0

    forbidden = client.get(f"/api/v1/datasets/{dataset_id}", headers=auth_header(other["access_token"]))
    assert forbidden.status_code == 404

    campaign_for_other = client.post(
        "/api/v1/campaigns",
        json={"dataset_id": dataset_id, "goal": "Dorong penjualan akhir tahun"},
        headers=auth_header(other["access_token"]),
    )
    assert campaign_for_other.status_code == 404


def test_campaign_flow_uses_fallback_and_verifies_numbers():
    user = register("campaign@example.com")
    token = user["access_token"]
    dataset_id = upload_and_validate(token)

    created = client.post(
        "/api/v1/campaigns",
        json={
            "dataset_id": dataset_id,
            "goal": "Dorong penjualan kopi di akhir tahun",
            "channels": ["Instagram", "WhatsApp", "instagram"],
        },
        headers=auth_header(token),
    )
    assert created.status_code == 201, created.text
    campaign = created.json()
    assert campaign["generator"] == "fallback"
    assert campaign["channels"] == ["Instagram", "WhatsApp"]  # duplikat tanpa memperhatikan huruf dihapus
    assert len(campaign["content"]["channels"]) == 2
    assert campaign["verification"]["status"] == "passed"
    assert campaign["verification"]["unverified_numbers"] == []
    assert campaign["verification"]["generator_notes"]

    listed = client.get("/api/v1/campaigns", headers=auth_header(token))
    assert listed.json()["total"] == 1

    detail = client.get(f"/api/v1/campaigns/{campaign['id']}", headers=auth_header(token))
    assert detail.status_code == 200
    assert detail.json()["brief"]["total_revenue"] > 0


def test_campaign_requires_validated_dataset():
    user = register("unvalidated@example.com")
    token = user["access_token"]
    with SAMPLE_CSV.open("rb") as handle:
        upload = client.post(
            "/api/v1/datasets/upload",
            files={"file": ("sample_sales.csv", handle, "text/csv")},
            headers=auth_header(token),
        )
    dataset_id = upload.json()["id"]
    response = client.post(
        "/api/v1/campaigns",
        json={"dataset_id": dataset_id, "goal": "Uji kampanye tanpa validasi"},
        headers=auth_header(token),
    )
    assert response.status_code == 409
