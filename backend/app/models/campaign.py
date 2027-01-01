from datetime import datetime, timezone

from sqlalchemy import DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Campaign(Base):
    __tablename__ = "campaigns"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    dataset_id: Mapped[str] = mapped_column(String(36), index=True, nullable=False)
    goal: Mapped[str] = mapped_column(Text, nullable=False)
    channels_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    brief_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    content_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    verification_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    generator: Mapped[str] = mapped_column(String(32), nullable=False, default="fallback")
    workflow_id: Mapped[str | None] = mapped_column(String(36), index=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
