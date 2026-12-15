"""The APScheduler 3.x scheduler for the jobs in spec 10.5 (task card B16).

The scheduler runs inside the API process. sprout-api has exactly one uvicorn worker, so
each job runs exactly once (spec 5.1).

On/off switch: the scheduler starts only when the environment variable SPROUT_SCHEDULER is
exactly "1". The systemd unit (server/deploy/sprout-api.service) sets it on the live server.
Anywhere else (pytest, CI, a laptop) it is unset, so no job ever runs there by accident.
"""

import logging
import os
from datetime import UTC

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.jobs.backup import run_backup
from app.water_requests import run_request_expiry

logger = logging.getLogger("sprout.scheduler")

SCHEDULER_FLAG = "SPROUT_SCHEDULER"

_scheduler: BackgroundScheduler | None = None


def scheduler_enabled() -> bool:
    """True only when SPROUT_SCHEDULER=1. Off by default, so tests never start it."""
    return os.environ.get(SCHEDULER_FLAG) == "1"


# ---------------------------------------------------------------------------------------
# Job registration: every scheduled job (spec 10.5) is added here, and only here.
# Later cards (for example B10, alert evaluation) add their jobs to this function.
# All times are UTC.
# ---------------------------------------------------------------------------------------
def register_jobs(scheduler: BackgroundScheduler) -> None:
    # Database backup: daily 10:00 UTC (spec 10.5, 15.2, 16.2).
    scheduler.add_job(
        run_backup,
        CronTrigger(hour=10, minute=0, timezone=UTC),
        id="database_backup",
        name="Database backup (spec 15.2)",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    # Request expiry: hourly (spec 10.5), REQUEST_EXPIRY_H = 120 h (DEC-35, task card B9).
    scheduler.add_job(
        run_request_expiry,
        CronTrigger(minute=0, timezone=UTC),
        id="request_expiry",
        name="Request expiry (spec 10.5)",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )


def build_scheduler() -> BackgroundScheduler:
    """A scheduler with every job registered, not yet started."""
    scheduler = BackgroundScheduler(timezone=UTC)
    register_jobs(scheduler)
    return scheduler


def get_scheduler() -> BackgroundScheduler | None:
    """The running scheduler, or None when it has not been started."""
    return _scheduler


def _send_job_logs_to_stderr() -> None:
    """Make sprout.* INFO lines visible in the service log (journald reads stderr)."""
    sprout_logger = logging.getLogger("sprout")
    if not sprout_logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
        sprout_logger.addHandler(handler)
        sprout_logger.setLevel(logging.INFO)


def start_scheduler() -> BackgroundScheduler | None:
    """Start the scheduler if SPROUT_SCHEDULER=1; otherwise do nothing and return None."""
    global _scheduler
    if not scheduler_enabled():
        logger.info("Scheduler not started (%s is not 1)", SCHEDULER_FLAG)
        return None
    if _scheduler is not None and _scheduler.running:
        return _scheduler
    _send_job_logs_to_stderr()
    _scheduler = build_scheduler()
    _scheduler.start()
    logger.info("Scheduler started with jobs: %s", [job.id for job in _scheduler.get_jobs()])
    return _scheduler


def shutdown_scheduler() -> None:
    """Stop the scheduler if it is running. Safe to call when it never started."""
    global _scheduler
    if _scheduler is not None and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped")
    _scheduler = None
