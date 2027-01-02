"""NEXUS Business Agent.

Agent hanya membaca data bisnis milik pengguna lalu menjawab dalam Bahasa Indonesia.
Agent tidak pernah mengubah harga, transaksi, stok, atau approval. Jika Gemini tidak
tersedia, jawaban disusun dari data yang sama tanpa AI, sehingga demo tetap berjalan.
"""

from __future__ import annotations

import json
import time
from typing import Any

import httpx
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import GEMINI_API_KEY, GEMINI_MAX_OUTPUT_TOKENS, GEMINI_MODEL, GEMINI_RETRIES, GEMINI_TIMEOUT_SECONDS
from app.models.approval import Approval
from app.models.product import Product
from app.models.sale import Sale
from app.models.user import User
from app.services.activity_service import record_activity
from app.services.campaign_service import GEMINI_ENDPOINT, format_rupiah

AGENT_NAME_AI = "NEXUS Gemini Business Agent"
AGENT_NAME_LOCAL = "NEXUS Business Agent (mode lokal)"

SYSTEM_INSTRUCTION = """
Kamu adalah NEXUS Business Agent.

Tugas:
1. Menganalisis data bisnis yang diberikan.
2. Menjawab dalam bahasa Indonesia.
3. Memberikan rekomendasi yang jelas dan praktis.
4. Tidak mengarang angka atau data.
5. Tidak mengubah harga, transaksi, stok, atau data pengguna tanpa approval.
6. Jika tindakan berisiko, jelaskan bahwa approval manager diperlukan.
7. Gunakan format jawaban yang rapi dan mudah dipahami.
8. Tulis jawaban sampai selesai. Jangan berhenti hanya pada judul atau pembuka bagian.
""".strip()


def build_business_context(db: Session, owner_id: str) -> dict[str, Any]:
    products = db.query(Product).filter(Product.owner_id == owner_id).order_by(Product.name).all()
    revenue, transactions = (
        db.query(func.coalesce(func.sum(Sale.total), 0), func.count(Sale.id))
        .filter(Sale.owner_id == owner_id, Sale.status == "completed")
        .one()
    )
    pending = (
        db.query(Approval)
        .filter(Approval.owner_id == owner_id, Approval.status == "pending")
        .order_by(Approval.created_at)
        .all()
    )
    completed_sales = (
        db.query(Sale.sale_date, Sale.quantity, Sale.total, Product.name, Product.category)
        .join(Product, Product.id == Sale.product_id)
        .filter(Sale.owner_id == owner_id, Sale.status == "completed")
        .order_by(Sale.sale_date)
        .all()
    )
    monthly: dict[str, dict[str, Any]] = {}
    for sale_date, quantity, total, product_name, category in completed_sales:
        period = sale_date.strftime("%Y-%m")
        item = monthly.setdefault(period, {"period": period, "transactions": 0, "units_sold": 0, "revenue": 0.0, "top_products": {}})
        item["transactions"] += 1
        item["units_sold"] += int(quantity)
        item["revenue"] += float(total)
        product = item["top_products"].setdefault(product_name, {"product": product_name, "category": category, "units_sold": 0, "revenue": 0.0})
        product["units_sold"] += int(quantity)
        product["revenue"] += float(total)
    monthly_sales = []
    for item in monthly.values():
        item["revenue"] = round(item["revenue"], 2)
        item["top_products"] = sorted(item["top_products"].values(), key=lambda product: product["revenue"], reverse=True)[:5]
        monthly_sales.append(item)
    return {
        "products": [
            {
                "id": product.sku or product.id,
                "name": product.name,
                "category": product.category,
                "unit_price": product.unit_price,
                "stock": product.stock,
                "reorder_level": product.reorder_level,
            }
            for product in products
        ],
        "sales_summary": {
            "total_revenue": float(revenue),
            "total_transactions": int(transactions),
            "monthly_sales": monthly_sales,
        },
        "pending_approvals": [
            {"id": item.code, "title": item.title, "status": item.status, "risk": item.risk} for item in pending
        ],
    }


def build_prompt(context: dict[str, Any], message: str) -> str:
    return (
        "Data bisnis NEXUS:\n\n"
        f"{json.dumps(context, indent=2, ensure_ascii=False)}\n\n"
        "Pertanyaan pengguna:\n\n"
        f"{message}"
    )


def call_gemini(context: dict[str, Any], message: str) -> str:
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY belum diatur.")
    active_model = GEMINI_MODEL
    gen_config: dict[str, Any] = {"temperature": 0.4, "maxOutputTokens": max(GEMINI_MAX_OUTPUT_TOKENS, 4096)}
    if active_model.startswith("gemini-2.5"):
        gen_config["thinkingConfig"] = {"thinkingBudget": 0}
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
        "contents": [{"role": "user", "parts": [{"text": build_prompt(context, message)}]}],
        "generationConfig": gen_config,
    }
    response = None
    last_error: Exception | None = None
    for attempt in range(GEMINI_RETRIES + 1):
        try:
            with httpx.Client(timeout=GEMINI_TIMEOUT_SECONDS) as client:
                response = client.post(
                    GEMINI_ENDPOINT.format(model=active_model),
                    json=body,
                    headers={"x-goog-api-key": GEMINI_API_KEY},
                )
                if response.status_code == 404 and active_model != "gemini-2.5-flash":
                    active_model = "gemini-2.5-flash"
                    body["generationConfig"] = {
                        "temperature": 0.4,
                        "maxOutputTokens": max(GEMINI_MAX_OUTPUT_TOKENS, 4096),
                        "thinkingConfig": {"thinkingBudget": 0},
                    }
                    response = client.post(
                        GEMINI_ENDPOINT.format(model=active_model),
                        json=body,
                        headers={"x-goog-api-key": GEMINI_API_KEY},
                    )
                if response.status_code == 400 and "thinkingConfig" in body["generationConfig"]:
                    body["generationConfig"].pop("thinkingConfig", None)
                    response = client.post(
                        GEMINI_ENDPOINT.format(model=active_model),
                        json=body,
                        headers={"x-goog-api-key": GEMINI_API_KEY},
                    )
            if response.status_code not in {429, 500, 502, 503, 504} or attempt >= GEMINI_RETRIES:
                break
            time.sleep(0.5 * (attempt + 1))
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            last_error = exc
            if attempt >= GEMINI_RETRIES:
                raise RuntimeError(f"Gemini tidak dapat dihubungi setelah {attempt + 1} percobaan.") from exc
            time.sleep(0.5 * (attempt + 1))
    if response is None:
        raise RuntimeError("Gemini tidak mengembalikan respons.") from last_error
    response.raise_for_status()
    payload = response.json()
    candidate = (payload.get("candidates") or [{}])[0]
    finish_reason = candidate.get("finishReason")
    if finish_reason and finish_reason not in {"STOP", "FINISH_REASON_UNSPECIFIED", "MAX_TOKENS"}:
        raise RuntimeError(f"Respons Gemini berhenti karena {finish_reason}.")
    parts = candidate.get("content", {}).get("parts") or []
    text = "\n".join(
        str(part.get("text", ""))
        for part in parts
        if isinstance(part, dict) and not part.get("thought") and part.get("text")
    ).strip()
    if len(text) < 15 or text.endswith((":", "(", ",")):
        raise RuntimeError("Respons Gemini terlalu pendek atau terpotong.")
    return text


def build_local_reply(context: dict[str, Any]) -> str:
    """Jawaban deterministik dari data yang sama. Tidak memakai AI dan tidak mengarang angka."""
    low_stock = [
        item for item in context["products"] if item["stock"] <= item["reorder_level"]
    ]
    summary = context["sales_summary"]
    lines = [
        "Berikut ringkasan dari data workspace Anda (mode lokal, Gemini belum aktif):",
        "",
        f"- Total revenue completed: {format_rupiah(summary['total_revenue'])} dari {summary['total_transactions']} transaksi.",
    ]
    if summary.get("monthly_sales"):
        lines.append("- Ringkasan bulanan:")
        for item in summary["monthly_sales"]:
            lines.append(
                f"  - {item['period']}: {format_rupiah(item['revenue'])}, "
                f"{item['transactions']} transaksi, {item['units_sold']} unit."
            )
        highest = max(summary["monthly_sales"], key=lambda item: item["revenue"])
        lowest = min(summary["monthly_sales"], key=lambda item: item["revenue"])
        lines.append(
            f"- Revenue tertinggi: {highest['period']} ({format_rupiah(highest['revenue'])}); "
            f"terendah: {lowest['period']} ({format_rupiah(lowest['revenue'])})."
        )
        product_totals: dict[str, float] = {}
        for month in summary["monthly_sales"]:
            for product in month.get("top_products", []):
                product_totals[product["product"]] = product_totals.get(product["product"], 0) + product["revenue"]
        if product_totals:
            focus_product, focus_revenue = max(product_totals.items(), key=lambda item: item[1])
            lines.extend([
                "- Rekomendasi campaign bulan berikutnya:",
                f"  - Jadikan {focus_product} sebagai produk utama karena menghasilkan akumulasi revenue tertinggi ({format_rupiah(focus_revenue)}).",
                "  - Buat konten perbandingan manfaat produk, CTA pembelian, dan pantau revenue harian selama campaign.",
            ])
    if low_stock:
        lines.append("- Produk yang perlu diisi ulang (stok ≤ batas reorder):")
        for item in low_stock:
            lines.append(f"  - {item['name']} ({item['id']}): stok {item['stock']}, batas {item['reorder_level']}")
    else:
        lines.append("- Tidak ada produk yang perlu diisi ulang saat ini.")
    if context["pending_approvals"]:
        lines.append(f"- Approval menunggu keputusan: {len(context['pending_approvals'])}.")
        lines.append("  Tindakan yang berisiko, seperti diskon atau pengadaan, memerlukan approval manager.")
    return "\n".join(lines)


def ask_agent(db: Session, user: User, message: str) -> dict[str, Any]:
    context = build_business_context(db, user.id)
    generator = "gemini"
    note = None
    monthly_request = any(keyword in message.lower() for keyword in ("per bulan", "setiap bulan", "bulanan", "bulan 2026", "sepanjang tahun"))
    campaign_request = any(keyword in message.lower() for keyword in ("campaign", "kampanye", "strategi pemasaran", "rekomendasi penjualan"))
    try:
        if (monthly_request or campaign_request) and context["sales_summary"].get("monthly_sales"):
            # Angka laporan harus lengkap dan deterministik; Gemini dipakai untuk narasi bebas,
            # sedangkan tabel bulanan dibangun langsung dari database agar tidak terpotong.
            generator = "local"
            agent_name = AGENT_NAME_LOCAL
            reply = build_local_reply(context)
            note = "Analisis dihitung langsung dari database agar angka dan rekomendasi tampil lengkap."
        else:
            reply = call_gemini(context, message)
            agent_name = AGENT_NAME_AI
    except Exception as exc:  # Kunci belum diatur, jaringan, kuota, atau respons tidak terduga.
        generator = "local"
        agent_name = AGENT_NAME_LOCAL
        reply = build_local_reply(context)
        note = "GEMINI_API_KEY belum diatur." if not GEMINI_API_KEY else f"Gemini tidak dapat digunakan ({type(exc).__name__})."

    record_activity(
        db,
        owner_id=user.id,
        actor=user.name,
        action="gemini_chat" if generator == "gemini" else "agent_chat_local",
        summary=message,
    )
    db.commit()
    return {
        "reply": reply,
        "agent": agent_name,
        "status": "completed",
        "generator": generator,
        "note": note,
    }
