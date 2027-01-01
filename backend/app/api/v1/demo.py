from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.services.demo_service import seed_demo_data, seed_year_demo_data

router = APIRouter(prefix="/demo", tags=["demo"])


@router.post("/seed", status_code=status.HTTP_201_CREATED)
def seed_demo(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    inserted = seed_demo_data(db, user)
    if inserted is None:
        raise HTTPException(status_code=409, detail="Workspace sudah memiliki produk. Data contoh tidak dimasukkan.")
    return {"message": "Data contoh berhasil dimasukkan.", **inserted}


@router.post("/seed-year", status_code=status.HTTP_201_CREATED)
def seed_year_demo(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        inserted = seed_year_demo_data(db, user)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"message": "Sample monitoring tahun 2026 berhasil dimuat.", **inserted}
