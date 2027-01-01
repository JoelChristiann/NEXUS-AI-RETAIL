import json
import uuid
from calendar import monthrange
from datetime import date
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.monitoring import DailySalesSnapshot, MonthlyEvaluation
from app.models.product import Product
from app.models.sale import Sale


def filtered_sales(
    db: Session,
    owner_id: str,
    *,
    start_date: date,
    end_date: date,
    product_id: str | None = None,
    category: str | None = None,
) -> list[tuple[Sale, str, str | None, float]]:
    """Mengambil hanya transaksi selesai yang relevan dengan periode/filter user."""
    query = (
        db.query(Sale, Product.name, Product.category, Product.cost_price)
        .join(Product, Product.id == Sale.product_id)
        .filter(
            Sale.owner_id == owner_id,
            Sale.status == "completed",
            Sale.sale_date >= start_date,
            Sale.sale_date <= end_date,
        )
    )
    if product_id:
        query = query.filter(Sale.product_id == product_id)
    if category:
        query = query.filter(func.lower(Product.category) == category.strip().lower())
    return query.order_by(Sale.sale_date, Sale.code).all()


def build_filtered_summary(rows: list[tuple[Sale, str, str | None, float]]) -> dict[str, Any]:
    by_product: dict[str, dict[str, Any]] = {}
    for sale, name, _category, cost_price in rows:
        item = by_product.setdefault(name, {"product": name, "units_sold": 0, "revenue": 0.0, "estimated_profit": 0.0})
        item["units_sold"] += sale.quantity
        item["revenue"] += float(sale.total)
        item["estimated_profit"] += max(0.0, float(sale.total) - (sale.quantity * float(cost_price or 0)))
    products = sorted(by_product.values(), key=lambda item: item["revenue"], reverse=True)
    revenue = round(sum(float(sale.total) for sale, _name, _category, _cost in rows), 2)
    estimated_profit = round(sum(
        max(0.0, float(sale.total) - (sale.quantity * float(cost_price or 0)))
        for sale, _name, _category, cost_price in rows
    ), 2)
    for item in products:
        item["estimated_profit"] = round(item["estimated_profit"], 2)
    return {
        "transactions": len(rows),
        "units_sold": sum(sale.quantity for sale, _name, _category, _cost in rows),
        "total_revenue": revenue,
        "estimated_profit": estimated_profit,
        "profit_margin_percent": round(estimated_profit / revenue * 100, 2) if revenue else 0,
        "top_products": products[:10],
        "filtered_rows": len(rows),
    }


def capture_daily_snapshot(db: Session, owner_id: str, snapshot_date: date) -> DailySalesSnapshot:
    rows = filtered_sales(db, owner_id, start_date=snapshot_date, end_date=snapshot_date)
    summary = build_filtered_summary(rows)
    snapshot = db.query(DailySalesSnapshot).filter_by(owner_id=owner_id, snapshot_date=snapshot_date).one_or_none()
    if snapshot is None:
        snapshot = DailySalesSnapshot(id=str(uuid.uuid4()), owner_id=owner_id, snapshot_date=snapshot_date)
        db.add(snapshot)
    snapshot.transaction_count = summary["transactions"]
    snapshot.units_sold = summary["units_sold"]
    snapshot.revenue = summary["total_revenue"]
    snapshot.filtered_rows = summary["filtered_rows"]
    snapshot.metrics_json = json.dumps(summary, ensure_ascii=False)
    db.commit()
    db.refresh(snapshot)
    return snapshot


def evaluate_month(db: Session, owner_id: str, year: int, month: int) -> MonthlyEvaluation:
    start = date(year, month, 1)
    end = date(year, month, monthrange(year, month)[1])
    summary = build_filtered_summary(filtered_sales(db, owner_id, start_date=start, end_date=end))
    snapshots = (
        db.query(DailySalesSnapshot)
        .filter(
            DailySalesSnapshot.owner_id == owner_id,
            DailySalesSnapshot.snapshot_date >= start,
            DailySalesSnapshot.snapshot_date <= end,
        )
        .order_by(DailySalesSnapshot.snapshot_date)
        .all()
    )
    evaluation = {
        **summary,
        "period": {"year": year, "month": month, "start": start.isoformat(), "end": end.isoformat()},
        "snapshot_days": len(snapshots),
        "data_source": "sales_database_filtered_completed",
        "notes": ["AI menerima ringkasan transaksi terfilter, bukan seluruh database mentah."],
    }
    row = db.query(MonthlyEvaluation).filter_by(owner_id=owner_id, year=year, month=month).one_or_none()
    if row is None:
        row = MonthlyEvaluation(id=str(uuid.uuid4()), owner_id=owner_id, year=year, month=month)
        db.add(row)
    row.evaluation_json = json.dumps(evaluation, ensure_ascii=False)
    db.commit()
    db.refresh(row)
    return row
