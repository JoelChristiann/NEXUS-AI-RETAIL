"""Tool yang dapat dipanggil agent. Semua angka dihitung di sini, bukan oleh model bahasa."""

import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any

import pandas as pd
from sqlalchemy.orm import Session

from app.agents.registry import ensure_tool_allowed
from app.models.workflow import ToolExecution
from app.services.campaign_service import (
    build_brief,
    format_rupiah,
    run_content,
    run_strategist,
    verify_campaign,
)
from app.services.dataset_service import calculate_analytics

UNSUPPORTED_CLAIM_PATTERN = re.compile(
    r"(terbaik|nomor\s*1|no\.?\s*1|paling laris|100\s*%|garansi|terbukti|pasti untung|tanpa risiko)",
    re.IGNORECASE,
)


def summarize_sales(df: pd.DataFrame, mapping: dict[str, str | None], goal: str, channels: list[str]) -> dict[str, Any]:
    analytics = calculate_analytics(df, mapping)
    return {"analytics": analytics, "brief": build_brief(analytics, goal, channels)}


def derive_insights(analytics: dict[str, Any]) -> dict[str, Any]:
    insights: list[dict[str, Any]] = []
    total = analytics["total_revenue"] or 0
    top = analytics["top_products"]
    if top and total:
        share = round(top[0]["revenue"] / total * 100)
        insights.append({
            "type": "top_product",
            "text": f"{top[0]['product']} menyumbang {share}% dari total revenue.",
            "evidence": {"product": top[0]["product"], "share_percent": share, "revenue": top[0]["revenue"]},
        })
    trend = analytics["sales_trend"]
    if len(trend) > 1:
        best = max(trend, key=lambda item: item["revenue"])
        weakest = min(trend, key=lambda item: item["revenue"])
        insights.append({
            "type": "trend",
            "text": f"Periode terkuat {best['period']} ({format_rupiah(best['revenue'])}), terlemah {weakest['period']} ({format_rupiah(weakest['revenue'])}).",
            "evidence": {"best": best, "weakest": weakest},
        })
    return {
        "insights": insights,
        "caveats": ["Data demografi pelanggan tidak tersedia. Insight hanya berasal dari transaksi."],
    }


def generate_strategy(brief: dict[str, Any]) -> dict[str, Any]:
    return run_strategist(brief)


def generate_content(brief: dict[str, Any]) -> dict[str, Any]:
    return run_content(brief)


def revise_content(brief: dict[str, Any], content: dict[str, Any], findings: list[dict[str, Any]]) -> dict[str, Any]:
    """Meminta Content Agent menghasilkan ulang konten berdasarkan temuan verifier."""
    feedback = [item.get("message", "") for item in findings]
    return run_content(brief, revision_feedback=feedback)


def verify_content(
    content: dict[str, Any],
    brief: dict[str, Any],
    catalog_names: list[str] | None = None,
) -> dict[str, Any]:
    base = verify_campaign(content, brief)
    findings: list[dict[str, Any]] = []

    for number in base["unverified_numbers"]:
        findings.append({"severity": "error", "check": "angka", "message": f"Angka {number} tidak ada di hasil analisis."})
    for channel in base["missing_channels"]:
        findings.append({"severity": "error", "check": "channel", "message": f"Channel '{channel}' tidak ada di konten."})
    for field in base["empty_fields"]:
        findings.append({"severity": "error", "check": "kosong", "message": f"Field '{field}' kosong."})

    texts = _all_text(content)
    analysed = {item["product"] for item in brief.get("top_products", [])}
    for name in sorted(set(catalog_names or [])):
        if name and name not in analysed and any(name.lower() in text.lower() for text in texts):
            findings.append({
                "severity": "warning",
                "check": "nama_produk",
                "message": f"Produk '{name}' disebut, tetapi tidak ada di hasil analisis penjualan.",
            })
    for text in texts:
        match = UNSUPPORTED_CLAIM_PATTERN.search(text)
        if match:
            findings.append({
                "severity": "warning",
                "check": "klaim",
                "message": f"Klaim '{match.group(0)}' tidak didukung data dan perlu ditinjau.",
            })
            break

    has_error = any(item["severity"] == "error" for item in findings)
    return {
        **base,
        "status": "fail" if has_error else "pass",
        "findings": findings,
        "checks": [
            "Angka dicocokkan dengan hasil analisis Pandas",
            "Channel yang diminta tersedia",
            "Tidak ada bagian kosong",
            "Nama produk dicocokkan dengan hasil analisis",
            "Klaim yang tidak didukung data ditandai",
        ],
    }


def _all_text(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [text for item in value.values() for text in _all_text(item)]
    if isinstance(value, list):
        return [text for item in value for text in _all_text(item)]
    return []


TOOLS = {
    "summarize_sales": summarize_sales,
    "derive_insights": derive_insights,
    "generate_strategy": generate_strategy,
    "generate_content": generate_content,
    "revise_content": revise_content,
    "verify_content": verify_content,
}


def _hash(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str, ensure_ascii=False).encode()).hexdigest()


def invoke(
    db: Session,
    *,
    owner_id: str,
    workflow_id: str | None,
    agent_name: str,
    tool_name: str,
    public_inputs: dict[str, Any],
    **kwargs: Any,
) -> Any:
    """Memeriksa allowlist, menjalankan tool, lalu mencatat hasilnya di tool_executions."""
    ensure_tool_allowed(agent_name, tool_name)
    record = ToolExecution(
        id=str(uuid.uuid4()),
        owner_id=owner_id,
        workflow_id=workflow_id,
        agent_name=agent_name,
        tool_name=tool_name,
        status="RUNNING",
        input_hash=_hash({"tool": tool_name, **public_inputs}),
        created_at=datetime.now(timezone.utc),
    )
    db.add(record)
    db.commit()
    try:
        result = TOOLS[tool_name](**kwargs)
    except Exception as exc:
        record.status = "FAILED"
        record.result_json = json.dumps({"error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False)
        db.commit()
        raise
    record.status = "COMPLETED"
    record.result_json = json.dumps(result, ensure_ascii=False, default=str)
    db.commit()
    return result
