import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.product import Product
from app.models.user import User
from app.schemas.product import ProductCreate, ProductUpdate

router = APIRouter(prefix="/products", tags=["products"])


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def serialize_product(product: Product) -> dict:
    return {
        "id": product.id,
        "name": product.name,
        "sku": product.sku,
        "category": product.category,
        "unit_price": product.unit_price,
        "cost_price": product.cost_price,
        "stock": product.stock,
        "reorder_level": product.reorder_level,
        "status": product.status,
        "is_low_stock": product.stock <= product.reorder_level,
        "created_at": _utc(product.created_at).isoformat(),
        "updated_at": _utc(product.updated_at).isoformat(),
    }


def get_owned_product(db: Session, product_id: str, user: User) -> Product:
    product = db.query(Product).filter(Product.id == product_id, Product.owner_id == user.id).first()
    if product is None:
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan.")
    return product


@router.get("")
def list_products(
    q: str | None = Query(default=None, max_length=80),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Product).filter(Product.owner_id == user.id)
    if q and q.strip():
        pattern = f"%{q.strip().lower()}%"
        query = query.filter(
            or_(
                func.lower(Product.name).like(pattern),
                func.lower(Product.sku).like(pattern),
                func.lower(Product.category).like(pattern),
            )
        )
    items = query.order_by(func.lower(Product.name).asc()).all()
    return {"items": [serialize_product(item) for item in items], "total": len(items)}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_product(payload: ProductCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    product = Product(id=str(uuid.uuid4()), owner_id=user.id, **payload.model_dump())
    db.add(product)
    db.commit()
    db.refresh(product)
    return serialize_product(product)


@router.get("/{product_id}")
def get_product(product_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return serialize_product(get_owned_product(db, product_id, user))


@router.patch("/{product_id}")
def update_product(
    product_id: str,
    payload: ProductUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product = get_owned_product(db, product_id, user)
    for field, value in payload.model_dump(exclude_unset=True).items():
        # Kolom wajib tidak boleh dikosongkan lewat PATCH.
        if field in ("name", "unit_price", "stock", "reorder_level", "status") and value is None:
            continue
        setattr(product, field, value)
    db.commit()
    db.refresh(product)
    return serialize_product(product)


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(product_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    product = get_owned_product(db, product_id, user)
    db.delete(product)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
