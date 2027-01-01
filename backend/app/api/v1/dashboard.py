from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.approval import Approval
from app.models.product import Product
from app.models.sale import Sale
from app.models.user import User

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("")
def dashboard(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    revenue, transactions = (
        db.query(func.coalesce(func.sum(Sale.total), 0), func.count(Sale.id))
        .filter(Sale.owner_id == user.id, Sale.status == "completed")
        .one()
    )
    total_products = db.query(func.count(Product.id)).filter(Product.owner_id == user.id).scalar() or 0
    low_stock = (
        db.query(func.count(Product.id))
        .filter(Product.owner_id == user.id, Product.stock <= Product.reorder_level)
        .scalar()
        or 0
    )
    pending = (
        db.query(func.count(Approval.id))
        .filter(Approval.owner_id == user.id, Approval.status == "pending")
        .scalar()
        or 0
    )
    return {
        "total_revenue": float(revenue),
        "total_transactions": int(transactions),
        "total_products": int(total_products),
        "low_stock_products": int(low_stock),
        "pending_approvals": int(pending),
    }
