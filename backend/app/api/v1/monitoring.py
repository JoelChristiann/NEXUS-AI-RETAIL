from datetime import date
import json

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.services.monitoring_service import capture_daily_snapshot, evaluate_month, filtered_sales, build_filtered_summary

router = APIRouter(prefix="/monitoring", tags=["monitoring"])


@router.get("/filtered-summary")
def filtered_summary(
    start_date: date = Query(...),
    end_date: date = Query(...),
    product_id: str | None = None,
    category: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = filtered_sales(db, user.id, start_date=start_date, end_date=end_date, product_id=product_id, category=category)
    return {"filters": {"start_date": start_date, "end_date": end_date, "product_id": product_id, "category": category}, "summary": build_filtered_summary(rows)}


@router.post("/daily-snapshot")
def daily_snapshot(
    snapshot_date: date | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = capture_daily_snapshot(db, user.id, snapshot_date or date.today())
    return {"id": row.id, "date": row.snapshot_date, "metrics": json.loads(row.metrics_json)}


@router.post("/monthly-evaluation")
def monthly_evaluation(
    year: int = Query(..., ge=2000, le=2100),
    month: int = Query(..., ge=1, le=12),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = evaluate_month(db, user.id, year, month)
    return {"id": row.id, "year": row.year, "month": row.month, "evaluation": json.loads(row.evaluation_json)}
