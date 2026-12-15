"""B9: Water now and Refill through the real endpoints (spec 10.3, 7.3, 13.2).

Each test builds its own rows: the CURRENT_USER account (id 1, spec 3.6), a second
account for the ownership tests, species, plants and stakes. The round trip (section 6,
test 7) runs through the real upload endpoint /api/readings — B3 and B5 are merged, so
the request is queued, sent, and answered exactly as on the bench. Every plant in these
tests is uncalibrated and has no readings, which also proves B9 answer 6 (Refill is
allowed while uncalibrated).
"""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.device_auth import hash_device_key
from app.main import app
from app.models import Account, Calibration, Device, Plant, Reading, Species, WaterRequest

KEY = "0123456789abcdef0123456789abcdef"

NO_DEVICE_409 = {
    "error": {
        "code": "no_device",
        "message": "This plant has no stake. Assign one on the Devices page",
    }
}
DEVICE_RETIRED_409 = {
    "error": {
        "code": "device_retired",
        "message": "This stake is retired, so it will not water. Un-retire it on the Devices page",
    }
}
ALREADY_PENDING_409 = {
    "error": {
        "code": "already_pending",
        "message": "This plant already has a pending water request",
    }
}
PLANT_NOT_FOUND_404 = {"error": {"code": "not_found", "message": "Plant not found"}}

REQUEST_KEYS = {"id", "state", "requested_at", "sent_at", "resolved_at"}

_serials = iter(range(800, 900))


def now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)


def iso(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


@pytest.fixture
def client():
    return TestClient(app)


def count(db_session, model) -> int:
    return db_session.scalar(select(func.count()).select_from(model))


def fresh(db_session) -> None:
    """Drop cached rows: the endpoints run in their own session and commit."""
    db_session.commit()
    db_session.expire_all()


def make_account(db_session, id: int = 1) -> Account:
    account = Account(id=id, email=f"dev{id}@sprout.local", password_hash="x", timezone="UTC")
    db_session.add(account)
    db_session.commit()
    return account


def make_species(db_session) -> Species:
    species = Species(
        common_name="Basil",
        scientific_name="Ocimum basilicum",
        days_between_waterings=Decimal("3.0"),
        light_hours=Decimal("6.0"),
        water_threshold_pct=Decimal("35.0"),
        source_url="https://example.edu/basil",
    )
    db_session.add(species)
    db_session.commit()
    return species


def make_plant(db_session, account: Account, species: Species, **over) -> Plant:
    plant = Plant(
        account_id=account.id,
        species_id=species.id,
        name="Basil",
        moisture_threshold=species.water_threshold_pct,
        jar_capacity_ml=1000,
        **over,
    )
    db_session.add(plant)
    db_session.commit()
    return plant


def make_device(db_session, account, plant=None, *, key=KEY, retired=False) -> Device:
    device = Device(
        serial=f"SPROUT-{next(_serials):03d}",
        key_hash=hash_device_key(key) if key is not None else "x",
        account_id=account.id if account else None,
        plant_id=plant.id if plant else None,
        ml_per_s=Decimal("3.0"),
        retired_at=now() if retired else None,
    )
    db_session.add(device)
    db_session.commit()
    return device


def water_now(client, plant_id: int, **kw):
    return client.post(f"/api/plants/{plant_id}/water-now", **kw)


def refill(client, plant_id: int, **kw):
    return client.post(f"/api/plants/{plant_id}/refill", **kw)


def planted(db_session, **over):
    """A CURRENT_USER plant with an active stake."""
    account = make_account(db_session)
    species = make_species(db_session)
    plant = make_plant(db_session, account, species, **over)
    device = make_device(db_session, account, plant)
    return plant, device


def upload_body(device: Device, n: int, event: dict | None = None) -> dict:
    t = now()
    return {
        "serial": device.serial,
        "firmware_version": "1.0.0",
        "sent_time": iso(t),
        "sent_boot_id": 1,
        "sent_uptime_s": 100000 + n,
        "dropped_count": 0,
        "readings": [
            {
                "reading_id": f"{device.serial}-R{n:06d}",
                "boot_id": 1,
                "uptime_s": 86400 + n,
                "device_time": iso(t - timedelta(minutes=2)),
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
        "events": [event] if event else [],
    }


def manual_event(device: Device, n: int, request_id: int, delivery: str) -> dict:
    return {
        "event_id": f"{device.serial}-E{n:06d}",
        "boot_id": 1,
        "uptime_s": 69120,
        "device_time": iso(now() - timedelta(minutes=1)),
        "time_status": "synced",
        "duration_ms": 8400,
        "trigger": "manual",
        "request_id": request_id,
        "moisture_before": 28.1,
        "delivery": delivery,
    }


def post_upload(client, device: Device, body: dict):
    return client.post(
        "/api/readings", json=body, headers={"Authorization": f"Bearer {KEY}"}
    )


def test_water_now_queues_a_pending_request(db_session, client):
    plant, _ = planted(db_session)

    response = water_now(client, plant.id)

    assert response.status_code == 202
    body = response.json()
    assert set(body) == REQUEST_KEYS
    assert body["state"] == "pending" and body["sent_at"] is None and body["resolved_at"] is None
    fresh(db_session)
    row = db_session.get(WaterRequest, body["id"])
    assert row is not None and row.plant_id == plant.id and row.outcome == "pending"
    assert row.requested_at is not None and row.sent_at is None


def test_a_second_water_now_while_one_is_pending_is_already_pending(db_session, client):
    plant, _ = planted(db_session)
    first = water_now(client, plant.id)
    assert first.status_code == 202

    second = water_now(client, plant.id)

    assert second.status_code == 409
    assert second.json() == ALREADY_PENDING_409
    fresh(db_session)
    assert count(db_session, WaterRequest) == 1


def test_a_retired_stake_blocks_both_endpoints(db_session, client):
    account = make_account(db_session)
    species = make_species(db_session)
    plant = make_plant(db_session, account, species, ml_since_refill=Decimal("250.0"))
    make_device(db_session, account, plant, retired=True)

    water = water_now(client, plant.id)
    jar = refill(client, plant.id)

    assert water.status_code == 409 and water.json() == DEVICE_RETIRED_409
    assert jar.status_code == 409 and jar.json() == DEVICE_RETIRED_409
    fresh(db_session)
    assert count(db_session, WaterRequest) == 0
    assert db_session.get(Plant, plant.id).ml_since_refill == Decimal("250.0")


def test_refill_resets_the_jar_estimate(db_session, client):
    plant, _ = planted(db_session, ml_since_refill=Decimal("250.5"))
    fresh(db_session)
    assert count(db_session, Calibration) == 0 and count(db_session, Reading) == 0

    response = refill(client, plant.id)

    assert response.status_code == 200
    assert response.json() == {"ml_since_refill": 0}
    fresh(db_session)
    assert db_session.get(Plant, plant.id).ml_since_refill == Decimal("0.0")


def test_the_water_request_object_shows_each_state(db_session, client):
    plant, _ = planted(db_session)
    request = WaterRequest(plant_id=plant.id, requested_at=now(), outcome="pending")
    db_session.add(request)
    db_session.commit()

    def state() -> str | None:
        return client.get(f"/api/plants/{plant.id}/water-requests").json()["state"]

    assert state() == "pending"

    request.sent_at = now()
    db_session.commit()
    assert state() == "sent"

    for outcome in ("delivered", "refused", "expired"):
        request.outcome = outcome
        request.resolved_at = now()
        db_session.commit()
        assert state() == outcome


def test_the_round_trip_pending_sent_delivered(db_session, client):
    """Section 6 test 7: queued, sent, answered with delivery ok, then the queue is empty."""
    plant, device = planted(db_session)

    queued = water_now(client, plant.id)
    assert queued.status_code == 202
    request_id = queued.json()["id"]

    first = post_upload(client, device, upload_body(device, 1))
    assert first.status_code == 200
    assert first.json()["water_request_id"] == request_id
    fresh(db_session)
    row = db_session.get(WaterRequest, request_id)
    assert row.outcome == "pending" and row.sent_at is not None
    assert client.get(f"/api/plants/{plant.id}/water-requests").json()["state"] == "sent"
    sent_at = row.sent_at

    second = post_upload(client, device, upload_body(device, 2))
    assert second.status_code == 200
    assert second.json()["water_request_id"] == request_id
    fresh(db_session)
    assert db_session.get(WaterRequest, request_id).sent_at == sent_at

    third = post_upload(
        client, device, upload_body(device, 3, manual_event(device, 1, request_id, "ok"))
    )
    assert third.status_code == 200
    fresh(db_session)
    row = db_session.get(WaterRequest, request_id)
    assert row.outcome == "delivered" and row.resolved_at is not None
    # ingest step 9: 8400 ms at 3.0 ml/s adds 25.2 ml to the jar estimate.
    assert db_session.get(Plant, plant.id).ml_since_refill == Decimal("25.2")

    fourth = post_upload(client, device, upload_body(device, 4))
    assert fourth.status_code == 200
    assert fourth.json()["water_request_id"] is None


def test_the_round_trip_refused(db_session, client):
    """Section 6 test 7, repeated with delivery refused: refused never adds volume."""
    plant, device = planted(db_session)

    queued = water_now(client, plant.id)
    request_id = queued.json()["id"]

    sent = post_upload(client, device, upload_body(device, 1))
    assert sent.json()["water_request_id"] == request_id

    answered = post_upload(
        client, device, upload_body(device, 2, manual_event(device, 1, request_id, "refused"))
    )
    assert answered.status_code == 200
    fresh(db_session)
    row = db_session.get(WaterRequest, request_id)
    assert row.outcome == "refused" and row.resolved_at is not None
    assert db_session.get(Plant, plant.id).ml_since_refill == Decimal("0.0")

    after = post_upload(client, device, upload_body(device, 3))
    assert after.json()["water_request_id"] is None


@pytest.mark.parametrize("plant_id", ["someone-elses", "9999"])
def test_another_accounts_plant_and_an_unknown_plant_are_404(db_session, client, plant_id):
    account = make_account(db_session, id=2)
    species = make_species(db_session)
    plant = make_plant(db_session, account, species)
    make_device(db_session, account, plant)
    planted(db_session)  # so the CURRENT_USER account exists too
    missing = "9999" if plant_id == "9999" else str(plant.id)

    water = water_now(client, missing)
    jar = refill(client, missing)

    assert water.status_code == 404 and water.json() == PLANT_NOT_FOUND_404
    assert jar.status_code == 404 and jar.json() == PLANT_NOT_FOUND_404


def test_a_plant_with_no_stake_gets_no_device_from_both(db_session, client):
    account = make_account(db_session)
    species = make_species(db_session)
    plant = make_plant(db_session, account, species, ml_since_refill=Decimal("250.0"))

    water = water_now(client, plant.id)
    jar = refill(client, plant.id)

    assert water.status_code == 409 and water.json() == NO_DEVICE_409
    assert jar.status_code == 409 and jar.json() == NO_DEVICE_409
    fresh(db_session)
    assert count(db_session, WaterRequest) == 0
    assert db_session.get(Plant, plant.id).ml_since_refill == Decimal("250.0")


def test_both_endpoints_take_no_body_and_no_content_type(db_session, client):
    plant, _ = planted(db_session)

    water = water_now(client, plant.id)
    jar = refill(client, plant.id)

    assert water.status_code == 202
    assert jar.status_code == 200


def test_a_body_that_is_sent_is_ignored_and_never_415(db_session, client):
    plant, _ = planted(db_session)

    water = water_now(
        client, plant.id, content=b'{"nope": 1}', headers={"Content-Type": "application/json"}
    )
    jar = refill(
        client, plant.id, content=b"garbage", headers={"Content-Type": "text/plain"}
    )

    assert water.status_code == 202 and water.json()["state"] == "pending"
    assert jar.status_code == 200 and jar.json() == {"ml_since_refill": 0}
