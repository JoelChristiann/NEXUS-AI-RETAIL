from typing import Literal

from pydantic import BaseModel, Field, field_validator

RiskLevel = Literal["low", "medium", "high"]


class ApprovalCreate(BaseModel):
    type: str = Field(min_length=3, max_length=32)
    title: str = Field(min_length=3, max_length=200)
    risk: RiskLevel = "medium"

    @field_validator("type", "title")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("type")
    @classmethod
    def reserved_type(cls, value: str) -> str:
        # Tipe ini hanya dibuat oleh workflow, agar payload selalu terikat hasil verifikasi.
        if value == "export_campaign":
            raise ValueError("Tipe approval ini dibuat otomatis oleh workflow.")
        return value


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)

    @field_validator("message")
    @classmethod
    def strip_message(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Pesan tidak boleh kosong.")
        return stripped
