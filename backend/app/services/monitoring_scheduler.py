"""Scheduler ringan tanpa dependency tambahan untuk monitoring lokal."""

import asyncio
import logging
from datetime import date, timedelta

from app.core.config import MONITORING_INTERVAL_SECONDS
from app.core.database import SessionLocal
from app.models.user import User
from app.services.monitoring_service import capture_daily_snapshot, evaluate_month

logger = logging.getLogger(__name__)


def run_monitoring_cycle(today: date | None = None) -> int:
    """Ambil snapshot untuk semua akun; pada tanggal 1 juga tutup bulan sebelumnya."""
    current = today or date.today()
    processed = 0
    with SessionLocal() as db:
        user_ids = [user_id for (user_id,) in db.query(User.id).all()]
    for user_id in user_ids:
        try:
            with SessionLocal() as db:
                capture_daily_snapshot(db, user_id, current)
                if current.day == 1:
                    previous = current - timedelta(days=1)
                    evaluate_month(db, user_id, previous.year, previous.month)
            processed += 1
        except Exception:
            logger.exception("Monitoring cycle gagal untuk owner_id=%s", user_id)
    return processed


async def monitoring_loop(stop_event: asyncio.Event) -> None:
    """Loop background yang bisa dihentikan saat aplikasi shutdown."""
    while not stop_event.is_set():
        await asyncio.to_thread(run_monitoring_cycle)
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=max(60, MONITORING_INTERVAL_SECONDS))
        except asyncio.TimeoutError:
            continue
