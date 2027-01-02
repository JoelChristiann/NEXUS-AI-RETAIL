import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

from app.api.v1.account import router as account_router
from app.api.v1.agent import router as agent_router
from app.api.v1.agents import router as agents_router
from app.api.v1.workflows import router as workflows_router
from app.api.v1.activity import router as activity_router
from app.api.v1.approvals import router as approvals_router
from app.api.v1.auth import router as auth_router
from app.api.v1.campaigns import router as campaigns_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.datasets import router as datasets_router
from app.api.v1.demo import router as demo_router
from app.api.v1.products import router as products_router
from app.api.v1.sales import router as sales_router
from app.api.v1.monitoring import router as monitoring_router
from app.core.config import CORS_ORIGIN_REGEX, CORS_ORIGINS, IS_VERCEL, MONITORING_SCHEDULER_ENABLED
from app.core.database import Base, engine
from app.models import ActivityLog, AgentMessage, AgentRun, Approval, Campaign, DailySalesSnapshot, Dataset, DatasetFile, MonthlyEvaluation, Product, Sale, ToolExecution, User, Workflow  # noqa: F401 - mendaftarkan metadata tabel
from app.services.monitoring_scheduler import monitoring_loop

# Kolom yang ditambahkan setelah versi awal. Database yang dibuat versi lama tidak otomatis memilikinya.
SCHEMA_UPGRADES: dict[str, dict[str, str]] = {
    "users": {
        "workspace_name": "ALTER TABLE users ADD COLUMN workspace_name VARCHAR(120) NOT NULL DEFAULT 'My Retail Business'",
    },
    "datasets": {
        "owner_id": "ALTER TABLE datasets ADD COLUMN owner_id VARCHAR(36)",
    },
    "approvals": {
        "workflow_id": "ALTER TABLE approvals ADD COLUMN workflow_id VARCHAR(36)",
        "payload_json": "ALTER TABLE approvals ADD COLUMN payload_json TEXT NOT NULL DEFAULT '{}'",
        "payload_hash": "ALTER TABLE approvals ADD COLUMN payload_hash VARCHAR(64)",
        "expires_at": "ALTER TABLE approvals ADD COLUMN expires_at TIMESTAMP",
    },
    "activity_logs": {
        "workflow_id": "ALTER TABLE activity_logs ADD COLUMN workflow_id VARCHAR(36)",
        "correlation_id": "ALTER TABLE activity_logs ADD COLUMN correlation_id VARCHAR(36)",
        "target_id": "ALTER TABLE activity_logs ADD COLUMN target_id VARCHAR(36)",
    },
    "campaigns": {
        "workflow_id": "ALTER TABLE campaigns ADD COLUMN workflow_id VARCHAR(36)",
    },
    "products": {
        "cost_price": "ALTER TABLE products ADD COLUMN cost_price NUMERIC(18, 2) NOT NULL DEFAULT 0",
        "stock": "ALTER TABLE products ADD COLUMN stock INTEGER NOT NULL DEFAULT 0",
        "reorder_level": "ALTER TABLE products ADD COLUMN reorder_level INTEGER NOT NULL DEFAULT 0",
        "status": "ALTER TABLE products ADD COLUMN status VARCHAR(16) NOT NULL DEFAULT 'active'",
    },
    "workflows": {
        "context_json": "ALTER TABLE workflows ADD COLUMN context_json TEXT NOT NULL DEFAULT '{}'",
        "revision_count": "ALTER TABLE workflows ADD COLUMN revision_count INTEGER NOT NULL DEFAULT 0",
    },
}


def ensure_schema_upgrades(bind: Engine = engine) -> list[str]:
    """Menambahkan kolom yang hilang pada tabel yang sudah ada. Mengembalikan daftar kolom yang ditambahkan."""
    inspector = inspect(bind)
    tables = set(inspector.get_table_names())
    added: list[str] = []
    for table, columns in SCHEMA_UPGRADES.items():
        if table not in tables:
            continue
        existing = {column["name"] for column in inspect(bind).get_columns(table)}
        for column, statement in columns.items():
            if column in existing:
                continue
            with bind.begin() as connection:
                connection.execute(text(statement))
            added.append(f"{table}.{column}")
    return added


logger = logging.getLogger(__name__)
_SCHEMA_READY = False


def init_db_schema_if_needed() -> None:
    global _SCHEMA_READY
    if _SCHEMA_READY:
        return
    if engine.dialect.name == "sqlite":
        Base.metadata.create_all(bind=engine)
        ensure_schema_upgrades(engine)
        _SCHEMA_READY = True
    elif IS_VERCEL or os.getenv("AUTO_CREATE_SCHEMA", "").lower() == "true":
        try:
            Base.metadata.create_all(bind=engine)
            ensure_schema_upgrades(engine)
            _SCHEMA_READY = True
        except Exception:
            logger.exception("Gagal menginisialisasi skema database otomatis pada startup serverless")


# SQLite (lokal) atau Serverless Vercel: pastikan tabel & upgrade kolom tersedia otomatis saat startup.
init_db_schema_if_needed()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db_schema_if_needed()
    stop_event = asyncio.Event()
    task = asyncio.create_task(monitoring_loop(stop_event)) if MONITORING_SCHEDULER_ENABLED else None
    try:
        yield
    finally:
        if task is not None:
            stop_event.set()
            await task


app = FastAPI(
    title="NEXUS AI API",
    description="Backend API untuk platform AI-powered retail marketing.",
    version="0.7.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_origin_regex=CORS_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(auth_router, prefix="/api/v1")
app.include_router(account_router, prefix="/api/v1")
app.include_router(datasets_router, prefix="/api/v1")
app.include_router(products_router, prefix="/api/v1")
app.include_router(campaigns_router, prefix="/api/v1")
app.include_router(dashboard_router, prefix="/api/v1")
app.include_router(sales_router, prefix="/api/v1")
app.include_router(monitoring_router, prefix="/api/v1")
app.include_router(approvals_router, prefix="/api/v1")
app.include_router(activity_router, prefix="/api/v1")
app.include_router(agent_router, prefix="/api/v1")
app.include_router(demo_router, prefix="/api/v1")
app.include_router(workflows_router, prefix="/api/v1")
app.include_router(agents_router, prefix="/api/v1")


@app.get("/", tags=["health"])
def root_info():
    return {
        "service": "nexus-ai-api",
        "version": app.version,
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health", tags=["health"])
def health_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        database_status = "connected"
    except Exception:
        database_status = "unavailable"
    return {
        "status": "ok" if database_status == "connected" else "degraded",
        "service": "nexus-ai-api",
        "version": app.version,
        "database": database_status,
        "database_engine": engine.dialect.name,
    }
