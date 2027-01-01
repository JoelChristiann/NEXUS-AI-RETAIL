from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.product import Product
from app.models.sale import Sale
from app.models.user import User

router = APIRouter(prefix="/sales", tags=["sales"])


@router.get("")
def list_sales(
    limit: int = Query(default=100, ge=1, le=500),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Penjualan hanya dibaca di sini. Tidak ada endpoint untuk mengubahnya.
    rows = (
        db.query(Sale, Product.name)
        .join(Product, Product.id == Sale.product_id)
        .filter(Sale.owner_id == user.id)
        .order_by(Sale.sale_date.desc(), Sale.code.desc())
        .limit(limit)
        .all()
    )
    items = [
        {
            "id": sale.id,
            "code": sale.code,
            "sale_date": sale.sale_date.isoformat(),
            "product_id": sale.product_id,
            "product_name": product_name,
            "quantity": sale.quantity,
            "total": sale.total,
            "status": sale.status,
        }
        for sale, product_name in rows
    ]
    return {"items": items, "total": len(items)}
