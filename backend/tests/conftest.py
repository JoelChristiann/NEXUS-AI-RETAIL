import os
import tempfile
from pathlib import Path

# Atur environment SEBELUM modul aplikasi di-import, karena konfigurasi dibaca saat import.
# Default: SQLite sementara. Untuk menguji terhadap PostgreSQL, set TEST_DATABASE_URL, mis.
#   TEST_DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/nexus_test
# Database itu akan DIKOSONGKAN (schema public di-drop) lalu dimigrasi dengan Alembic.
_TEST_DIR = Path(tempfile.mkdtemp(prefix="nexus-ai-tests-"))
_PG_URL = os.getenv("TEST_DATABASE_URL", "")
os.environ["DATABASE_URL"] = _PG_URL or f"sqlite:///{_TEST_DIR / 'test.db'}"
os.environ["UPLOAD_DIR"] = str(_TEST_DIR / "uploads")
os.environ["GEMINI_API_KEY"] = ""  # Paksa jalur fallback agar test tidak memanggil API eksternal.
os.environ["JWT_SECRET"] = "test-secret-for-pytest-only-0123456789"

BACKEND_DIR = Path(__file__).resolve().parents[1]
SAMPLE_CSV = BACKEND_DIR.parent / "sample_data" / "sample_sales.csv"

if _PG_URL:
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, text

    _engine = create_engine(_PG_URL)
    with _engine.begin() as _conn:
        _conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        _conn.execute(text("CREATE SCHEMA public"))
    _engine.dispose()
    _cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    _cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    command.upgrade(_cfg, "head")
