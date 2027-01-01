from typing import Literal

from pydantic import BaseModel, Field, field_validator

STOCK_MAX = 10_000_000
ProductStatus = Literal["active", "inactive"]


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


class ProductCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    sku: str | None = Field(default=None, max_length=64)
    category: str | None = Field(default=None, max_length=80)
    unit_price: float = Field(ge=0, le=1_000_000_000_000)
    cost_price: float = Field(default=0, ge=0, le=1_000_000_000_000)
    stock: int = Field(default=0, ge=0, le=STOCK_MAX)
    reorder_level: int = Field(default=0, ge=0, le=STOCK_MAX)
    status: ProductStatus = "active"

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        return value.strip()

    @field_validator("sku", "category")
    @classmethod
    def clean_optional(cls, value: str | None) -> str | None:
        return _clean_optional(value)


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    sku: str | None = Field(default=None, max_length=64)
    category: str | None = Field(default=None, max_length=80)
    unit_price: float | None = Field(default=None, ge=0, le=1_000_000_000_000)
    cost_price: float | None = Field(default=None, ge=0, le=1_000_000_000_000)
    stock: int | None = Field(default=None, ge=0, le=STOCK_MAX)
    reorder_level: int | None = Field(default=None, ge=0, le=STOCK_MAX)
    status: ProductStatus | None = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None

    @field_validator("sku", "category")
    @classmethod
    def clean_optional(cls, value: str | None) -> str | None:
        return _clean_optional(value)
