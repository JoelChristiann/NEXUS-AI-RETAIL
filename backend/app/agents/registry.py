"""Registry agent. Setiap agent hanya boleh memanggil tool yang tercantum di allowlist-nya."""

from dataclasses import dataclass


@dataclass(frozen=True)
class AgentSpec:
    name: str
    title: str
    kind: str  # "deterministic" (Pandas/aturan) atau "llm" (Gemini dengan fallback)
    tools: tuple[str, ...]
    description: str


AGENT_SPECS: dict[str, AgentSpec] = {
    spec.name: spec
    for spec in [
        AgentSpec(
            "orchestrator", "Orchestrator", "deterministic", (),
            "Memvalidasi permintaan dan membuat task plan dengan urutan dan dependensi agent.",
        ),
        AgentSpec(
            "data_agent", "Data Agent", "deterministic", ("summarize_sales",),
            "Menghitung revenue, unit, produk teratas, dan tren dengan Pandas, lalu menyusun brief. Tidak memakai AI untuk angka.",
        ),
        AgentSpec(
            "insight_agent", "Insight Agent", "deterministic", ("derive_insights",),
            "Menyusun temuan dari hasil Data Agent. Tidak menebak demografi pelanggan.",
        ),
        AgentSpec(
            "strategist", "Marketing Strategist", "llm", ("generate_strategy",),
            "Menyusun strategi kampanye (judul, target, pesan kunci) dari brief analisis. Gemini dengan template fallback.",
        ),
        AgentSpec(
            "content_agent", "Content Agent", "llm", ("generate_content", "revise_content"),
            "Menulis headline, caption, CTA per channel, dan kalender konten dari brief. Gemini dengan template fallback.",
        ),
        AgentSpec(
            "verification_agent", "Verification Agent", "deterministic", ("verify_content",),
            "Memeriksa angka, channel, nama produk, dan klaim yang tidak didukung data.",
        ),
    ]
}


class ToolNotAllowed(PermissionError):
    pass


def ensure_tool_allowed(agent_name: str, tool_name: str) -> None:
    spec = AGENT_SPECS.get(agent_name)
    if spec is None:
        raise ToolNotAllowed(f"Agent '{agent_name}' tidak terdaftar.")
    if tool_name not in spec.tools:
        raise ToolNotAllowed(f"Agent '{agent_name}' tidak diizinkan memanggil tool '{tool_name}'.")
