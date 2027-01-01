from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.agents import tools
from app.agents.registry import ToolNotAllowed, ensure_tool_allowed
from app.core.database import SessionLocal
from app.main import app
from app.models.approval import Approval
from app.models.campaign import Campaign
from app.models.workflow import Workflow
from app.services.workflow_service import InvalidTransition, transition

SAMPLE_CSV = Path(__file__).resolve().parents[2] / "sample_data" / "sample_sales.csv"
client = TestClient(app)
PASSWORD = "rahasia-123"
MAPPING = {
    "transaction_date": "date",
    "product_name": "product_name",
    "quantity": "quantity",
    "unit_price": "unit_price",
    "total_amount": "total_amount",
    "category": "category",
}


def new_user() -> dict:
    email = f"wf-{uuid4().hex[:8]}@example.com"
    response = client.post("/api/v1/auth/register", json={"name": "Uji Workflow", "email": email, "password": PASSWORD})
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def validated_dataset(headers: dict) -> str:
    with SAMPLE_CSV.open("rb") as handle:
        upload = client.post("/api/v1/datasets/upload", files={"file": ("sample_sales.csv", handle, "text/csv")}, headers=headers)
    dataset_id = upload.json()["id"]
    validate = client.post(f"/api/v1/datasets/{dataset_id}/validate", json={"mapping": MAPPING}, headers=headers)
    assert validate.json()["is_valid"] is True
    return dataset_id


def run_workflow(headers: dict, goal: str = "Dorong pembelian paket NEXUS di Instagram") -> dict:
    dataset_id = validated_dataset(headers)
    response = client.post(
        "/api/v1/workflows",
        json={"dataset_id": dataset_id, "goal": goal, "channels": ["Instagram", "WhatsApp"]},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


def approval_for(headers: dict, workflow_id: str) -> dict:
    items = client.get("/api/v1/approvals", headers=headers).json()["items"]
    return next(item for item in items if item["payload"] and item.get("workflow_id") == workflow_id)


def test_workflow_runs_agents_in_order_and_waits_for_approval():
    headers = new_user()
    body = run_workflow(headers)

    assert body["status"] == "AWAITING_APPROVAL"
    assert [step["agent"] for step in body["plan"]][-1] == "approval_gate"
    assert body["campaign_id"] and body["agent_runs"][2]["output"]["generator"] in {"gemini", "fallback"}
    assert [run["agent"] for run in body["agent_runs"]] == [
        "data_agent", "insight_agent", "strategist", "content_agent", "verification_agent",
    ]
    assert all(run["status"] == "COMPLETED" for run in body["agent_runs"])
    assert ("verification_agent", "verify_content") in {(call["agent"], call["tool"]) for call in body["tool_calls"]}
    assert body["campaign_id"] is not None
    assert body["approval_status"] == "pending"

    approval = approval_for(headers, body["id"])
    assert approval["executable"] is True
    assert approval["payload_intact"] is True
    assert approval["payload"]["format"] == "json"
    assert approval["expires_at"] is not None


def test_approve_then_execute_exports_once_and_is_idempotent():
    headers = new_user()
    workflow = run_workflow(headers)
    approval = approval_for(headers, workflow["id"])

    approved = client.post(f"/api/v1/approvals/{approval['id']}/approve", headers=headers)
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"

    executed = client.post(f"/api/v1/approvals/{approval['id']}/execute", headers=headers)
    assert executed.status_code == 200, executed.text
    result = executed.json()
    assert result["status"] == "completed"
    assert result["filename"].endswith(".json")
    assert '"campaign_id"' in result["content"]
    assert "idempotent" not in result

    again = client.post(f"/api/v1/approvals/{approval['id']}/execute", headers=headers).json()
    assert again["idempotent"] is True
    assert again["filename"] == result["filename"]

    final = client.get(f"/api/v1/workflows/{workflow['id']}", headers=headers).json()
    assert final["status"] == "COMPLETED"
    assert client.get("/api/v1/approvals?status=approved", headers=headers).json()["items"][0]["executed"] is True


def test_csv_export_is_supported_through_payload():
    headers = new_user()
    workflow = run_workflow(headers)
    approval = approval_for(headers, workflow["id"])
    with SessionLocal() as db:
        row = db.get(Approval, approval["id"])
        import json
        from app.services.export_service import canonical_hash
        payload = json.loads(row.payload_json)
        payload["format"] = "csv"
        row.payload_json = json.dumps(payload)
        row.payload_hash = canonical_hash(payload)
        db.commit()
    client.post(f"/api/v1/approvals/{approval['id']}/approve", headers=headers)
    result = client.post(f"/api/v1/approvals/{approval['id']}/execute", headers=headers).json()
    assert result["filename"].endswith(".csv")
    assert result["content"].splitlines()[0] == "channel,headline,body,cta"


def test_rejected_approval_blocks_execution():
    headers = new_user()
    workflow = run_workflow(headers)
    approval = approval_for(headers, workflow["id"])

    assert client.post(f"/api/v1/approvals/{approval['id']}/reject", headers=headers).status_code == 200
    blocked = client.post(f"/api/v1/approvals/{approval['id']}/execute", headers=headers)
    assert blocked.status_code == 409
    assert "tidak dijalankan" in blocked.json()["detail"]
    assert client.get(f"/api/v1/workflows/{workflow['id']}", headers=headers).json()["status"] == "REJECTED"


def test_pending_approval_cannot_be_executed():
    headers = new_user()
    workflow = run_workflow(headers)
    approval = approval_for(headers, workflow["id"])
    assert client.post(f"/api/v1/approvals/{approval['id']}/execute", headers=headers).status_code == 409


def test_tampered_payload_cannot_be_approved():
    headers = new_user()
    workflow = run_workflow(headers)
    approval = approval_for(headers, workflow["id"])
    with SessionLocal() as db:
        row = db.get(Approval, approval["id"])
        row.payload_json = row.payload_json.replace('"json"', '"csv"')
        db.commit()
    response = client.post(f"/api/v1/approvals/{approval['id']}/approve", headers=headers)
    assert response.status_code == 409
    assert "Payload berubah" in response.json()["detail"]


def test_changed_campaign_content_blocks_execution():
    headers = new_user()
    workflow = run_workflow(headers)
    approval = approval_for(headers, workflow["id"])
    client.post(f"/api/v1/approvals/{approval['id']}/approve", headers=headers)
    with SessionLocal() as db:
        campaign = db.query(Campaign).filter(Campaign.workflow_id == workflow["id"]).one()
        campaign.content_json = campaign.content_json.replace("Pesan sekarang", "Beli sekarang")
        db.commit()
    response = client.post(f"/api/v1/approvals/{approval['id']}/execute", headers=headers)
    assert response.status_code == 409
    assert "berubah" in response.json()["detail"]


def test_expired_approval_is_refused_and_workflow_marked_expired():
    headers = new_user()
    workflow = run_workflow(headers)
    approval = approval_for(headers, workflow["id"])
    with SessionLocal() as db:
        row = db.get(Approval, approval["id"])
        row.expires_at = datetime.now(timezone.utc) - timedelta(hours=1)
        db.commit()
    response = client.post(f"/api/v1/approvals/{approval['id']}/approve", headers=headers)
    assert response.status_code == 409
    assert "kedaluwarsa" in response.json()["detail"]
    assert client.get(f"/api/v1/workflows/{workflow['id']}", headers=headers).json()["status"] == "EXPIRED"


def test_cancel_before_decision_stops_export():
    headers = new_user()
    workflow = run_workflow(headers)
    approval = approval_for(headers, workflow["id"])
    cancelled = client.post(f"/api/v1/workflows/{workflow['id']}/cancel", headers=headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"
    assert client.post(f"/api/v1/approvals/{approval['id']}/approve", headers=headers).status_code == 409
    assert client.post(f"/api/v1/workflows/{workflow['id']}/cancel", headers=headers).status_code == 409


def test_workflows_and_activity_carry_correlation_id():
    headers = new_user()
    workflow = run_workflow(headers)
    activity = client.get(f"/api/v1/activity?workflow_id={workflow['id']}", headers=headers).json()["items"]
    actions = {item["action"] for item in activity}
    assert {"workflow_created", "approval_requested"} <= actions
    assert all(item["correlation_id"] == workflow["correlation_id"] for item in activity)


def test_manual_approval_cannot_use_reserved_export_type():
    headers = new_user()
    response = client.post(
        "/api/v1/approvals",
        json={"type": "export_campaign", "title": "Ekspor manual", "risk": "low"},
        headers=headers,
    )
    assert response.status_code == 422


def test_other_account_cannot_see_or_run_workflow():
    owner = new_user()
    intruder = new_user()
    workflow = run_workflow(owner)
    assert client.get(f"/api/v1/workflows/{workflow['id']}", headers=intruder).status_code == 404


def test_agent_registry_lists_allowed_tools_and_blocks_others():
    headers = new_user()
    agents = client.get("/api/v1/agents", headers=headers).json()["items"]
    assert {item["name"] for item in agents} >= {"data_agent", "verification_agent", "strategist", "content_agent"}
    with pytest.raises(ToolNotAllowed):
        ensure_tool_allowed("data_agent", "verify_content")
    with pytest.raises(ToolNotAllowed):
        ensure_tool_allowed("unknown_agent", "summarize_sales")


def test_state_machine_refuses_illegal_transition():
    workflow = Workflow(status="REJECTED", correlation_id=str(uuid4()))
    with pytest.raises(InvalidTransition):
        transition(workflow, "APPROVED")


def test_verifier_flags_unsupported_numbers_products_and_claims():
    content = {
        "strategy": {"title": "Uji", "summary": "Ringkasan 987654", "target_audience": "Pelanggan", "key_message": "Pesan"},
        "channels": [
            {"channel": "Instagram", "headline": "Produk terbaik nomor 1", "body": "Coba Produk Hantu sekarang", "cta": "Beli"},
        ],
        "content_calendar": [],
    }
    brief = {
        "channels": ["Instagram"],
        "total_revenue": 1000,
        "top_products": [{"product": "NEXUS Starter", "revenue": 1000, "units_sold": 1, "share_percent": 100}],
        "units_sold": 1,
        "transactions": 1,
        "unique_products": 1,
        "date_range": {"start": None, "end": None},
        "best_month": None,
        "weakest_month": None,
    }
    result = tools.verify_content(content, brief, catalog_names=["Produk Hantu", "NEXUS Starter"])

    assert result["status"] == "fail"
    checks = {(item["severity"], item["check"]) for item in result["findings"]}
    assert ("error", "angka") in checks
    assert ("warning", "nama_produk") in checks
    assert ("warning", "klaim") in checks


def test_v4_database_gets_workflow_columns(tmp_path):
    from sqlalchemy import create_engine, inspect
    from app.main import ensure_schema_upgrades

    engine = create_engine(f"sqlite:///{tmp_path / 'v4.db'}")
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE approvals (id VARCHAR(36) PRIMARY KEY, code VARCHAR(32) NOT NULL, owner_id VARCHAR(36) NOT NULL, "
            "type VARCHAR(32) NOT NULL, title VARCHAR(200) NOT NULL, requested_by VARCHAR(120) NOT NULL, "
            "approved_by VARCHAR(120), status VARCHAR(16) NOT NULL, risk VARCHAR(16) NOT NULL, created_at DATETIME NOT NULL, "
            "decided_at DATETIME)"
        )
        connection.exec_driver_sql(
            "CREATE TABLE activity_logs (id VARCHAR(36) PRIMARY KEY, owner_id VARCHAR(36) NOT NULL, actor VARCHAR(120) NOT NULL, "
            "action VARCHAR(64) NOT NULL, summary TEXT NOT NULL, status VARCHAR(32) NOT NULL, created_at DATETIME NOT NULL)"
        )
    added = set(ensure_schema_upgrades(engine))
    assert {"approvals.workflow_id", "approvals.payload_json", "approvals.payload_hash", "approvals.expires_at"} <= added
    assert {"activity_logs.correlation_id", "activity_logs.target_id"} <= added
    assert "payload_hash" in {column["name"] for column in inspect(engine).get_columns("approvals")}
