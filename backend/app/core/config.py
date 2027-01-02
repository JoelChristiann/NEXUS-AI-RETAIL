from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
# Variabel dari backend/.env dimuat jika ada. Variabel environment yang sudah ada tidak ditimpa.
load_dotenv(BASE_DIR / ".env")


def normalize_database_url(url: str) -> str:
    """Pastikan URL PostgreSQL memakai driver psycopg v3 yang terpasang di requirements.txt."""
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://") :]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
    return cleaned


# Vercel menjalankan function pada filesystem aplikasi yang read-only. Data
# sementara harus diarahkan ke /tmp; deployment database permanen tetap
# menggunakan DATABASE_URL / POSTGRES_URL PostgreSQL pada environment produksi.
IS_VERCEL = os.getenv("VERCEL", "").lower() == "1"
RUNTIME_DIR = Path("/tmp/nexus-ai") if IS_VERCEL else BASE_DIR

# Mendukung DATABASE_URL maupun POSTGRES_URL (otomatis diinjeksi saat Connect Project di Vercel Storage Neon).
_RAW_DB_URL = (
    os.getenv("DATABASE_URL")
    or os.getenv("POSTGRES_URL")
    or f"sqlite:///{(RUNTIME_DIR / 'nexus.db').as_posix()}"
)
DATABASE_URL = normalize_database_url(_RAW_DB_URL)

CORS_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]
_DEFAULT_CORS_REGEX = r"https://.*\.vercel\.app" if IS_VERCEL else ""
CORS_ORIGIN_REGEX = os.getenv("CORS_ORIGIN_REGEX", _DEFAULT_CORS_REGEX).strip() or None

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "10"))
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(RUNTIME_DIR / "storage" / "uploads")))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Autentikasi (JWT). Ganti JWT_SECRET dengan string acak yang panjang sebelum demo publik.
_DEV_JWT_SECRET = "dev-only-change-me-please-use-a-long-random-string"
JWT_SECRET = os.getenv("JWT_SECRET", _DEV_JWT_SECRET)
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "720"))
if JWT_SECRET == _DEV_JWT_SECRET and os.getenv("APP_ENV", "development") == "production":
    raise RuntimeError("JWT_SECRET wajib diatur saat APP_ENV=production.")

# Gemini (generasi strategi kampanye). Kosongkan GEMINI_API_KEY untuk memakai template fallback.
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
GEMINI_TIMEOUT_SECONDS = float(os.getenv("GEMINI_TIMEOUT_SECONDS", "30"))
GEMINI_MAX_OUTPUT_TOKENS = int(os.getenv("GEMINI_MAX_OUTPUT_TOKENS", "3072"))
GEMINI_RETRIES = int(os.getenv("GEMINI_RETRIES", "2"))

# Monitoring otomatis. Aktifkan dengan MONITORING_SCHEDULER_ENABLED=true.
MONITORING_SCHEDULER_ENABLED = os.getenv("MONITORING_SCHEDULER_ENABLED", "false").lower() == "true"
MONITORING_INTERVAL_SECONDS = int(os.getenv("MONITORING_INTERVAL_SECONDS", "3600"))

# Ekspor hasil kampanye setelah approval, dan masa berlaku approval.
EXPORT_DIR = Path(os.getenv("EXPORT_DIR", str(RUNTIME_DIR / "storage" / "exports")))
EXPORT_DIR.mkdir(parents=True, exist_ok=True)
APPROVAL_TTL_HOURS = int(os.getenv("APPROVAL_TTL_HOURS", "24"))
