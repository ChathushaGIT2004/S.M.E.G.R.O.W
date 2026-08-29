from __future__ import annotations

import os
import threading
from contextlib import contextmanager

from sqlalchemy import text

from app.core.database import SessionLocal, engine

try:
    from apscheduler.schedulers.background import BackgroundScheduler
    from apscheduler.triggers.cron import CronTrigger
except ImportError:  # pragma: no cover - handled gracefully at runtime
    BackgroundScheduler = None
    CronTrigger = None


TIMEZONE = os.getenv("AI_SCHEDULER_TIMEZONE", "Asia/Colombo")
DAILY_HOUR = int(os.getenv("AI_DAILY_HOUR", "2"))
DAILY_MINUTE = int(os.getenv("AI_DAILY_MINUTE", "10"))
WEEKLY_DAY = os.getenv("AI_WEEKLY_DAY", "mon")
WEEKLY_HOUR = int(os.getenv("AI_WEEKLY_HOUR", "3"))
WEEKLY_MINUTE = int(os.getenv("AI_WEEKLY_MINUTE", "0"))
ENABLED = os.getenv("AI_SCHEDULER_ENABLED", "true").strip().lower() in {"1", "true", "yes", "on"}

_scheduler = None
_guard = threading.Lock()


@contextmanager
def _postgres_job_lock(lock_key: int):
    """Prevent duplicate scheduled batches when multiple backend workers exist."""
    conn = engine.connect()
    acquired = True
    try:
        if engine.dialect.name == "postgresql":
            acquired = bool(
                conn.execute(
                    text("SELECT pg_try_advisory_lock(:key)"),
                    {"key": lock_key},
                ).scalar()
            )
        yield acquired
    finally:
        try:
            if acquired and engine.dialect.name == "postgresql":
                conn.execute(
                    text("SELECT pg_advisory_unlock(:key)"),
                    {"key": lock_key},
                )
        finally:
            conn.close()


def _run_frequency(frequency: str, lock_key: int) -> None:
    from .service import service

    with _postgres_job_lock(lock_key) as acquired:
        if not acquired:
            print(f"[AI Scheduler] {frequency} batch skipped; another worker owns the advisory lock.")
            return

        db = SessionLocal()
        try:
            result = service.run_scheduled_frequency(db, frequency=frequency)
            print(f"[AI Scheduler] {frequency}: {result}")
        except Exception as exc:
            db.rollback()
            print(f"[AI Scheduler] {frequency} batch failed: {type(exc).__name__}: {exc}")
        finally:
            db.close()


def _run_daily() -> None:
    _run_frequency("DAILY", 7342001)


def _run_weekly() -> None:
    _run_frequency("WEEKLY", 7342002)


def start_ai_scheduler() -> None:
    global _scheduler

    if not ENABLED:
        print("[AI Scheduler] disabled by AI_SCHEDULER_ENABLED=false")
        return

    if BackgroundScheduler is None or CronTrigger is None:
        print("[AI Scheduler] APScheduler is not installed. Run: pip install APScheduler>=3.10,<4")
        return

    with _guard:
        if _scheduler is not None and _scheduler.running:
            return

        _scheduler = BackgroundScheduler(timezone=TIMEZONE)
        _scheduler.add_job(
            _run_daily,
            CronTrigger(
                hour=DAILY_HOUR,
                minute=DAILY_MINUTE,
                timezone=TIMEZONE,
            ),
            id="smegrow_ai_daily",
            replace_existing=True,
            coalesce=True,
            max_instances=1,
        )
        _scheduler.add_job(
            _run_weekly,
            CronTrigger(
                day_of_week=WEEKLY_DAY,
                hour=WEEKLY_HOUR,
                minute=WEEKLY_MINUTE,
                timezone=TIMEZONE,
            ),
            id="smegrow_ai_weekly",
            replace_existing=True,
            coalesce=True,
            max_instances=1,
        )
        _scheduler.start()
        print(
            "[AI Scheduler] started "
            f"daily={DAILY_HOUR:02d}:{DAILY_MINUTE:02d} "
            f"weekly={WEEKLY_DAY} {WEEKLY_HOUR:02d}:{WEEKLY_MINUTE:02d} "
            f"timezone={TIMEZONE}"
        )


def stop_ai_scheduler() -> None:
    global _scheduler
    with _guard:
        if _scheduler is not None and _scheduler.running:
            _scheduler.shutdown(wait=False)
        _scheduler = None


def scheduler_runtime_status() -> dict:
    running = bool(_scheduler is not None and getattr(_scheduler, "running", False))
    return {
        "enabled": bool(ENABLED and running),
        "configured": ENABLED,
        "dependency_available": BackgroundScheduler is not None,
        "timezone": TIMEZONE,
        "daily_schedule": f"{DAILY_HOUR:02d}:{DAILY_MINUTE:02d} daily",
        "weekly_schedule": f"{WEEKLY_DAY} {WEEKLY_HOUR:02d}:{WEEKLY_MINUTE:02d} weekly",
    }
