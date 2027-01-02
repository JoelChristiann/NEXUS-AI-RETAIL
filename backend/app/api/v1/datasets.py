from __future__ import annotations

import json
import logging
import uuid
from datetime import timezone
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import MAX_UPLOAD_BYTES, UPLOAD_DIR
from app.core.database import get_db
from app.models.dataset import Dataset, DatasetFile
from app.models.user import User
from app.schemas.dataset import ValidateDatasetRequest
from app.services.dataset_service import (
    calculate_analytics,
    clean_column_names,
    dataframe_preview,
    ensure_dataset_path,
    infer_mapping,
    read_dataset,
    validate_dataframe,
)

router = APIRouter(prefix="/datasets", tags=["datasets"])
ALLOWED_EXTENSIONS = {".csv", ".xlsx"}
logger = logging.getLogger(__name__)


def serialize_dataset(dataset: Dataset, include_preview: bool = True) -> dict:
    created_at = dataset.created_at
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    return {
        "id": dataset.id,
        "filename": dataset.filename,
        "file_size": dataset.file_size,
        "file_type": dataset.file_type,
        "row_count": dataset.row_count,
        "columns": json.loads(dataset.columns_json),
        "status": dataset.status,
        "created_at": created_at.isoformat(),
        "preview": json.loads(dataset.preview_json) if include_preview else [],
        "auto_mapping": json.loads(dataset.auto_mapping_json),
    }


def get_dataset_or_404(db: Session, dataset_id: str, user: User) -> Dataset:
    # Dataset milik pengguna lain diperlakukan sama seperti yang tidak ada.
    dataset = (
        db.query(Dataset)
        .filter(Dataset.id == dataset_id, Dataset.owner_id == user.id)
        .first()
    )
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset tidak ditemukan.")
    return dataset


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    original_name = Path(file.filename or "dataset").name
    extension = Path(original_name).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Format file tidak didukung. Unggah file CSV atau XLSX.")

    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if not content:
        raise HTTPException(status_code=400, detail="File kosong.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail=f"Ukuran file melebihi batas {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")

    dataset_id = str(uuid.uuid4())
    stored_path = UPLOAD_DIR / f"{dataset_id}{extension}"
    stored_path.write_bytes(content)

    try:
        df = read_dataset(stored_path, extension)
        if df.empty:
            raise ValueError("Dataset tidak memiliki baris data.")
        df.columns = clean_column_names(list(df.columns))
        if len(df.columns) < 2:
            raise ValueError("Dataset minimal harus memiliki dua kolom.")
        columns = [str(column) for column in df.columns]
        auto_mapping = infer_mapping(columns)
        dataset = Dataset(
            id=dataset_id,
            owner_id=user.id,
            filename=original_name,
            storage_path=str(stored_path),
            file_size=len(content),
            file_type=extension,
            row_count=int(len(df)),
            columns_json=json.dumps(columns, ensure_ascii=False),
            preview_json=json.dumps(dataframe_preview(df), ensure_ascii=False, default=str),
            auto_mapping_json=json.dumps(auto_mapping, ensure_ascii=False),
            mapping_json="{}",
            status="uploaded",
        )
        db.add(dataset)
        db.merge(DatasetFile(dataset_id=dataset_id, content=content))
        db.commit()
        db.refresh(dataset)
        return serialize_dataset(dataset)
    except (ValueError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        stored_path.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail=f"Dataset tidak dapat dibaca: {exc}") from exc
    except SQLAlchemyError as exc:
        # Kesalahan database dipisahkan dari kesalahan isi file agar penyebabnya tidak keliru.
        db.rollback()
        stored_path.unlink(missing_ok=True)
        logger.exception("Gagal menyimpan metadata dataset ke database")
        raise HTTPException(
            status_code=500,
            detail=f"Gagal menyimpan dataset ke database ({type(exc.orig).__name__ if getattr(exc, 'orig', None) else type(exc).__name__}). Periksa log backend.",
        ) from exc
    except Exception as exc:
        stored_path.unlink(missing_ok=True)
        logger.exception("Gagal membaca file dataset")
        raise HTTPException(status_code=422, detail=f"Gagal membaca dataset. Periksa struktur file. ({type(exc).__name__})") from exc
    finally:
        await file.close()


@router.get("")
def list_datasets(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    datasets = (
        db.query(Dataset)
        .filter(Dataset.owner_id == user.id)
        .order_by(Dataset.created_at.desc())
        .all()
    )
    return {"items": [serialize_dataset(item, include_preview=False) for item in datasets], "total": len(datasets)}


@router.get("/{dataset_id}")
def get_dataset(dataset_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    dataset = get_dataset_or_404(db, dataset_id, user)
    return serialize_dataset(dataset)


@router.post("/{dataset_id}/validate")
def validate_dataset(
    dataset_id: str,
    request: ValidateDatasetRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = get_dataset_or_404(db, dataset_id, user)
    try:
        df = read_dataset(ensure_dataset_path(db, dataset), dataset.file_type)
        df.columns = clean_column_names(list(df.columns))
    except Exception as exc:
        raise HTTPException(status_code=422, detail="File dataset tidak dapat dibaca kembali.") from exc

    mapping = request.mapping.model_dump()
    result = validate_dataframe(df, mapping)
    dataset.mapping_json = json.dumps(mapping, ensure_ascii=False)
    dataset.status = "validated" if result["is_valid"] else "validation_failed"
    db.add(dataset)
    db.commit()

    return {
        "dataset_id": dataset.id,
        "status": dataset.status,
        "is_valid": result["is_valid"],
        "total_rows": len(df),
        "valid_rows": result["valid_rows"],
        "invalid_rows": result["invalid_rows"],
        "errors": result["errors"],
        "warnings": result["warnings"],
        "mapping": mapping,
    }


@router.post("/{dataset_id}/analytics")
def dataset_analytics(
    dataset_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = get_dataset_or_404(db, dataset_id, user)
    if dataset.status != "validated":
        raise HTTPException(status_code=409, detail="Dataset harus berhasil divalidasi sebelum dianalisis.")

    mapping = json.loads(dataset.mapping_json)
    try:
        df = read_dataset(ensure_dataset_path(db, dataset), dataset.file_type)
        df.columns = clean_column_names(list(df.columns))
        analytics = calculate_analytics(df, mapping)
    except Exception as exc:
        raise HTTPException(status_code=422, detail="Analisis gagal. Periksa kembali pemetaan kolom dataset.") from exc

    return {"dataset_id": dataset.id, "dataset_name": dataset.filename, **analytics}


class DatasetRename(BaseModel):
    filename: str = Field(min_length=1, max_length=200)


@router.patch("/{dataset_id}")
def rename_dataset(
    dataset_id: str,
    payload: DatasetRename,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = get_dataset_or_404(db, dataset_id, user)
    # Hanya nama tampilan yang berubah; path file di disk tetap memakai UUID.
    name = Path(payload.filename.strip()).name
    if not name:
        raise HTTPException(status_code=422, detail="Nama dataset tidak boleh kosong.")
    if not name.lower().endswith(dataset.file_type):
        name = f"{name}{dataset.file_type}"
    dataset.filename = name[:255]
    db.commit()
    db.refresh(dataset)
    return serialize_dataset(dataset)


@router.delete("/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dataset(dataset_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    dataset = get_dataset_or_404(db, dataset_id, user)
    Path(dataset.storage_path).unlink(missing_ok=True)
    db.query(DatasetFile).filter(DatasetFile.dataset_id == dataset.id).delete()
    db.delete(dataset)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
