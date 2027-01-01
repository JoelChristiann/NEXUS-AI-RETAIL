"""Hash payload approval dan pembuatan file ekspor kampanye."""

import csv
import hashlib
import io
import json
from datetime import datetime, timedelta, timezone
from typing import Any

from app.models.approval import Approval
from app.models.campaign import Campaign

EXPORT_FORMATS = ("json", "csv")


def canonical_hash(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def content_hash(campaign: Campaign) -> str:
    return canonical_hash(json.loads(campaign.content_json))


def build_export_payload(campaign: Campaign, export_format: str) -> dict[str, Any]:
    if export_format not in EXPORT_FORMATS:
        raise ValueError("Format ekspor tidak didukung.")
    return {
        "action": "export_campaign",
        "campaign_id": campaign.id,
        "format": export_format,
        "content_sha256": content_hash(campaign),
    }


def approval_expiry(hours: int) -> datetime:
    return datetime.now(timezone.utc) + timedelta(hours=hours)


def payload_is_intact(approval: Approval) -> bool:
    """Approval tanpa payload tidak punya apa-apa yang bisa diubah. Approval dengan payload harus cocok dengan hash-nya."""
    if approval.payload_hash is None:
        return approval.payload_json in ("", "{}")
    return canonical_hash(json.loads(approval.payload_json)) == approval.payload_hash


def render_export(campaign: Campaign, approval: Approval, export_format: str, exported_at: datetime) -> tuple[str, str, str]:
    """Mengembalikan (nama file, tipe MIME, isi)."""
    content = json.loads(campaign.content_json)
    if export_format == "json":
        document = {
            "campaign_id": campaign.id,
            "workflow_id": campaign.workflow_id,
            "goal": campaign.goal,
            "channels": json.loads(campaign.channels_json),
            "brief": json.loads(campaign.brief_json),
            "content": content,
            "verification": json.loads(campaign.verification_json),
            "approved_by": approval.approved_by,
            "approved_at": approval.decided_at.isoformat() if approval.decided_at else None,
            "exported_at": exported_at.isoformat(),
            "content_sha256": content_hash(campaign),
        }
        return f"kampanye-{campaign.id[:8]}.json", "application/json", json.dumps(document, ensure_ascii=False, indent=2)

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["channel", "headline", "body", "cta"])
    for item in content["channels"]:
        writer.writerow([item["channel"], item["headline"], item["body"], item["cta"]])
    return f"kampanye-{campaign.id[:8]}.csv", "text/csv", buffer.getvalue()
