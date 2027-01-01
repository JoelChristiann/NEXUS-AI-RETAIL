"""Data contoh dari notebook Colab, dimasukkan ke akun yang masih kosong."""

import uuid
from datetime import date

from sqlalchemy.orm import Session

from app.models.approval import Approval
from app.models.product import Product
from app.models.sale import Sale
from app.models.user import User
from app.services.activity_service import record_activity

DEMO_PRODUCTS = [
    ("PRD-001", "NEXUS Starter", "Software", 1_500_000, 42, 15, "active"),
    ("PRD-002", "NEXUS Professional", "Software", 3_500_000, 18, 10, "active"),
    ("PRD-003", "NEXUS Enterprise", "Software", 8_500_000, 7, 8, "active"),
    ("PRD-004", "Training Basic", "Service", 750_000, 999, 0, "active"),
    ("PRD-005", "Training Advanced", "Service", 1_500_000, 999, 0, "active"),
]

# (id transaksi, tanggal, SKU produk, quantity, total, status)
DEMO_SALES = [
    ("TRX-1001", date(2026, 12, 1), "PRD-001", 8, 12_000_000, "completed"),
    ("TRX-1002", date(2026, 12, 2), "PRD-002", 3, 10_500_000, "completed"),
    ("TRX-1003", date(2026, 12, 3), "PRD-004", 5, 3_750_000, "completed"),
    ("TRX-1004", date(2026, 12, 5), "PRD-001", 4, 6_000_000, "completed"),
    ("TRX-1005", date(2026, 12, 7), "PRD-003", 1, 8_500_000, "completed"),
    ("TRX-1006", date(2026, 12, 9), "PRD-002", 2, 7_000_000, "completed"),
    ("TRX-1007", date(2026, 11, 1), "PRD-001", 12, 18_000_000, "completed"),
    ("TRX-1008", date(2026, 11, 2), "PRD-002", 6, 21_000_000, "completed"),
    ("TRX-1009", date(2026, 11, 5), "PRD-003", 2, 17_000_000, "completed"),
]

# Satu ringkasan transaksi per bulan untuk demo monitoring tahunan.
YEAR_DEMO_SALES = [
    ("YR-2026-01", date(2026, 1, 15), "PRD-001", 4, 6_000_000),
    ("YR-2026-02", date(2026, 2, 15), "PRD-002", 2, 7_000_000),
    ("YR-2026-03", date(2026, 3, 15), "PRD-003", 1, 8_500_000),
    ("YR-2026-04", date(2026, 4, 15), "PRD-001", 5, 7_500_000),
    ("YR-2026-05", date(2026, 5, 15), "PRD-002", 3, 10_500_000),
    ("YR-2026-06", date(2026, 6, 15), "PRD-004", 6, 4_500_000),
    ("YR-2026-07", date(2026, 7, 15), "PRD-001", 6, 9_000_000),
    ("YR-2026-08", date(2026, 8, 15), "PRD-002", 4, 14_000_000),
    ("YR-2026-09", date(2026, 9, 15), "PRD-003", 2, 17_000_000),
    ("YR-2026-10", date(2026, 10, 15), "PRD-001", 7, 10_500_000),
    ("YR-2026-11", date(2026, 11, 15), "PRD-002", 5, 17_500_000),
    ("YR-2026-12", date(2026, 12, 15), "PRD-003", 2, 17_000_000),
]

# (id, tipe, judul, diminta oleh, disetujui oleh, status, risiko)
DEMO_APPROVALS = [
    ("APR-001", "discount", "Diskon 25% untuk NEXUS Enterprise", "Citra Lestari", None, "pending", "medium"),
    ("APR-002", "inventory", "Reorder NEXUS Enterprise", "Danu Wijaya", "Bima Santoso", "approved", "low"),
]


def seed_demo_data(db: Session, user: User) -> dict[str, int] | None:
    """Mengembalikan jumlah data yang dimasukkan, atau None jika akun sudah punya produk."""
    has_products = db.query(Product.id).filter(Product.owner_id == user.id).first() is not None
    if has_products:
        return None

    product_ids: dict[str, str] = {}
    for sku, name, category, price, stock, reorder, status in DEMO_PRODUCTS:
        product = Product(
            id=str(uuid.uuid4()), owner_id=user.id, sku=sku, name=name, category=category,
            unit_price=float(price), cost_price=float(price) * 0.6, stock=stock, reorder_level=reorder, status=status,
        )
        db.add(product)
        product_ids[sku] = product.id

    for trx_id, sale_date, sku, quantity, total, status in DEMO_SALES:
        db.add(Sale(
            id=str(uuid.uuid4()), code=trx_id, owner_id=user.id, product_id=product_ids[sku],
            sale_date=sale_date, quantity=quantity, total=float(total), status=status,
        ))

    for approval_id, kind, title, requested_by, approved_by, status, risk in DEMO_APPROVALS:
        db.add(Approval(
            id=str(uuid.uuid4()), code=approval_id, owner_id=user.id, type=kind, title=title,
            requested_by=requested_by, approved_by=approved_by, status=status, risk=risk,
        ))

    record_activity(db, user.id, user.name, "demo_seeded", "Data contoh dimasukkan ke workspace.")
    db.commit()
    return {
        "products": len(DEMO_PRODUCTS),
        "sales": len(DEMO_SALES),
        "approvals": len(DEMO_APPROVALS),
    }


def seed_year_demo_data(db: Session, user: User) -> dict[str, int]:
    """Menambahkan transaksi satu tahun tanpa menggandakan data yang sudah ada."""
    products = {product.sku: product for product in db.query(Product).filter(Product.owner_id == user.id).all() if product.sku}
    if not products:
        raise ValueError("Muat data contoh dasar terlebih dahulu.")
    existing_codes = {code for (code,) in db.query(Sale.code).filter(Sale.owner_id == user.id).all()}
    inserted = 0
    for code, sale_date, sku, quantity, total in YEAR_DEMO_SALES:
        product = products.get(sku)
        if product is None or code in existing_codes:
            continue
        db.add(Sale(
            id=str(uuid.uuid4()), code=code, owner_id=user.id, product_id=product.id,
            sale_date=sale_date, quantity=quantity, total=float(total), status="completed",
        ))
        inserted += 1
    record_activity(db, user.id, user.name, "demo_year_seeded", f"Data monitoring tahun 2026 dimuat ({inserted} transaksi).")
    db.commit()
    return {"sales": inserted, "months": 12}
