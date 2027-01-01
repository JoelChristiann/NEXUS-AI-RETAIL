from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.account import PasswordChange, ProfileUpdate
from app.services.auth_service import hash_password, verify_password

router = APIRouter(prefix="/me", tags=["account"])


def serialize_user(user: User) -> dict:
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "workspace_name": user.workspace_name,
        "workspace": {"id": f"workspace-{user.id}", "name": user.workspace_name},
    }


@router.get("")
def get_me(user: User = Depends(get_current_user)):
    return serialize_user(user)


@router.patch("")
def update_me(payload: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    changes = payload.model_dump(exclude_unset=True)
    if changes.get("name"):
        user.name = changes["name"]
    if changes.get("workspace_name"):
        user.workspace_name = changes["workspace_name"]
    db.commit()
    db.refresh(user)
    return serialize_user(user)


@router.post("/password")
def change_password(payload: PasswordChange, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Password saat ini tidak sesuai.")
    if payload.new_password == payload.current_password:
        raise HTTPException(status_code=400, detail="Password baru harus berbeda dari password saat ini.")
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"status": "ok"}
