from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.v1._helpers import utc_iso
from app.core.database import get_db
from app.models.activity_log import ActivityLog
from app.models.user import User

router = APIRouter(prefix="/activity", tags=["activity"])


@router.get("")
def list_activity(
    limit: int = Query(default=100, ge=1, le=500),
    workflow_id: str | None = Query(default=None, max_length=36),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(ActivityLog).filter(ActivityLog.owner_id == user.id)
    if workflow_id:
        query = query.filter(ActivityLog.workflow_id == workflow_id)
    rows = query.order_by(ActivityLog.created_at.desc()).limit(limit).all()
    items = [
        {
            "id": row.id,
            "actor": row.actor,
            "action": row.action,
            "summary": row.summary,
            "status": row.status,
            "workflow_id": row.workflow_id,
            "correlation_id": row.correlation_id,
            "target_id": row.target_id,
            "created_at": utc_iso(row.created_at),
        }
        for row in rows
    ]
    return {"items": items, "total": len(items)}
