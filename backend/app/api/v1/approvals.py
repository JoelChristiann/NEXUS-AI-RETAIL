import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.v1._helpers import utc_iso
from app.core.config import EXPORT_DIR
from app.core.database import get_db
from app.models.approval import Approval
from app.models.campaign import Campaign
from app.models.user import User
from app.models.workflow import ToolExecution, Workflow
from app.schemas.operations import ApprovalCreate
from app.services.activity_service import record_activity
from app.services.export_service import content_hash, payload_is_intact, render_export
from app.services.workflow_service import InvalidTransition, transition

router = APIRouter(prefix="/approvals", tags=["approvals"])

APPROVAL_STATUSES = ("pending", "approved", "rejected", "expired", "cancelled")
EXECUTABLE_TYPE = "export_campaign"


def _execution_key(approval_id: str) -> str:
    return f"approval:{approval_id}:execute"


def _find_execution(db: Session, approval_id: str) -> ToolExecution | None:
    return db.query(ToolExecution).filter(ToolExecution.idempotency_key == _execution_key(approval_id)).first()


def _expired(item: Approval) -> bool:
    if item.expires_at is None:
        return False
    expires = item.expires_at.replace(tzinfo=timezone.utc) if item.expires_at.tzinfo is None else item.expires_at
    return expires < datetime.now(timezone.utc)


def _mark_expired(db: Session, item: Approval) -> None:
    item.status = "expired"
    item.decided_at = datetime.now(timezone.utc)
    if item.workflow_id:
        workflow = db.get(Workflow, item.workflow_id)
        if workflow is not None and workflow.status == "AWAITING_APPROVAL":
            transition(workflow, "EXPIRED")
    db.commit()


def serialize_approval(db: Session, item: Approval) -> dict:
    return {
        "id": item.id,
        "code": item.code,
        "type": item.type,
        "title": item.title,
        "requested_by": item.requested_by,
        "approved_by": item.approved_by,
        "status": item.status,
        "risk": item.risk,
        "workflow_id": item.workflow_id,
        "payload": json.loads(item.payload_json or "{}"),
        "payload_intact": payload_is_intact(item),
        "executable": item.type == EXECUTABLE_TYPE,
        "executed": _find_execution(db, item.id) is not None,
        "expires_at": utc_iso(item.expires_at),
        "created_at": utc_iso(item.created_at),
        "decided_at": utc_iso(item.decided_at),
    }


def get_owned_approval(db: Session, approval_id: str, user: User) -> Approval:
    item = db.query(Approval).filter(Approval.id == approval_id, Approval.owner_id == user.id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Approval tidak ditemukan.")
    return item


@router.get("")
def list_approvals(
    status_filter: str | None = Query(default=None, alias="status"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Approval).filter(Approval.owner_id == user.id)
    if status_filter:
        if status_filter not in APPROVAL_STATUSES:
            raise HTTPException(status_code=422, detail="Status approval tidak dikenal.")
        query = query.filter(Approval.status == status_filter)
    items = query.order_by(Approval.created_at.desc()).all()
    for item in items:
        if item.status == "pending" and _expired(item):
            _mark_expired(db, item)
    if status_filter:
        items = [item for item in items if item.status == status_filter]
    return {"items": [serialize_approval(db, item) for item in items], "total": len(items)}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_approval(payload: ApprovalCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    count = db.query(Approval).filter(Approval.owner_id == user.id).count()
    item = Approval(
        id=str(uuid.uuid4()),
        code=f"APR-{count + 1:03d}",
        owner_id=user.id,
        type=payload.type,
        title=payload.title,
        requested_by=user.name,
        status="pending",
        risk=payload.risk,
        payload_json="{}",
        payload_hash=None,
        created_at=datetime.now(timezone.utc),
    )
    db.add(item)
    record_activity(db, user.id, user.name, "approval_requested", f"Approval {item.code} diajukan: {item.title}", target_id=item.id)
    db.commit()
    db.refresh(item)
    return serialize_approval(db, item)


def _decide(approval_id: str, decision: str, user: User, db: Session) -> dict:
    item = get_owned_approval(db, approval_id, user)
    if item.status == "pending" and _expired(item):
        _mark_expired(db, item)
    if item.status != "pending":
        detail = {
            "expired": "Approval sudah kedaluwarsa. Ajukan ulang tindakan tersebut.",
            "cancelled": "Workflow sudah dibatalkan.",
        }.get(item.status, "Approval ini sudah diproses sebelumnya.")
        raise HTTPException(status_code=409, detail=detail)
    if decision == "approved" and not payload_is_intact(item):
        raise HTTPException(status_code=409, detail="Payload berubah sejak diajukan. Persetujuan tidak dapat diberikan.")

    item.status = "approved" if decision == "approved" else "rejected"
    item.approved_by = user.name
    item.decided_at = datetime.now(timezone.utc)
    workflow = db.get(Workflow, item.workflow_id) if item.workflow_id else None
    if workflow is not None:
        transition(workflow, "APPROVED" if decision == "approved" else "REJECTED")
    verb = "disetujui" if decision == "approved" else "ditolak"
    record_activity(
        db, user.id, user.name, f"approval_{item.status}", f"Approval {item.code} {verb}: {item.title}",
        workflow_id=item.workflow_id, correlation_id=workflow.correlation_id if workflow else None, target_id=item.id,
    )
    db.commit()
    db.refresh(item)
    return serialize_approval(db, item)


@router.post("/{approval_id}/approve")
def approve_approval(approval_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _decide(approval_id, "approved", user, db)


@router.post("/{approval_id}/reject")
def reject_approval(approval_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _decide(approval_id, "rejected", user, db)


@router.post("/{approval_id}/execute")
def execute_approval(approval_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Menjalankan tindakan yang sudah disetujui. Hanya status approved yang boleh dieksekusi, dan hanya sekali."""
    item = get_owned_approval(db, approval_id, user)

    previous = _find_execution(db, item.id)
    if previous is not None and previous.status == "COMPLETED":
        return {**json.loads(previous.result_json or "{}"), "idempotent": True}

    if item.status == "pending" and _expired(item):
        _mark_expired(db, item)
    messages = {
        "pending": "Approval belum disetujui. Tindakan tidak dijalankan.",
        "rejected": "Approval ditolak. Tindakan tidak dijalankan.",
        "expired": "Approval sudah kedaluwarsa. Tindakan tidak dijalankan.",
        "cancelled": "Workflow dibatalkan. Tindakan tidak dijalankan.",
    }
    if item.status != "approved":
        raise HTTPException(status_code=409, detail=messages.get(item.status, "Status approval tidak mengizinkan eksekusi."))
    if item.type != EXECUTABLE_TYPE:
        raise HTTPException(status_code=409, detail="Approval ini tidak memiliki tindakan yang dapat dijalankan.")
    if not payload_is_intact(item):
        raise HTTPException(status_code=409, detail="Payload berubah sejak disetujui. Tindakan dibatalkan.")

    payload = json.loads(item.payload_json)
    campaign = db.query(Campaign).filter(Campaign.id == payload["campaign_id"], Campaign.owner_id == user.id).first()
    if campaign is None:
        raise HTTPException(status_code=409, detail="Kampanye sumber sudah dihapus. Tindakan tidak dijalankan.")
    if content_hash(campaign) != payload["content_sha256"]:
        raise HTTPException(status_code=409, detail="Konten kampanye berubah sejak disetujui. Ajukan approval baru.")

    workflow = db.get(Workflow, item.workflow_id) if item.workflow_id else None
    correlation_id = workflow.correlation_id if workflow else None
    try:
        if workflow is not None:
            transition(workflow, "EXECUTING")
            db.commit()
        exported_at = datetime.now(timezone.utc)
        filename, mime_type, text = render_export(campaign, item, payload["format"], exported_at)
        (EXPORT_DIR / f"{item.id}-{filename}").write_text(text, encoding="utf-8")
        result = {
            "status": "completed",
            "approval_id": item.id,
            "format": payload["format"],
            "filename": filename,
            "mime_type": mime_type,
            "content": text,
            "exported_at": exported_at.isoformat(),
        }
        db.add(ToolExecution(
            id=str(uuid.uuid4()),
            owner_id=user.id,
            workflow_id=item.workflow_id,
            agent_name="export",
            tool_name="export_campaign",
            status="COMPLETED",
            input_hash=payload_hash_of(item),
            result_json=json.dumps(result, ensure_ascii=False),
            idempotency_key=_execution_key(item.id),
            created_at=exported_at,
        ))
        if workflow is not None:
            transition(workflow, "COMPLETED")
        record_activity(
            db, user.id, user.name, "approval_executed", f"Ekspor {filename} dijalankan setelah approval {item.code}.",
            workflow_id=item.workflow_id, correlation_id=correlation_id, target_id=item.id,
        )
        db.commit()
    except IntegrityError:
        # Permintaan kembar yang lolos bersamaan: kembalikan hasil yang sudah tersimpan.
        db.rollback()
        existing = _find_execution(db, item.id)
        if existing is not None:
            return {**json.loads(existing.result_json or "{}"), "idempotent": True}
        raise HTTPException(status_code=409, detail="Eksekusi sedang berjalan. Coba lagi sebentar.")
    except (InvalidTransition, OSError) as exc:
        db.rollback()
        workflow = db.get(Workflow, item.workflow_id) if item.workflow_id else None
        if workflow is not None and workflow.status == "EXECUTING":
            transition(workflow, "FAILED")
            workflow.error_json = json.dumps({"error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False)
            db.commit()
        raise HTTPException(status_code=500, detail="Ekspor gagal. Status workflow ditandai gagal.")
    return result


def payload_hash_of(item: Approval) -> str:
    return item.payload_hash or ""
