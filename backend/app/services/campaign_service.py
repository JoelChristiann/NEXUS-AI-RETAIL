"""Pembuatan strategi kampanye.

Prinsip: semua angka berasal dari analisis Pandas. Gemini hanya menulis narasi dari
ringkasan yang sudah dihitung. Hasilnya lalu diverifikasi: setiap angka di teks AI
harus muncul di data analisis, dan setiap channel yang diminta harus ada.
"""

from __future__ import annotations

import json
import re
from typing import Any

import httpx

from app.core.config import GEMINI_API_KEY, GEMINI_MODEL, GEMINI_TIMEOUT_SECONDS

GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
NUMBER_PATTERN = re.compile(r"\d{1,3}(?:\.\d{3})+|\d+")
MIN_CHECKED_NUMBER = 10  # Angka kecil (urutan minggu, jumlah channel) tidak diperiksa.
SECTION_FIELDS = ("title", "summary", "target_audience", "key_message")
CHANNEL_FIELDS = ("headline", "body", "cta")


def format_rupiah(value: float) -> str:
    return "Rp " + f"{value:,.0f}".replace(",", ".")


def build_brief(analytics: dict[str, Any], goal: str, channels: list[str]) -> dict[str, Any]:
    total = analytics["total_revenue"] or 0
    top_products = [
        {**item, "share_percent": round(item["revenue"] / total * 100) if total else 0}
        for item in analytics["top_products"]
    ]
    trend = analytics["sales_trend"]
    return {
        "goal": goal,
        "channels": channels,
        "total_revenue": analytics["total_revenue"],
        "units_sold": analytics["units_sold"],
        "transactions": analytics["transactions"],
        "unique_products": analytics["unique_products"],
        "date_range": analytics["date_range"],
        "top_products": top_products,
        "best_month": max(trend, key=lambda item: item["revenue"]) if trend else None,
        "weakest_month": min(trend, key=lambda item: item["revenue"]) if len(trend) > 1 else None,
    }


STRATEGIST_MARKER = "PERAN: STRATEGIST."
CONTENT_MARKER = "PERAN: CONTENT AGENT."


def fallback_strategy(brief: dict[str, Any]) -> dict[str, Any]:
    products = brief["top_products"]
    lead = products[0] if products else None
    lead_name = lead["product"] if lead else "produk utama Anda"
    lead_line = (
        f"{lead_name} menyumbang {lead['share_percent']}% dari revenue dengan {lead['units_sold']} unit terjual."
        if lead
        else "Data produk belum tersedia untuk ringkasan ini."
    )
    return {
        "title": f"Fokus pada {lead_name}",
        "summary": (
            f"Total revenue {format_rupiah(brief['total_revenue'])} dari {brief['transactions']} transaksi. "
            f"{lead_line}"
        ),
        "target_audience": "Pelanggan yang sudah pernah membeli produk teratas dan pelanggan baru di kategori yang sama.",
        "key_message": f"Tujuan kampanye: {brief['goal']}",
    }


def fallback_channels(brief: dict[str, Any]) -> list[dict[str, str]]:
    lead = brief["top_products"][0]["product"] if brief["top_products"] else "produk utama Anda"
    return [
        {
            "channel": channel,
            "headline": f"{lead}: pilihan favorit pelanggan",
            "body": (
                f"Tampilkan {lead} dengan bahasa sederhana di {channel}. "
                "Bukti penjualan yang sudah tercatat membantu membangun kepercayaan."
            ),
            "cta": "Pesan sekarang",
        }
        for channel in brief["channels"]
    ]


def fallback_calendar(brief: dict[str, Any]) -> list[dict[str, str]]:
    first = brief["channels"][0]
    return [
        {"week": "1", "focus": "Perkenalkan produk teratas", "action": f"Unggah konten perkenalan di {first}."},
        {"week": "2", "focus": "Bagikan alasan memilih", "action": "Tampilkan ulasan dan cara pemakaian produk."},
        {"week": "3", "focus": "Ajak pelanggan mencoba", "action": "Tawarkan promo terbatas kepada pelanggan lama."},
        {"week": "4", "focus": "Evaluasi hasil", "action": "Bandingkan penjualan minggu ini dengan periode sebelumnya."},
    ]


def fallback_content(brief: dict[str, Any]) -> dict[str, Any]:
    """Gabungan template deterministik. Dipakai bila Gemini tidak tersedia atau gagal."""
    return {
        "strategy": fallback_strategy(brief),
        "channels": fallback_channels(brief),
        "content_calendar": fallback_calendar(brief),
    }


def build_strategy_prompt(brief: dict[str, Any]) -> str:
    return (
        f"{STRATEGIST_MARKER} Anda menyusun strategi kampanye untuk UMKM retail Indonesia.\n"
        "Aturan ketat:\n"
        "- Gunakan HANYA angka yang tertera di DATA ANALISIS. Jangan membuat angka atau target baru.\n"
        "- Sebut hanya nama produk yang ada di top_products.\n"
        "- Keluarkan JSON saja, tanpa teks atau markdown lain.\n\n"
        f"DATA ANALISIS:\n{json.dumps(brief, ensure_ascii=False, indent=2)}\n\n"
        'Format JSON yang wajib: {"strategy": {"title": str, "summary": str, "target_audience": str, "key_message": str}}'
    )


def build_content_prompt(brief: dict[str, Any], revision_feedback: list[str] | None = None) -> str:
    feedback = ""
    if revision_feedback:
        feedback = "\nHASIL REVIEW SEBELUMNYA — perbaiki semua temuan ini:\n- " + "\n- ".join(revision_feedback) + "\n"
    return (
        f"{CONTENT_MARKER} Anda menulis materi pemasaran untuk UMKM retail Indonesia.\n"
        "Aturan ketat:\n"
        "- Gunakan HANYA angka yang tertera di DATA ANALISIS. Jangan membuat angka atau target baru.\n"
        "- Sebut hanya nama produk yang ada di top_products.\n"
        "- Keluarkan JSON saja, tanpa teks atau markdown lain.\n\n"
        f"DATA ANALISIS:\n{json.dumps(brief, ensure_ascii=False, indent=2)}\n{feedback}\n"
        'Format JSON yang wajib: {"channels": [{"channel": str, "headline": str, "body": str, "cta": str}], '
        '"content_calendar": [{"week": str, "focus": str, "action": str}]}\n'
        f"Buat tepat satu entri di channels untuk setiap channel berikut: {', '.join(brief['channels'])}."
    )


def _strip_code_fence(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[1] if "\n" in cleaned else cleaned[3:]
        cleaned = cleaned.rsplit("```", 1)[0]
    return cleaned.strip()


def gemini_json(prompt: str) -> Any:
    """Satu panggilan Gemini yang diminta menjawab JSON. Dipakai oleh setiap agent LLM."""
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY belum diatur.")
    active_model = GEMINI_MODEL
    gen_config: dict[str, Any] = {"responseMimeType": "application/json", "temperature": 0.6}
    if active_model.startswith("gemini-2.5"):
        gen_config["thinkingConfig"] = {"thinkingBudget": 0}
    body = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": gen_config,
    }
    with httpx.Client(timeout=GEMINI_TIMEOUT_SECONDS) as client:
        response = client.post(
            GEMINI_ENDPOINT.format(model=active_model),
            json=body,
            headers={"x-goog-api-key": GEMINI_API_KEY},
        )
        if response.status_code == 404 and active_model != "gemini-2.5-flash":
            active_model = "gemini-2.5-flash"
            body["generationConfig"] = {
                "responseMimeType": "application/json",
                "temperature": 0.6,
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
    response.raise_for_status()
    parts = response.json()["candidates"][0]["content"]["parts"]
    text = next(
        (str(p["text"]) for p in reversed(parts) if isinstance(p, dict) and p.get("text") and not p.get("thought")),
        "",
    )
    return json.loads(_strip_code_fence(text))


def normalize_strategy(raw: Any) -> dict[str, str]:
    strategy = raw.get("strategy") if isinstance(raw, dict) else None
    if not isinstance(strategy, dict):
        raise ValueError("Respons strategist tidak memiliki objek 'strategy'.")
    return {field: str(strategy.get(field, "")).strip() for field in SECTION_FIELDS}


def normalize_channels(raw: Any, channels: list[str]) -> list[dict[str, str]]:
    if not isinstance(raw, dict) or not isinstance(raw.get("channels"), list):
        raise ValueError("Respons content agent tidak memiliki daftar 'channels'.")
    by_name = {
        str(item.get("channel", "")).strip().lower(): item for item in raw["channels"] if isinstance(item, dict)
    }
    normalized = []
    for channel in channels:
        item = by_name.get(channel.lower())
        if item is None:
            raise ValueError(f"Channel '{channel}' tidak ada dalam respons content agent.")
        normalized.append({"channel": channel, **{field: str(item.get(field, "")).strip() for field in CHANNEL_FIELDS}})
    return normalized


def normalize_calendar(raw: Any) -> list[dict[str, str]]:
    calendar = raw.get("content_calendar", []) if isinstance(raw, dict) else []
    if not isinstance(calendar, list):
        raise ValueError("'content_calendar' harus berupa daftar.")
    return [
        {
            "week": str(item.get("week", "")).strip(),
            "focus": str(item.get("focus", "")).strip(),
            "action": str(item.get("action", "")).strip(),
        }
        for item in calendar[:8]
        if isinstance(item, dict)
    ]


def normalize_content(raw: Any, channels: list[str]) -> dict[str, Any]:
    """Gabungan dari hasil strategist dan content agent dalam satu objek."""
    return {
        "strategy": normalize_strategy(raw),
        "channels": normalize_channels(raw, channels),
        "content_calendar": normalize_calendar(raw),
    }


def run_strategist(brief: dict[str, Any]) -> dict[str, Any]:
    if not GEMINI_API_KEY:
        return {"strategy": fallback_strategy(brief), "generator": "fallback",
                "notes": ["GEMINI_API_KEY belum diatur; strategist memakai template fallback."]}
    try:
        return {"strategy": normalize_strategy(gemini_json(build_strategy_prompt(brief))), "generator": "gemini", "notes": []}
    except Exception as exc:
        return {"strategy": fallback_strategy(brief), "generator": "fallback",
                "notes": [f"Strategist: Gemini tidak dapat digunakan ({type(exc).__name__}); memakai template fallback."]}


def run_content(brief: dict[str, Any], revision_feedback: list[str] | None = None) -> dict[str, Any]:
    if not GEMINI_API_KEY:
        return {"channels": fallback_channels(brief), "content_calendar": fallback_calendar(brief), "generator": "fallback",
                "notes": ["GEMINI_API_KEY belum diatur; content agent memakai template fallback."]}
    try:
        raw = gemini_json(build_content_prompt(brief, revision_feedback))
        return {
            "channels": normalize_channels(raw, brief["channels"]),
            "content_calendar": normalize_calendar(raw),
            "generator": "gemini",
            "notes": [],
        }
    except Exception as exc:
        return {"channels": fallback_channels(brief), "content_calendar": fallback_calendar(brief), "generator": "fallback",
                "notes": [f"Content agent: Gemini tidak dapat digunakan ({type(exc).__name__}); memakai template fallback."]}


def combine_generators(*generators: str) -> str:
    unique = set(generators)
    if unique == {"gemini"}:
        return "gemini"
    if unique == {"fallback"}:
        return "fallback"
    return "mixed"


def _allowed_numbers(value: Any, found: set[int] | None = None) -> set[int]:
    found = set() if found is None else found
    if isinstance(value, bool):
        return found
    if isinstance(value, (int, float)):
        found.add(int(round(value)))
    elif isinstance(value, str):
        found.update(int(piece) for piece in re.findall(r"\d+", value))
    elif isinstance(value, dict):
        for item in value.values():
            _allowed_numbers(item, found)
    elif isinstance(value, list):
        for item in value:
            _allowed_numbers(item, found)
    return found


def _collect_strings(value: Any, texts: list[str]) -> list[str]:
    if isinstance(value, str):
        texts.append(value)
    elif isinstance(value, dict):
        for item in value.values():
            _collect_strings(item, texts)
    elif isinstance(value, list):
        for item in value:
            _collect_strings(item, texts)
    return texts


def verify_campaign(content: dict[str, Any], brief: dict[str, Any]) -> dict[str, Any]:
    allowed = _allowed_numbers(brief)
    numbers_in_text: list[int] = []
    for text in _collect_strings(content, []):
        for token in NUMBER_PATTERN.findall(text):
            value = int(token.replace(".", ""))
            if value >= MIN_CHECKED_NUMBER:
                numbers_in_text.append(value)

    unverified = sorted({number for number in numbers_in_text if number not in allowed})
    missing_channels = sorted(set(brief["channels"]) - {item["channel"] for item in content["channels"]})
    empty_fields = [
        f"channels[{index}].{field}"
        for index, item in enumerate(content["channels"])
        for field in CHANNEL_FIELDS
        if not str(item.get(field, "")).strip()
    ]
    empty_fields += [f"strategy.{field}" for field in SECTION_FIELDS if not content["strategy"].get(field, "").strip()]

    status = "passed" if not (unverified or missing_channels or empty_fields) else "needs_review"
    return {
        "status": status,
        "checked_numbers": len(numbers_in_text),
        "unverified_numbers": unverified,
        "missing_channels": missing_channels,
        "empty_fields": empty_fields,
        "checks": [
            "Angka di teks dicocokkan dengan hasil analisis Pandas",
            "Setiap channel yang diminta tersedia",
            "Tidak ada bagian strategi atau channel yang kosong",
        ],
    }


def generate_campaign(analytics: dict[str, Any], goal: str, channels: list[str]) -> dict[str, Any]:
    """Jalur manual (Campaign Studio). Workflow memanggil agent yang sama satu per satu dan mencatat jejaknya."""
    brief = build_brief(analytics, goal, channels)
    strategist = run_strategist(brief)
    writer = run_content(brief)
    content = {"strategy": strategist["strategy"], "channels": writer["channels"], "content_calendar": writer["content_calendar"]}
    verification = verify_campaign(content, brief)
    verification["generator_notes"] = strategist["notes"] + writer["notes"]
    return {
        "brief": brief,
        "content": content,
        "verification": verification,
        "generator": combine_generators(strategist["generator"], writer["generator"]),
    }
