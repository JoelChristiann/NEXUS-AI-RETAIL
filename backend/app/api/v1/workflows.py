from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.models.workflow import Workflow
from app.schemas.campaign import CampaignCreate
from app.services.workflow_service import cancel_workflow, serialize_workflow, start_workflow

router = APIRouter(prefix="/workflows", tags=["workflows"])


def _owned(db: Session, workflow_id: str, user: User) -> Workflow:
    workflow = db.query(Workflow).filter(Workflow.id == workflow_id, Workflow.owner_id == user.id).first()
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow tidak ditemukan.")
    return workflow


@router.post("", status_code=status.HTTP_201_CREATED)
def create_workflow(payload: CampaignCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        workflow = start_workflow(db, user, payload)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return serialize_workflow(db, workflow)


@router.get("")
def list_workflows(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(Workflow).filter(Workflow.owner_id == user.id).order_by(Workflow.created_at.desc()).limit(50).all()
    items = [
        {
            "id": row.id,
            "objective": row.objective,
            "status": row.status,
            "correlation_id": row.correlation_id,
            "created_at": row.created_at.isoformat(),
        }
        for row in rows
    ]
    return {"items": items, "total": len(items)}


@router.get("/{workflow_id}")
def get_workflow(workflow_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return serialize_workflow(db, _owned(db, workflow_id, user))


@router.post("/{workflow_id}/cancel")
def cancel(workflow_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    workflow = _owned(db, workflow_id, user)
    try:
        cancel_workflow(db, workflow, user)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return serialize_workflow(db, workflow)
