"""B5: build_config and the config reply on POST /api/readings (spec 8.2, 10.2).

Unit tests build rows directly and call build_config; the end-to-end tests post a real
8.1 upload through the app. The five Stop-and-ask answers are Kayden's on PR #23. Each
test creates its own rows; the plain device key lives only in the test, the database
stores only its argon2 hash.
"""

import json
import logging
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config_reply import build_config, pump_duration_ms
from app.device_auth import hash_device_key
from app.main import app
from app.models import Account, Alert, Device, Plant, Reading, Species, WaterRequest

KEY = "b5-config-reply-device-key"
EXAMPLE = Path(__file__).resolve().parents[2] / "docs/contract/examples/config_reply.json"

NO_PLANT_CONFIG = {
    "moisture_threshold": 0.0,
    "min_interval_hours": 720.0,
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

_serial_counter = iter(range(400, 600))
_item_counter = iter(range(1, 100000))


def next_serial() -> str:
    return f"SPROUT-{next(_serial_counter):03d}"


def now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)


def iso(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


@pytest.fixture
def client():
    return TestClient(app)


def make_account(db_session, email=None, timezone="America/Los_Angeles") -> Account:
    n = next(_item_counter)
    account = Account(email=email or f"eli-{n}@sprout.local", password_hash="x", timezone=timezone)
    db_session.add(account)
    db_session.commit()
    return account


def make_species(db_session, days=Decimal("4.0")) -> Species:
    n = next(_item_counter)
    species = Species(
        common_name=f"Basil {n}",
        scientific_name=f"Ocimum basilicum {n}",
        days_between_waterings=days,
        light_hours=Decimal("6.0"),
        water_threshold_pct=Decimal("30.0"),
        source_url="https://example.edu/basil",
    )
    db_session.add(species)
    db_session.commit()
    return species


def make_plant(db_session, account, species, **over) -> Plant:
    defaults = dict(
        account_id=account.id,
        species_id=species.id,
        name="Basil",
        moisture_threshold=Decimal("30.0"),
        jar_capacity_ml=1000,
    )
    plant = Plant(**{**defaults, **over})
    db_session.add(plant)
    db_session.commit()
    return plant


def make_device(db_session, account=None, plant=None, key_hash="x", **over) -> Device:
    device = Device(
        serial=next_serial(),
        key_hash=key_hash,
        account_id=account.id if account else None,
        plant_id=plant.id if plant else None,
        **over,
    )
    db_session.add(device)
    db_session.commit()
    return device


def make_reading(db_session, device, plant=None, **over) -> Reading:
    n = next(_item_counter)
    defaults = dict(
        plant_id=plant.id if plant else None,
        device_id=device.id,
        reading_id=f"{device.serial}-R{n}",
        boot_id=1,
        uptime_s=1000 + n,
        device_time=now(),
        time_status="synced",
        received_at=now(),
        moisture_raw=2500,
        moisture_pct=Decimal("42.5"),
        lux=8200,
        battery_mv=3810,
        reservoir_low=0,
    )
    reading = Reading(**{**defaults, **over})
    db_session.add(reading)
    db_session.commit()
    return reading


def make_alert(db_session, plant, type_, **over) -> Alert:
    alert = Alert(plant_id=plant.id, type=type_, raised_at=now(), **over)
    db_session.add(alert)
    db_session.commit()
    return alert


def make_request(db_session, plant, **over) -> WaterRequest:
    defaults = dict(plant_id=plant.id, requested_at=now())
    request = WaterRequest(**{**defaults, **over})
    db_session.add(request)
    db_session.commit()
    return request


def planted_device(db_session, **plant_over):
    account = make_account(db_session)
    species = make_species(db_session)
    plant = make_plant(db_session, account, species, **plant_over)
    device = make_device(db_session, account=account, plant=plant)
    return device, plant


def upload_body(serial: str) -> dict:
    t = now()
    return {
        "serial": serial,
        "firmware_version": "1.0.0",
        "sent_time": iso(t),
        "sent_boot_id": 1,
        "sent_uptime_s": 100,
        "dropped_count": 0,
        "readings": [
            {
                "reading_id": f"{serial}-000001",
                "boot_id": 1,
                "uptime_s": 100,
                "device_time": iso(t),
                "time_status": "synced",
                "moisture_raw": 2600,
                "moisture_pct": 40.0,
                "lux": 5000,
                "battery_mv": 3810,
                "reservoir_low": False,
                "sensor_fault": False,
                "soil_temp_c": None,
            }
        ],
        "events": [],
    }


# --- a stake with no plant (Kayden, PR #23) ---


def test_a_stake_with_no_plant_gets_the_approved_config(db_session):
    device = make_device(db_session)

    config = build_config(db_session, device)

    assert config == NO_PLANT_CONFIG
    assert isinstance(config["moisture_threshold"], float)
    assert isinstance(config["min_interval_hours"], float)


# --- moisture_threshold ---


def test_moisture_threshold_is_the_plant_value_as_a_decimal(db_session):
    device, plant = planted_device(db_session, moisture_threshold=Decimal("34.5"))

    config = build_config(db_session, device)

    assert config["moisture_threshold"] == float(plant.moisture_threshold) == 34.5
    assert isinstance(config["moisture_threshold"], float)


# --- min_interval_hours ---


def test_min_interval_uses_species_h_when_effective_interval_is_null(db_session):
    device, plant = planted_device(db_session)
    species = db_session.get(Species, plant.species_id)

    config = build_config(db_session, device)

    assert species.days_between_waterings == Decimal("4.0")
    assert config["min_interval_hours"] == 72.0


def test_min_interval_uses_effective_interval_h_when_set(db_session):
    device, _ = planted_device(db_session, effective_interval_h=Decimal("100.0"))

    config = build_config(db_session, device)

    assert config["min_interval_hours"] == 75.0


def test_min_interval_is_clamped_to_12_and_720_as_decimals(db_session):
    low_device, _ = planted_device(db_session, effective_interval_h=Decimal("2.0"))
    high_device, _ = planted_device(db_session, effective_interval_h=Decimal("2000.0"))

    low = build_config(db_session, low_device)
    high = build_config(db_session, high_device)

    assert low["min_interval_hours"] == 12.0
    assert high["min_interval_hours"] == 720.0
    assert isinstance(low["min_interval_hours"], float)
    assert isinstance(high["min_interval_hours"], float)


# --- pump_duration_ms ---


def test_pump_duration_is_8400_until_ml_per_s_is_measured(db_session):
    device, plant = planted_device(db_session)

    assert pump_duration_ms(plant, device) == (8400, False)
    assert build_config(db_session, device)["pump_duration_ms"] == 8400


def test_pump_duration_is_round_target_ml_over_ml_per_s(db_session):
    device, plant = planted_device(db_session)
    device.ml_per_s = Decimal("7.5")
    db_session.commit()

    assert pump_duration_ms(plant, device) == (8000, False)


def test_pump_duration_is_at_least_1000_and_capped_at_15000(db_session):
    device, plant = planted_device(db_session)
    fast_device, fast_plant = planted_device(db_session)
    device.ml_per_s = Decimal("100.0")
    fast_device.ml_per_s = Decimal("0.5")
    db_session.commit()

    assert pump_duration_ms(plant, device) == (1000, False)
    assert pump_duration_ms(fast_plant, fast_device) == (15000, True)
    assert build_config(db_session, fast_device)["pump_duration_ms"] == 15000


# --- the sync window ---


def test_window_fields_are_the_server_constants(db_session):
    device, _ = planted_device(db_session)

    config = build_config(db_session, device)

    assert config["window_start_local"] == "11:30"
    assert config["window_end_local"] == "12:40"
    assert config["scan_step_min"] == 10


# --- tz_posix ---


def test_tz_posix_is_the_last_line_of_the_zone_file(db_session):
    la_device, _ = planted_device(db_session)
    ny_account = make_account(db_session, email="ny@sprout.local", timezone="America/New_York")
    ny_plant = make_plant(db_session, ny_account, make_species(db_session))
    ny_device = make_device(db_session, account=ny_account, plant=ny_plant)

    assert build_config(db_session, la_device)["tz_posix"] == "PST8PDT,M3.2.0,M11.1.0"
    assert build_config(db_session, ny_device)["tz_posix"] == "EST5EDT,M3.2.0,M11.1.0"


def test_tz_posix_defaults_to_la_for_a_stake_with_no_owner(db_session):
    device = make_device(db_session)

    assert build_config(db_session, device)["tz_posix"] == "PST8PDT,M3.2.0,M11.1.0"


def test_tz_posix_falls_back_to_la_with_a_warning_for_a_missing_zone(db_session, caplog):
    account = make_account(db_session, email="mars@sprout.local", timezone="Mars/Olympus_Mons")
    plant = make_plant(db_session, account, make_species(db_session))
    device = make_device(db_session, account=account, plant=plant)

    tz_logger = logging.getLogger("app.config_reply")
    tz_logger.disabled = False  # alembic's fileConfig disables loggers made before it runs
    with caplog.at_level(logging.WARNING, logger="app.config_reply"):
        config = build_config(db_session, device)

    assert config["tz_posix"] == "PST8PDT,M3.2.0,M11.1.0"
    assert "Mars/Olympus_Mons" in caplog.text


# --- dry_raw and wet_raw ---


def test_calibration_is_sent_when_planted_and_calibrated(db_session):
    device, _ = planted_device(db_session, dry_raw=2650, wet_raw=1180)

    config = build_config(db_session, device)

    assert config["dry_raw"] == 2650
    assert config["wet_raw"] == 1180


def test_calibration_is_null_for_uncalibrated_retired_or_no_plant(db_session):
    device, plant = planted_device(db_session)

    uncalibrated = build_config(db_session, device)
    assert uncalibrated["dry_raw"] is None and uncalibrated["wet_raw"] is None

    plant.dry_raw = 2650
    plant.wet_raw = 1180
    device.retired_at = now()
    db_session.commit()
    retired = build_config(db_session, device)
    assert retired["dry_raw"] is None and retired["wet_raw"] is None

    bare = make_device(db_session)
    no_plant = build_config(db_session, bare)
    assert no_plant["dry_raw"] is None and no_plant["wet_raw"] is None


# --- water_request_id ---


def test_water_request_id_is_the_oldest_pending_request(db_session):
    device, plant = planted_device(db_session)
    older = make_request(db_session, plant, requested_at=now() - timedelta(minutes=5))
    make_request(db_session, plant)
    make_request(db_session, plant, outcome="expired")

    assert build_config(db_session, device)["water_request_id"] == older.id


def test_water_request_id_is_null_without_a_pending_request(db_session):
    device, plant = planted_device(db_session)
    make_request(db_session, plant, outcome="expired")

    assert build_config(db_session, device)["water_request_id"] is None


def test_water_request_id_is_always_null_while_retired(db_session):
    device, plant = planted_device(db_session)
    device.retired_at = now()
    db_session.commit()
    make_request(db_session, plant)

    assert build_config(db_session, device)["water_request_id"] is None


# --- reservoir_pct ---


def test_reservoir_pct_follows_the_formula_and_clamps(db_session):
    device, plant = planted_device(db_session, ml_since_refill=Decimal("380.0"))

    assert build_config(db_session, device)["reservoir_pct"] == 62

    plant.ml_since_refill = Decimal("1500.0")
    db_session.commit()
    assert build_config(db_session, device)["reservoir_pct"] == 0

    plant.ml_since_refill = Decimal("0")
    db_session.commit()
    assert build_config(db_session, device)["reservoir_pct"] == 100


def test_reservoir_pct_is_null_with_no_plant(db_session):
    device = make_device(db_session)

    assert build_config(db_session, device)["reservoir_pct"] is None


# --- status ---


def test_status_is_fault_for_failed_delivery_or_pump_shortfall(db_session):
    failed_device, failed_plant = planted_device(db_session, dry_raw=2650, wet_raw=1180)
    make_alert(db_session, failed_plant, "failed_delivery")
    pump_device, pump_plant = planted_device(db_session, dry_raw=2650, wet_raw=1180)
    make_alert(db_session, pump_plant, "pump_shortfall")

    assert build_config(db_session, failed_device)["status"] == "fault"
    assert build_config(db_session, pump_device)["status"] == "fault"


def test_status_is_fault_when_the_latest_battery_is_under_3300(db_session):
    device, plant = planted_device(db_session, dry_raw=2650, wet_raw=1180)
    make_reading(db_session, device, plant=plant, battery_mv=3200)

    assert build_config(db_session, device)["status"] == "fault"


def test_status_is_attention_for_any_other_open_alert(db_session):
    device, plant = planted_device(db_session, dry_raw=2650, wet_raw=1180)
    make_alert(db_session, plant, "low_water")

    assert build_config(db_session, device)["status"] == "attention"


def test_status_is_attention_when_the_plant_is_not_calibrated(db_session):
    device, _ = planted_device(db_session)

    assert build_config(db_session, device)["status"] == "attention"


def test_retired_stake_is_attention_even_with_an_open_failed_delivery(db_session):
    device, plant = planted_device(db_session, dry_raw=2650, wet_raw=1180)
    device.retired_at = now()
    db_session.commit()
    make_alert(db_session, plant, "failed_delivery")

    config = build_config(db_session, device)

    assert config["status"] == "attention"


def test_retired_stake_is_attention_even_with_a_low_battery(db_session):
    device, plant = planted_device(db_session, dry_raw=2650, wet_raw=1180)
    device.retired_at = now()
    db_session.commit()
    make_reading(db_session, device, plant=plant, battery_mv=3200)

    assert build_config(db_session, device)["status"] == "attention"


def test_status_is_ok_for_a_calibrated_plant_with_no_alerts(db_session):
    device, plant = planted_device(db_session, dry_raw=2650, wet_raw=1180)
    make_reading(db_session, device, plant=plant)

    assert build_config(db_session, device)["status"] == "ok"


# --- which reading is "latest" (B6 answer 6, PR #20) ---


def test_battery_tie_is_broken_by_the_highest_id(db_session):
    ok_device, ok_plant = planted_device(db_session, dry_raw=2650, wet_raw=1180)
    t = now()
    make_reading(db_session, ok_device, plant=ok_plant, device_time=t, battery_mv=3200)
    make_reading(db_session, ok_device, plant=ok_plant, device_time=t, battery_mv=3810)
    low_device, low_plant = planted_device(db_session, dry_raw=2650, wet_raw=1180)
    make_reading(db_session, low_device, plant=low_plant, device_time=t, battery_mv=3810)
    make_reading(db_session, low_device, plant=low_plant, device_time=t, battery_mv=3200)

    assert build_config(db_session, ok_device)["status"] == "ok"
    assert build_config(db_session, low_device)["status"] == "fault"


def test_battery_uses_the_newest_device_time_not_the_highest_id(db_session):
    device, plant = planted_device(db_session, dry_raw=2650, wet_raw=1180)
    make_reading(db_session, device, plant=plant, device_time=now(), battery_mv=3810)
    make_reading(
        db_session,
        device,
        plant=plant,
        device_time=now() - timedelta(hours=1),
        battery_mv=3200,
    )

    assert build_config(db_session, device)["status"] == "ok"


def test_battery_skips_readings_with_unknown_time(db_session):
    device, plant = planted_device(db_session, dry_raw=2650, wet_raw=1180)
    make_reading(db_session, device, plant=plant, device_time=now(), battery_mv=3810)
    make_reading(
        db_session,
        device,
        plant=plant,
        device_time=None,
        time_status="unknown",
        battery_mv=3200,
    )

    assert build_config(db_session, device)["status"] == "ok"


def test_battery_rule_does_not_fire_when_no_reading_has_a_known_time(db_session):
    device, plant = planted_device(db_session, dry_raw=2650, wet_raw=1180)
    make_reading(
        db_session,
        device,
        plant=plant,
        device_time=None,
        time_status="unknown",
        battery_mv=3200,
    )

    assert build_config(db_session, device)["status"] == "ok"


# --- contract ---


def test_output_matches_the_contract_example(db_session):
    device, plant = planted_device(db_session, dry_raw=2650, wet_raw=1180)
    make_reading(db_session, device, plant=plant)

    config = build_config(db_session, device)
    example = json.loads(EXAMPLE.read_text(encoding="utf-8"))

    assert set(config) == set(example)
    for field, value in example.items():
        if value is not None:
            assert isinstance(config[field], type(value)), field


# --- end to end ---


def test_post_returns_the_config_not_the_placeholder(db_session, client):
    device, _ = planted_device(db_session, dry_raw=2650, wet_raw=1180)
    device.key_hash = hash_device_key(KEY)
    db_session.commit()
    headers = {"Authorization": f"Bearer {KEY}"}

    response = client.post("/api/readings", json=upload_body(device.serial), headers=headers)

    assert response.status_code == 200
    stored = db_session.scalar(select(Device).where(Device.id == device.id))
    assert response.json() == build_config(db_session, stored)
    assert response.json()["status"] == "ok"


def test_sent_at_is_set_on_first_send_and_not_changed_after(db_session, client):
    device, plant = planted_device(db_session, dry_raw=2650, wet_raw=1180)
    device.key_hash = hash_device_key(KEY)
    db_session.commit()
    request = make_request(db_session, plant)
    headers = {"Authorization": f"Bearer {KEY}"}

    first = client.post("/api/readings", json=upload_body(device.serial), headers=headers)
    db_session.expire_all()
    stored = db_session.get(WaterRequest, request.id)

    assert first.status_code == 200
    assert first.json()["water_request_id"] == request.id
    assert stored.sent_at is not None
    first_sent_at = stored.sent_at

    second = client.post("/api/readings", json=upload_body(device.serial), headers=headers)
    db_session.expire_all()

    assert second.status_code == 200
    assert second.json()["water_request_id"] == request.id
    assert db_session.get(WaterRequest, request.id).sent_at == first_sent_at
