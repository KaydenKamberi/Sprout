"""B9: the water-request expiry job and its scheduler registration (spec 10.3, 10.5).

The scheduler never runs in tests (it starts only when SPROUT_SCHEDULER=1), so the
tests call expire_requests and run_request_expiry directly, and list the registered
jobs through build_scheduler() without starting anything. The late-answer case proves
ingest_batch's existing behaviour (B9 Stop-and-ask 3, approved): an expired request
whose stake answers later still becomes delivered.
"""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from apscheduler.triggers.cron import CronTrigger

from app.ingest import ingest_batch
from app.jobs.scheduler import build_scheduler
from app.models import Account, Device, Plant, Species, WaterRequest
from app.schemas.upload import ReadingsUpload
from app.water_requests import REQUEST_EXPIRY_H, expire_requests, run_request_expiry

SERIAL = "SPROUT-901"


def now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)


def iso(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def make_request(db_session, plant_id, *, requested_at, **over) -> WaterRequest:
    request = WaterRequest(
        plant_id=plant_id, requested_at=requested_at, **{"outcome": "pending", **over}
    )
    db_session.add(request)
    db_session.commit()
    return request


def stale_request(db_session, plant_id) -> WaterRequest:
    """A request requested_at more than REQUEST_EXPIRY_H hours ago."""
    requested_at = now() - timedelta(hours=REQUEST_EXPIRY_H + 1)
    return make_request(db_session, plant_id, requested_at=requested_at)


@pytest.fixture
def stake(db_session):
    db_session.add(Account(id=1, email="dev@sprout.local", password_hash="x"))
    species = Species(
        common_name="Basil",
        scientific_name="Ocimum basilicum",
        days_between_waterings=Decimal("3.0"),
        light_hours=Decimal("6.0"),
        water_threshold_pct=Decimal("35.0"),
        source_url="https://example.edu/basil",
    )
    db_session.add(species)
    db_session.flush()
    plant = Plant(
        account_id=1,
        species_id=species.id,
        name="Basil",
        moisture_threshold=Decimal("35.0"),
        jar_capacity_ml=1000,
    )
    db_session.add(plant)
    db_session.flush()
    device = Device(serial=SERIAL, key_hash="x", account_id=1, plant_id=plant.id)
    db_session.add(device)
    db_session.commit()
    return device


def test_the_expiry_window_is_the_decided_120_hours():
    assert REQUEST_EXPIRY_H == 120  # DEC-35, not 72 h


def test_a_request_pending_past_the_window_expires(db_session, stake):
    request = stale_request(db_session, stake.plant_id)
    stamp = now()

    changed = expire_requests(db_session, stamp)
    db_session.commit()

    assert changed == 1
    db_session.expire_all()
    row = db_session.get(WaterRequest, request.id)
    assert row.outcome == "expired" and row.resolved_at == stamp


def test_a_request_pending_under_the_window_stays_pending(db_session, stake):
    request = make_request(
        db_session, stake.plant_id, requested_at=now() - timedelta(hours=REQUEST_EXPIRY_H - 1)
    )

    assert expire_requests(db_session, now()) == 0
    db_session.commit()

    db_session.expire_all()
    row = db_session.get(WaterRequest, request.id)
    assert row.outcome == "pending" and row.resolved_at is None


def test_delivered_refused_and_expired_requests_are_never_touched(db_session, stake):
    requested_at = now() - timedelta(hours=REQUEST_EXPIRY_H + 5)
    resolved = now() - timedelta(hours=REQUEST_EXPIRY_H + 4)
    delivered = make_request(
        db_session, stake.plant_id, requested_at=requested_at,
        outcome="delivered", resolved_at=resolved,
    )
    refused = make_request(
        db_session, stake.plant_id, requested_at=requested_at,
        outcome="refused", resolved_at=resolved,
    )
    expired = make_request(
        db_session, stake.plant_id, requested_at=requested_at,
        outcome="expired", resolved_at=resolved,
    )

    assert expire_requests(db_session, now()) == 0
    db_session.commit()

    db_session.expire_all()
    for request, outcome in [(delivered, "delivered"), (refused, "refused"), (expired, "expired")]:
        row = db_session.get(WaterRequest, request.id)
        assert row.outcome == outcome and row.resolved_at == resolved


def manual_upload(n: int, request_id: int | None) -> ReadingsUpload:
    t = now()
    return ReadingsUpload.model_validate(
        {
            "serial": SERIAL,
            "firmware_version": "1.0.0",
            "sent_time": iso(t),
            "sent_boot_id": 17,
            "sent_uptime_s": 106264,
            "dropped_count": 0,
            "readings": [
                {
                    "reading_id": f"{SERIAL}-R{n:06d}",
                    "boot_id": 17,
                    "uptime_s": 86400,
                    "device_time": iso(t - timedelta(minutes=5)),
                    "time_status": "synced",
                    "moisture_raw": 2025,
                    "moisture_pct": 42.5,
                    "lux": 8200,
                    "battery_mv": 3810,
                    "reservoir_low": False,
                    "sensor_fault": False,
                    "soil_temp_c": None,
                }
            ],
            "events": [
                {
                    "event_id": f"{SERIAL}-E{n:06d}",
                    "boot_id": 17,
                    "uptime_s": 69120,
                    "device_time": iso(t - timedelta(minutes=1)),
                    "time_status": "synced",
                    "duration_ms": 8400,
                    "trigger": "manual",
                    "request_id": request_id,
                    "moisture_before": 28.1,
                    "delivery": "ok",
                }
            ],
        }
    )


def test_an_expired_request_answered_later_still_becomes_delivered(db_session, stake):
    """B9 Stop-and-ask 3 (approved): the stake's answer wins over the expiry."""
    request = stale_request(db_session, stake.plant_id)
    expire_requests(db_session, now())
    db_session.commit()
    db_session.expire_all()
    assert db_session.get(WaterRequest, request.id).outcome == "expired"

    ingest_batch(db_session, stake, manual_upload(1, request.id), now())
    db_session.commit()

    db_session.expire_all()
    row = db_session.get(WaterRequest, request.id)
    assert row.outcome == "delivered" and row.resolved_at is not None


def test_run_request_expiry_expires_only_stale_pending_requests(db_session, stake):
    stale = stale_request(db_session, stake.plant_id)
    fresh = make_request(
        db_session, stake.plant_id, requested_at=now() - timedelta(hours=REQUEST_EXPIRY_H - 1)
    )

    run_request_expiry()

    db_session.expire_all()
    expired = db_session.get(WaterRequest, stale.id)
    assert expired.outcome == "expired" and expired.resolved_at is not None
    kept = db_session.get(WaterRequest, fresh.id)
    assert kept.outcome == "pending" and kept.resolved_at is None


def test_the_scheduler_registers_the_hourly_expiry_job():
    scheduler = build_scheduler()
    jobs = {job.id: job for job in scheduler.get_jobs()}

    assert "request_expiry" in jobs
    assert "database_backup" in jobs
    job = jobs["request_expiry"]
    assert isinstance(job.trigger, CronTrigger) and "minute='0'" in str(job.trigger)
    assert job.max_instances == 1 and job.coalesce is True
