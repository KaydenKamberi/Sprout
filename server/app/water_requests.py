"""The water-request expiry job (spec 10.3, 10.5; task card B9).

A water request the stake never answers expires after REQUEST_EXPIRY_H hours
(120 h, DEC-35). The hourly job run_request_expiry marks such requests expired,
with resolved_at set to the time of the run (B9 Stop-and-ask 2, approved). The
scheduler (started only when SPROUT_SCHEDULER=1, app/jobs/scheduler.py) runs it
hourly; tests call expire_requests directly and never start the scheduler.

A late answer still wins (B9 Stop-and-ask 3, approved): ingest_batch (10.1 step 10)
marks an expired request delivered or refused when the stake's manual event for it
arrives later. This module only touches rows still pending, so delivered, refused
and already-expired requests are never changed.
"""

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import WaterRequest

logger = logging.getLogger("sprout.water_requests")

# One named constant (spec 16.2), decided as DEC-35 on 15 Dec: 120 h, not 72 h.
REQUEST_EXPIRY_H = 120


def expire_requests(session: Session, now: datetime) -> int:
    """Expire every request still pending more than REQUEST_EXPIRY_H hours.

    `now` is naive UTC, the shape the DATETIME(3) columns store (spec 9.2). Every
    request with outcome "pending" whose requested_at is more than REQUEST_EXPIRY_H
    hours before `now` gets outcome "expired" and resolved_at = `now` (B9 answer 2).
    Returns how many rows it changed; the caller commits.
    """
    cutoff = now - timedelta(hours=REQUEST_EXPIRY_H)
    result = session.execute(
        update(WaterRequest)
        .where(WaterRequest.outcome == "pending", WaterRequest.requested_at < cutoff)
        .values(outcome="expired", resolved_at=now)
    )
    return result.rowcount


def run_request_expiry() -> None:
    """The job the scheduler runs: open its own session, expire, commit, log, close."""
    session = get_session()
    try:
        changed = expire_requests(session, datetime.now(UTC).replace(tzinfo=None))
        session.commit()
        logger.info("Request expiry: %d water request(s) marked expired", changed)
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
