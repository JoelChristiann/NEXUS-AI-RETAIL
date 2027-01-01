import pandas as pd

from app.services.campaign_service import (
    build_brief,
    fallback_content,
    normalize_content,
    verify_campaign,
)
from app.services.dataset_service import calculate_analytics, infer_mapping


def analytics_for_sample() -> dict:
    df = pd.DataFrame(
        {
            "date": ["2026-01-03", "2026-01-05", "2026-02-02", "2026-02-10"],
            "product_name": ["Arabica 250g", "Robusta 250g", "Arabica 250g", "Matcha 100g"],
            "quantity": [3, 5, 4, 2],
            "unit_price": [85000, 65000, 85000, 95000],
            "total_amount": [255000, 325000, 340000, 190000],
        }
    )
    return calculate_analytics(df, infer_mapping(list(df.columns)))


def test_fallback_content_passes_verification():
    analytics = analytics_for_sample()
    brief = build_brief(analytics, "Naikkan penjualan kopi", ["Instagram", "WhatsApp"])
    content = fallback_content(brief)
    result = verify_campaign(content, brief)
    assert result["status"] == "passed", result
    assert result["unverified_numbers"] == []


def test_verification_flags_numbers_not_present_in_analysis():
    analytics = analytics_for_sample()
    brief = build_brief(analytics, "Naikkan penjualan kopi", ["Instagram"])
    content = fallback_content(brief)
    content["strategy"]["summary"] = "Target baru: kenaikan revenue 987.654 minggu depan."
    result = verify_campaign(content, brief)
    assert result["status"] == "needs_review"
    assert 987654 in result["unverified_numbers"]


def test_normalize_content_rejects_responses_missing_a_requested_channel():
    raw = {
        "strategy": {"title": "t", "summary": "s", "target_audience": "a", "key_message": "k"},
        "channels": [{"channel": "Instagram", "headline": "h", "body": "b", "cta": "c"}],
        "content_calendar": [],
    }
    try:
        normalize_content(raw, ["Instagram", "WhatsApp"])
    except ValueError as exc:
        assert "WhatsApp" in str(exc)
    else:  # pragma: no cover - memastikan test gagal jika validasi tidak berjalan
        raise AssertionError("Channel yang hilang seharusnya ditolak.")


def test_normalize_content_keeps_only_requested_channels_in_order():
    raw = {
        "strategy": {"title": "t", "summary": "s", "target_audience": "a", "key_message": "k"},
        "channels": [
            {"channel": "WhatsApp", "headline": "h2", "body": "b2", "cta": "c2"},
            {"channel": "Instagram", "headline": "h1", "body": "b1", "cta": "c1"},
            {"channel": "TikTok", "headline": "extra", "body": "x", "cta": "x"},
        ],
        "content_calendar": [{"week": "1", "focus": "f", "action": "a"}],
    }
    content = normalize_content(raw, ["Instagram", "WhatsApp"])
    assert [item["channel"] for item in content["channels"]] == ["Instagram", "WhatsApp"]
    assert content["channels"][0]["headline"] == "h1"


def _gemini_like_response() -> dict:
    return {
        "strategy": {
            "title": "Fokus pada kopi arabica",
            "summary": "Kopi arabica memimpin penjualan periode ini.",
            "target_audience": "Pecinta kopi rumahan.",
            "key_message": "Seduhan favorit setiap hari.",
        },
        "channels": [{"channel": "Instagram", "headline": "Arabica pilihan", "body": "Cerita biji kopi.", "cta": "Coba sekarang"}],
        "content_calendar": [{"week": "1", "focus": "Perkenalan", "action": "Unggah foto seduhan."}],
    }


def _fake_gemini(prompt: str):
    """Membalas sesuai peran: strategist mendapat 'strategy', content agent mendapat channels dan kalender."""
    full = _gemini_like_response()
    if "PERAN: STRATEGIST." in prompt:
        return {"strategy": full["strategy"]}
    return {"channels": full["channels"], "content_calendar": full["content_calendar"]}


def test_gemini_output_is_used_when_it_passes_checks(monkeypatch):
    from app.services import campaign_service as service

    monkeypatch.setattr(service, "GEMINI_API_KEY", "dummy-key")
    monkeypatch.setattr(service, "gemini_json", _fake_gemini)
    result = service.generate_campaign(analytics_for_sample(), "Naikkan penjualan kopi", ["Instagram"])
    assert result["generator"] == "gemini"
    assert result["verification"]["status"] == "passed"


def test_gemini_failure_falls_back_and_records_the_reason(monkeypatch):
    from app.services import campaign_service as service

    def quota_exceeded(prompt):
        raise RuntimeError("kuota habis")

    monkeypatch.setattr(service, "GEMINI_API_KEY", "dummy-key")
    monkeypatch.setattr(service, "gemini_json", quota_exceeded)
    result = service.generate_campaign(analytics_for_sample(), "Naikkan penjualan kopi", ["Instagram"])
    assert result["generator"] == "fallback"
    assert result["verification"]["status"] == "passed"
    assert any("RuntimeError" in note for note in result["verification"]["generator_notes"])


def test_one_agent_failing_gives_mixed_generator(monkeypatch):
    from app.services import campaign_service as service

    def only_content_works(prompt):
        if "PERAN: STRATEGIST." in prompt:
            raise RuntimeError("strategist gagal")
        return {"channels": _gemini_like_response()["channels"], "content_calendar": []}

    monkeypatch.setattr(service, "GEMINI_API_KEY", "dummy-key")
    monkeypatch.setattr(service, "gemini_json", only_content_works)
    result = service.generate_campaign(analytics_for_sample(), "Naikkan penjualan kopi", ["Instagram"])
    assert result["generator"] == "mixed"
    assert result["content"]["strategy"]["title"].startswith("Fokus pada")
    assert result["verification"]["status"] == "passed"
