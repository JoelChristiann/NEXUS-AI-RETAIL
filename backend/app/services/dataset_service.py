from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

COLUMN_SYNONYMS = {
    "transaction_date": ["date", "transaction_date", "tanggal", "tanggal_transaksi", "order_date"],
    "product_name": ["product", "product_name", "nama_produk", "produk", "item", "item_name"],
    "quantity": ["quantity", "qty", "jumlah", "units", "unit_sold", "kuantitas"],
    "unit_price": ["unit_price", "price", "harga", "harga_satuan", "selling_price"],
    "total_amount": ["total_amount", "revenue", "sales", "total", "subtotal", "total_penjualan"],
    "category": ["category", "kategori", "product_category", "jenis_produk"],
}


def ensure_dataset_path(db: Any, dataset: Any) -> Path:
    """Pulihkan file dataset dari database jika disk lokal/ephemeral sudah dibersihkan."""
    current_path = Path(dataset.storage_path)
    if current_path.exists():
        return current_path
    from app.core.config import UPLOAD_DIR
    from app.models.dataset import DatasetFile

    record = db.query(DatasetFile).filter(DatasetFile.dataset_id == dataset.id).first()
    if record is None or not record.content:
        return current_path
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    restored_path = UPLOAD_DIR / f"{dataset.id}{dataset.file_type}"
    restored_path.write_bytes(record.content)
    if dataset.storage_path != str(restored_path):
        dataset.storage_path = str(restored_path)
        db.add(dataset)
        db.commit()
    return restored_path


def read_dataset(path: str | Path, file_type: str) -> pd.DataFrame:
    file_path = Path(path)
    if file_type == ".csv":
        # utf-8-sig handles common CSV exports from spreadsheet software.
        try:
            return pd.read_csv(file_path, encoding="utf-8-sig")
        except UnicodeDecodeError:
            return pd.read_csv(file_path, encoding="latin-1")
    if file_type == ".xlsx":
        return pd.read_excel(file_path, engine="openpyxl")
    raise ValueError("Format file tidak didukung. Gunakan CSV atau XLSX.")


def clean_column_names(columns: list[Any]) -> list[str]:
    cleaned: list[str] = []
    for index, column in enumerate(columns):
        name = str(column).strip()
        cleaned.append(name if name else f"column_{index + 1}")
    return cleaned


def infer_mapping(columns: list[str]) -> dict[str, str | None]:
    normalized = {column.lower().strip().replace(" ", "_"): column for column in columns}
    mapping: dict[str, str | None] = {}
    for field, synonyms in COLUMN_SYNONYMS.items():
        mapping[field] = None
        for synonym in synonyms:
            if synonym in normalized:
                mapping[field] = normalized[synonym]
                break
    return mapping


def dataframe_preview(df: pd.DataFrame, limit: int = 8) -> list[dict[str, Any]]:
    safe = df.head(limit).copy()
    safe = safe.where(pd.notna(safe), None)
    return json.loads(safe.to_json(orient="records", date_format="iso", force_ascii=False))


def validate_dataframe(
    df: pd.DataFrame, mapping: dict[str, str | None], max_errors: int = 50
) -> dict[str, Any]:
    errors: list[dict[str, Any]] = []
    warnings: list[str] = []
    columns = set(df.columns.astype(str))

    required = ["transaction_date", "product_name", "quantity"]
    for field in required:
        selected = mapping.get(field)
        if not selected:
            errors.append({"row": None, "column": field, "message": f"Kolom untuk {field} belum dipilih."})
        elif selected not in columns:
            errors.append({"row": None, "column": field, "message": f"Kolom '{selected}' tidak ditemukan."})

    if not mapping.get("total_amount") and not mapping.get("unit_price"):
        errors.append({
            "row": None,
            "column": "total_amount",
            "message": "Pilih kolom total penjualan atau harga satuan agar revenue dapat dihitung.",
        })

    for field in ["unit_price", "total_amount", "category"]:
        selected = mapping.get(field)
        if selected and selected not in columns:
            errors.append({"row": None, "column": field, "message": f"Kolom '{selected}' tidak ditemukan."})

    if errors:
        return {
            "is_valid": False,
            "valid_rows": 0,
            "invalid_rows": len(df),
            "errors": errors[:max_errors],
            "warnings": warnings,
        }

    date_col = str(mapping["transaction_date"])
    product_col = str(mapping["product_name"])
    quantity_col = str(mapping["quantity"])
    parsed_dates = pd.to_datetime(df[date_col], errors="coerce", dayfirst=True, format="mixed")
    quantities = pd.to_numeric(df[quantity_col], errors="coerce")

    invalid_mask = parsed_dates.isna() | quantities.isna() | df[product_col].isna()
    for index in df.index[invalid_mask][:max_errors]:
        row_number = int(index) + 2  # Header row is row 1 in the uploaded file.
        if pd.isna(parsed_dates.loc[index]):
            errors.append({"row": row_number, "column": date_col, "message": "Tanggal tidak valid atau kosong."})
        if pd.isna(quantities.loc[index]):
            errors.append({"row": row_number, "column": quantity_col, "message": "Quantity harus berupa angka."})
        if pd.isna(df.loc[index, product_col]) or str(df.loc[index, product_col]).strip() == "":
            errors.append({"row": row_number, "column": product_col, "message": "Nama produk tidak boleh kosong."})

    amount_col = mapping.get("total_amount")
    price_col = mapping.get("unit_price")
    if amount_col:
        amounts = pd.to_numeric(df[str(amount_col)], errors="coerce")
        amount_invalid = amounts.isna()
        for index in df.index[amount_invalid][:max(0, max_errors - len(errors))]:
            errors.append({"row": int(index) + 2, "column": str(amount_col), "message": "Total penjualan harus berupa angka."})
        invalid_mask = invalid_mask | amount_invalid
    elif price_col:
        prices = pd.to_numeric(df[str(price_col)], errors="coerce")
        price_invalid = prices.isna()
        for index in df.index[price_invalid][:max(0, max_errors - len(errors))]:
            errors.append({"row": int(index) + 2, "column": str(price_col), "message": "Harga satuan harus berupa angka."})
        invalid_mask = invalid_mask | price_invalid

    if (quantities.dropna() < 0).any():
        warnings.append("Ditemukan quantity negatif. Periksa apakah data tersebut merupakan retur atau koreksi transaksi.")
    if len(df) < 10:
        warnings.append("Dataset berisi kurang dari 10 baris; analisis tren mungkin belum representatif.")

    invalid_rows = int(invalid_mask.sum())
    return {
        "is_valid": invalid_rows == 0,
        "valid_rows": int(len(df) - invalid_rows),
        "invalid_rows": invalid_rows,
        "errors": errors[:max_errors],
        "warnings": warnings,
    }


def calculate_analytics(df: pd.DataFrame, mapping: dict[str, str | None]) -> dict[str, Any]:
    date_col = str(mapping["transaction_date"])
    product_col = str(mapping["product_name"])
    quantity_col = str(mapping["quantity"])

    work = pd.DataFrame()
    work["date"] = pd.to_datetime(df[date_col], errors="coerce", dayfirst=True, format="mixed")
    work["product"] = df[product_col].astype(str)
    work["quantity"] = pd.to_numeric(df[quantity_col], errors="coerce")

    if mapping.get("total_amount"):
        work["revenue"] = pd.to_numeric(df[str(mapping["total_amount"])], errors="coerce")
    else:
        work["revenue"] = work["quantity"] * pd.to_numeric(df[str(mapping["unit_price"])], errors="coerce")

    work = work.dropna(subset=["date", "product", "quantity", "revenue"])
    total_revenue = float(work["revenue"].sum())
    units_sold = float(work["quantity"].sum())

    product_summary = (
        work.groupby("product", as_index=False)
        .agg(revenue=("revenue", "sum"), units_sold=("quantity", "sum"))
        .sort_values("revenue", ascending=False)
        .head(5)
    )
    top_products = [
        {
            "product": str(row.product),
            "revenue": round(float(row.revenue), 2),
            "units_sold": round(float(row.units_sold), 2),
        }
        for row in product_summary.itertuples(index=False)
    ]

    work["period"] = work["date"].dt.to_period("M").astype(str)
    trend = (
        work.groupby("period", as_index=False)["revenue"]
        .sum()
        .sort_values("period")
    )
    sales_trend = [
        {"period": str(row.period), "revenue": round(float(row.revenue), 2)}
        for row in trend.itertuples(index=False)
    ]

    return {
        "total_revenue": round(total_revenue, 2),
        "units_sold": round(units_sold, 2),
        "transactions": int(len(work)),
        "unique_products": int(work["product"].nunique()),
        "date_range": {
            "start": work["date"].min().date().isoformat() if not work.empty else None,
            "end": work["date"].max().date().isoformat() if not work.empty else None,
        },
        "top_products": top_products,
        "sales_trend": sales_trend,
        "calculation_note": "Revenue dihitung menggunakan total_amount dari dataset, atau quantity × unit_price jika total_amount tidak tersedia.",
    }
