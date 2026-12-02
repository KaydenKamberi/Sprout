"""B3: POST /api/readings through the real endpoint (spec 10.1), with TestClient.

The tests post to the real app. Each creates its own stake in the test database with a
key stored only as hash_device_key(key); the plain key lives only in the test. The
contract example (docs/contract/examples/readings_upload.json) gives the body shape; its
fixed example times are rebased to now, because they would otherwise land in the future
relative to the test run and be rejected for age.
"""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api import readings as readings_module
from app.device_auth import hash_device_key
from app.main import app
from app.models import DataGap, Device, Event, Reading, RejectLog

KEY = "0123456789abcdef0123456789abcdef"
SERIAL = "SPROUT-001"
EXAMPLE = Path(__file__).resolve().parents[2] / "docs/contract/examples/readings_upload.json"
EXAMPLE_SENT = datetime(2026, 12, 8, 19, 31, 4)

UNAUTHORIZED_401 = {"error": {"code": "unauthorized", "message": "Missing or invalid device key"}}
INVALID_BODY_422 = {
    "error": {"code": "invalid_body", "message": "The upload body does not match the 8.1 format."}
}
SAFE_CONFIG = {
    "moisture_threshold": 0.0,
    "min_interval_hours": 720,
    "pump_duration_ms": 8400,
    "window_start_local": "11:30",
    "window_end_local": "12:40",
    "scan_step_min": 10,
    "tz_posix": "PST8PDT,M3.2.0,M11.1.0",
    "dry_raw": None,
    "wet_raw": None,
    "water_request_id": None,
    "reservoir_pct": None,
    "status": "attention",
}


def iso(t: datetime) -> str:
    if t.tzinfo is not None:
        t = t.astimezone(UTC).replace(tzinfo=None)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")  # second precision, like the firmware sends


def example_upload(now: datetime | None = None) -> dict:
    """The contract example with its times rebased around `now` (sent_time = now)."""
    now = now or datetime.now(UTC).replace(tzinfo=None)
    delta = now - EXAMPLE_SENT
    body = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    body["sent_time"] = iso(EXAMPLE_SENT + delta)
    body["readings"][0]["device_time"] = iso(datetime(2026, 12, 8, 14, 0) + delta)
    body["events"][0]["device_time"] = iso(datetime(2026, 12, 8, 9, 12) + delta)
    return body


def make_device(db_session, serial: str = SERIAL, key: str = KEY, retired: bool = False):
    device = Device(
        serial=serial,
        key_hash=hash_device_key(key),
        retired_at=datetime.now(UTC).replace(tzinfo=None) if retired else None,
    )
    db_session.add(device)
    db_session.commit()
    return device


def post(client, body, key: str | None = KEY, serial: str | None = None):
    if serial is not None:
        body = {**body, "serial": serial}
    headers = {"Authorization": f"Bearer {key}"} if key is not None else {}
    return client.post("/api/readings", json=body, headers=headers)


@pytest.fixture
def client():
    return TestClient(app)


def count(db_session, model) -> int:
    return db_session.scalar(select(func.count()).select_from(model))


def test_valid_batch_is_stored_and_gets_the_safe_no_plant_config(db_session, client):
    make_device(db_session)

    response = post(client, example_upload())

    assert response.status_code == 200
    assert response.json() == SAFE_CONFIG  # B3 Stop-and-ask 1, approved by Kayden
    reading = db_session.scalar(select(Reading))
    event = db_session.scalar(select(Event))
    assert reading.reading_id == "SPROUT-001-000123" and reading.plant_id is None
    assert event.event_id == "SPROUT-001-E000045" and event.plant_id is None


def test_the_same_batch_twice_stores_each_item_once(db_session, client):
    make_device(db_session)

    first = post(client, example_upload())
    second = post(client, example_upload())

    assert first.status_code == 200 and second.status_code == 200  # gate G15, server half
    assert count(db_session, Reading) == 1
    assert count(db_session, Event) == 1


@pytest.mark.parametrize(
    ("key", "serial"),
    [(None, None), ("the-wrong-key", None), (KEY, "SPROUT-999")],
)
def test_missing_or_wrong_key_or_unknown_serial_is_401(db_session, client, key, serial):
    make_device(db_session)

    response = post(client, example_upload(), key=key, serial=serial)

    assert response.status_code == 401
    assert response.json() == UNAUTHORIZED_401  # gate G17a through the real endpoint


@pytest.mark.parametrize("serial", ["SPROUT-ABC", "sprout-001", ""])
def test_a_malformed_serial_is_401_not_422(db_session, client, serial):
    make_device(db_session)

    response = post(client, example_upload(), serial=serial)

    assert response.status_code == 401
    assert response.json() == UNAUTHORIZED_401


def test_a_missing_serial_is_401(db_session, client):
    make_device(db_session)

    body = example_upload()
    del body["serial"]
    response = post(client, body)

    assert response.status_code == 401
    assert response.json() == UNAUTHORIZED_401


def test_a_retired_stake_with_the_right_key_gets_200(db_session, client):
    make_device(db_session, retired=True)

    response = post(client, example_upload())

    assert response.status_code == 200
    assert count(db_session, Reading) == 1


@pytest.mark.parametrize(
    "change",
    [
        lambda b: b["readings"][0].update(battery_mv="low"),
        lambda b: b.update(dropped_count=-1),
        lambda b: b.update(sent_boot_id=-1),
        lambda b: b.update(sent_uptime_s=-1),
    ],
)
def test_a_body_that_fails_the_model_is_422_in_the_10_6_shape(db_session, client, change):
    make_device(db_session)

    body = example_upload()
    change(body)
    response = post(client, body)

    assert response.status_code == 422
    assert response.json() == INVALID_BODY_422
    assert count(db_session, Reading) == 0


def test_bad_json_is_422_in_the_10_6_shape(db_session, client):
    make_device(db_session)

    response = client.post(
        "/api/readings", content=b"{not json", headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 422
    assert response.json() == INVALID_BODY_422


def test_an_item_outside_its_range_is_skipped_logged_and_the_batch_still_gets_200(
    db_session, client
):
    make_device(db_session)

    body = example_upload()
    body["readings"][0]["battery_mv"] = 9000
    response = post(client, body)

    assert response.status_code == 200
    assert count(db_session, Reading) == 0
    logged = db_session.scalars(select(RejectLog)).all()
    assert len(logged) == 1 and "battery_mv" in logged[0].reason


def test_estimated_and_unknown_items_are_redated_from_the_anchor(db_session, client):
    make_device(db_session)
    # Second precision: the anchor rides in the body as an ISO string, so the stored
    # times are exact only when `now` has no microseconds.
    now = datetime.now(UTC).replace(tzinfo=None, microsecond=0)
    body = example_upload(now)
    body["sent_boot_id"] = 17
    body["sent_uptime_s"] = 3660
    body["readings"] = [
        {
            "reading_id": f"{SERIAL}-000001",
            "boot_id": 17,
            "uptime_s": 3600,
            "device_time": None,
            "time_status": "estimated",
            "moisture_raw": 2025,
            "moisture_pct": None,
            "lux": None,
            "battery_mv": 3810,
            "reservoir_low": False,
            "sensor_fault": False,
            "soil_temp_c": None,
        },
        {
            "reading_id": f"{SERIAL}-000002",
            "boot_id": 17,
            "uptime_s": 60,
            "device_time": None,
            "time_status": "unknown",
            "moisture_raw": 2026,
            "moisture_pct": None,
            "lux": None,
            "battery_mv": 3810,
            "reservoir_low": False,
            "sensor_fault": False,
            "soil_temp_c": None,
        },
    ]

    response = post(client, body)

    assert response.status_code == 200  # gate G16, server half
    rows = {r.reading_id[-1]: r for r in db_session.scalars(select(Reading))}
    # 10.1 step 6: device_time = anchor - (sent_uptime_s - uptime_s), anchor = sent_time.
    assert rows["1"].device_time == now - timedelta(seconds=3660 - 3600)
    assert rows["2"].device_time == now - timedelta(seconds=3660 - 60)
    assert rows["1"].time_status == rows["2"].time_status == "estimated"


def test_a_sent_time_more_than_5_min_off_uses_received_at_and_logs_once(db_session, client):
    make_device(db_session)
    before = datetime.now(UTC).replace(tzinfo=None)
    body = example_upload(before - timedelta(minutes=10))  # sent_time now 10 min old
    body["sent_boot_id"] = 17
    body["sent_uptime_s"] = 3660
    body["readings"][0].update(uptime_s=60, device_time=None, time_status="unknown")

    response = post(client, body)
    after = datetime.now(UTC).replace(tzinfo=None)

    assert response.status_code == 200  # the batch is not rejected
    logged = db_session.scalars(select(RejectLog)).all()
    assert len(logged) == 1
    assert logged[0].reason == "sent_time off by more than 5 min; used received_at"
    stored = db_session.scalar(select(Reading))
    # anchor = received_at, which is between `before` and `after` (10.1 step 6).
    low, high = before - timedelta(seconds=3600), after - timedelta(seconds=3600)
    assert low - timedelta(seconds=5) <= stored.device_time <= high + timedelta(seconds=5)
    assert stored.time_status == "estimated"


def test_age_rejected_readings_become_one_data_gap_and_events_only_a_reject_log(
    db_session, client
):
    make_device(db_session)
    now = datetime.now(UTC).replace(tzinfo=None, microsecond=0)  # second precision
    old_t = now - timedelta(days=91)
    body = example_upload(now)
    body["readings"].append(
        {
            "reading_id": f"{SERIAL}-000124",
            "boot_id": 17,
            "uptime_s": 100,
            "device_time": iso(old_t),
            "time_status": "synced",
            "moisture_raw": 2025,
            "moisture_pct": None,
            "lux": None,
            "battery_mv": 3810,
            "reservoir_low": False,
            "sensor_fault": False,
            "soil_temp_c": None,
        }
    )
    body["events"].append(
        {
            "event_id": f"{SERIAL}-E000046",
            "boot_id": 17,
            "uptime_s": 100,
            "device_time": iso(old_t - timedelta(hours=1)),
            "time_status": "synced",
            "duration_ms": 1000,
            "trigger": "auto",
            "request_id": None,
            "moisture_before": None,
            "delivery": "ok",
        }
    )

    response = post(client, body)

    assert response.status_code == 200
    assert count(db_session, Reading) == 1  # the in-range reading is stored
    # The example batch's own event is stored; the age-rejected one is not.
    old_event = db_session.scalar(select(Event).where(Event.event_id == f"{SERIAL}-E000046"))
    assert old_event is None
    assert count(db_session, Event) == 1
    assert count(db_session, RejectLog) == 2  # one for the reading, one for the event
    # One data_gaps row per batch, covering only the age-rejected readings (B3 S-a-a 4).
    gaps = db_session.scalars(select(DataGap)).all()
    assert len(gaps) == 1
    assert gaps[0].dropped_count == 1
    assert gaps[0].gap_start == gaps[0].gap_end == old_t
    assert gaps[0].plant_id is None and gaps[0].received_at is not None


def test_if_the_store_fails_the_reply_is_503_and_nothing_is_stored(
    db_session, client, monkeypatch
):
    make_device(db_session)
    real_ingest_batch = readings_module.ingest_batch

    def failing_ingest_batch(session, device, upload, received_at):
        real_ingest_batch(session, device, upload, received_at)  # writes in the transaction
        raise RuntimeError("make the store fail on purpose")

    monkeypatch.setattr(readings_module, "ingest_batch", failing_ingest_batch)

    response = post(client, example_upload())

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "unavailable"
    assert count(db_session, Reading) == 0
    assert count(db_session, Event) == 0
    assert count(db_session, RejectLog) == 0
    assert count(db_session, DataGap) == 0
