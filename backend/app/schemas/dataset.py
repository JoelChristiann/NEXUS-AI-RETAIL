from typing import Any

from pydantic import BaseModel, Field


class DatasetMapping(BaseModel):
    transaction_date: str = Field(min_length=1)
    product_name: str = Field(min_length=1)
    quantity: str = Field(min_length=1)
    unit_price: str | None = None
    total_amount: str | None = None
    category: str | None = None


class ValidateDatasetRequest(BaseModel):
    mapping: DatasetMapping


class DatasetSummary(BaseModel):
    id: str
    filename: str
    file_size: int
    file_type: str
    row_count: int
    columns: list[str]
    status: str
    created_at: str
    preview: list[dict[str, Any]] = []
    auto_mapping: dict[str, str | None] = {}


class ValidationResponse(BaseModel):
    dataset_id: str
    status: str
    is_valid: bool
    total_rows: int
    valid_rows: int
    invalid_rows: int
    errors: list[dict[str, Any]]
    warnings: list[str]
    mapping: dict[str, str | None]
