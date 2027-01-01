import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.activity_log import ActivityLog

MAX_SUMMARY_CHARS = 500


def record_activity(
    db: Session,
    owner_id: str,
    actor: str,
    action: str,
    summary: str,
    status: str = "completed",
    workflow_id: str | None = None,
    correlation_id: str | None = None,
    target_id: str | None = None,
) -> ActivityLog:
    """Menambahkan catatan aktivitas ke sesi database. Pemanggil yang melakukan commit,
    sehingga catatan tersimpan bersama perubahan data yang dicatatnya."""
    entry = ActivityLog(
        id=f"LOG-{uuid.uuid4().hex[:8].upper()}",
        owner_id=owner_id,
        actor=actor,
        action=action,
        summary=summary[:MAX_SUMMARY_CHARS],
        status=status,
        workflow_id=workflow_id,
        correlation_id=correlation_id,
        target_id=target_id,
        created_at=datetime.now(timezone.utc),
    )
    db.add(entry)
    return entry
