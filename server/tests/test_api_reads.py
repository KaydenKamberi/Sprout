"""B6: the read endpoints through the real app (spec 13.2), with TestClient.

Each test builds its own rows: the CURRENT_USER account (id 1), another account for the
ownership tests, a species, plants and stakes. Times are second-precision naive UTC, the
shape the wire format uses (13.2: UTC ISO-8601 ending in Z).
"""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models import (
    Account,
    Alert,
    Cycle,
    DataGap,
    Device,
    Event,
    ModelFit,
    Plant,
    Reading,
    Species,
    WaterRequest,
)

NOT_FOUND_404 = {"error": {"code": "not_found", "message": "Plant not found"}}
INVALID_QUERY_422 = {"error": {"code": "invalid_query", "message": "days must be 1 to 90"}}

# B6 Stop-and-ask 1, approved by Kayden (his exact wording).
ALERT_MESSAGES = {
    "low_water": "Refill the jar",
    "low_battery": "Battery is low. Charge the stake",
    "low_light": "Not enough light for 3 days. Move it somewhere brighter",
    "device_offline": "The stake hasn't synced in over a day",
    "failed_delivery": "The last two waterings didn't reach the soil. Check the tube and the jar",
    "pump_shortfall": "The target amount takes too long to pump. Lower the target ml",
}


def iso(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)


_serial_counter = iter(range(1, 100))
_item_counter = iter(range(1, 100000))


def next_serial() -> str:
    return f"SPROUT-{next(_serial_counter):03d}"


@pytest.fixture
def client():
    return TestClient(app)


def make_account(db_session, email="dev@sprout.local", timezone="UTC") -> Account:
    account = Account(email=email, password_hash="x", timezone=timezone)
    db_session.add(account)
    db_session.commit()
    return account


def make_species(db_session, common_name="Basil", scientific_name="Ocimum basilicum") -> Species:
    species = Species(
        common_name=common_name,
        scientific_name=scientific_name,
        days_between_waterings=Decimal("4.0"),
        light_hours=Decimal("6.0"),
        water_threshold_pct=Decimal("30.0"),
        source_url="https://example.edu/basil",
    )
    db_session.add(species)
    db_session.commit()
    return species


def make_plant(db_session, account, species, name="Basil", is_simulated=False, **over) -> Plant:
    plant = Plant(
        account_id=account.id,
        species_id=species.id,
        name=name,
        moisture_threshold=Decimal("30.0"),
        jar_capacity_ml=1000,
        is_simulated=1 if is_simulated else 0,
        **over,
    )
    db_session.add(plant)
    db_session.commit()
    return plant


def make_device(db_session, account, plant=None, retired=False) -> Device:
    device = Device(
        serial=next_serial(),
        key_hash="x",
        account_id=account.id if account else None,
        plant_id=plant.id if plant else None,
        retired_at=now() if retired else None,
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


def make_event(db_session, device, plant=None, **over) -> Event:
    n = next(_item_counter)
    defaults = dict(
        plant_id=plant.id if plant else None,
        device_id=device.id,
        event_id=f"{device.serial}-E{n}",
        boot_id=1,
        uptime_s=2000 + n,
        device_time=now(),
        time_status="synced",
        received_at=now(),
        duration_ms=8400,
        volume_ml=Decimal("60.0"),
        trigger_type="auto",
        delivery="ok",
    )
    event = Event(**{**defaults, **over})
    db_session.add(event)
    db_session.commit()
    return event


def make_alert(db_session, plant, type_, raised_at=None, **over) -> Alert:
    alert = Alert(
        plant_id=plant.id,
        type=type_,
        raised_at=raised_at or now(),
        **over,
    )
    db_session.add(alert)
    db_session.commit()
    return alert


def make_request(db_session, plant, requested_at=None, **over) -> WaterRequest:
    request = WaterRequest(plant_id=plant.id, requested_at=requested_at or now(), **over)
    db_session.add(request)
    db_session.commit()
    return request


def make_gap(db_session, device, plant, **over) -> DataGap:
    defaults = dict(
        device_id=device.id,
        plant_id=plant.id if plant else None,
        received_at=now(),
        dropped_count=3,
        gap_start=now(),
        gap_end=now(),
    )
    gap = DataGap(**{**defaults, **over})
    db_session.add(gap)
    db_session.commit()
    return gap


# --- GET /api/me ---


def test_me_returns_the_current_account(db_session, client):
    account = make_account(db_session, email="dev@sprout.local", timezone="America/Los_Angeles")

    response = client.get("/api/me")

    assert response.status_code == 200
    assert response.json() == {
        "id": account.id,
        "email": "dev@sprout.local",
        "timezone": "America/Los_Angeles",
    }


# --- GET /api/plants ---


def test_plants_list_returns_the_13_2_fields(db_session, client):
    account = make_account(db_session)
    species = make_species(db_session)
    plant = make_plant(db_session, account, species)
    device = make_device(db_session, account, plant)
    stamp = now()
    make_reading(
        db_session, device, plant, device_time=stamp, received_at=stamp, moisture_pct=None
    )
    device.last_seen = stamp
    db_session.commit()

    response = client.get("/api/plants")

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": plant.id,
            "name": "Basil",
            "species": {"id": species.id, "common_name": "Basil"},
            "status": "ok",
            "moisture_pct": None,
            "last_reading_at": iso(stamp),
            "last_sync_at": iso(stamp),
            "device": {"id": device.id, "name": None, "serial": device.serial},
            "open_alerts": 0,
            "is_simulated": False,
        }
    ]


def test_simulated_plants_are_included_and_marked(db_session, client):
    # B6 Stop-and-ask 3, approved: GET /api/plants includes simulated plants.
    account = make_account(db_session)
    species = make_species(db_session)
    make_plant(db_session, account, species, name="Real")
    make_plant(db_session, account, species, name="Sim", is_simulated=True)

    response = client.get("/api/plants")

    items = {item["name"]: item for item in response.json()}
    assert set(items) == {"Real", "Sim"}
    assert items["Real"]["is_simulated"] is False
    assert items["Sim"]["is_simulated"] is True


def test_plants_list_status_rules(db_session, client):
    # 13.2: attention (any open alert, or the stake is retired), offline (device_offline
    # open), no_data (no readings), else ok.
    # One stake per plant: devices.plant_id is unique (9.2).
    account = make_account(db_session)
    species = make_species(db_session)
    plain = make_plant(db_session, account, species, name="Plain")
    plain_device = make_device(db_session, account, plain)
    make_reading(db_session, plain_device, plain)

    no_data = make_plant(db_session, account, species, name="NoData")
    make_device(db_session, account, no_data)

    attention = make_plant(db_session, account, species, name="Attention")
    attention_device = make_device(db_session, account, attention)
    make_reading(db_session, attention_device, attention)
    make_alert(db_session, attention, "low_water")

    offline = make_plant(db_session, account, species, name="Offline")
    offline_device = make_device(db_session, account, offline)
    make_reading(db_session, offline_device, offline)
    make_alert(db_session, offline, "device_offline")

    retired = make_plant(db_session, account, species, name="Retired")
    retired_device = make_device(db_session, account, retired, retired=True)
    make_reading(db_session, retired_device, retired)

    response = client.get("/api/plants")

    status = {item["name"]: item["status"] for item in response.json()}
    assert status == {
        "Plain": "ok",
        "NoData": "no_data",
        "Attention": "attention",
        "Offline": "offline",
        "Retired": "attention",
    }


def test_another_accounts_plant_is_absent_from_the_list_and_404_by_id(db_session, client):
    # B6 Stop-and-ask 2, approved: 404 not_found everywhere; 403 is unused.
    make_account(db_session)
    other = make_account(db_session, email="other@sprout.local")
    species = make_species(db_session)
    theirs = make_plant(db_session, other, species, name="Theirs")

    listed = client.get("/api/plants").json()
    detail = client.get(f"/api/plants/{theirs.id}")
    unknown = client.get("/api/plants/99999")

    assert [item["id"] for item in listed] == []  # only the account's plants
    assert detail.status_code == 404
    assert detail.json() == NOT_FOUND_404
    assert unknown.status_code == 404
    assert unknown.json() == NOT_FOUND_404


# --- GET /api/plants/:id ---


def test_plant_detail_returns_the_13_2_fields(db_session, client):
    account = make_account(db_session)
    species = make_species(db_session)
    plant = make_plant(
        db_session, account, species, dry_raw=2650, wet_raw=1180, effective_interval_h=None
    )
    device = make_device(db_session, account, plant)
    stamp = now()
    make_reading(
        db_session,
        device,
        plant,
        device_time=stamp,
        received_at=stamp,
        reservoir_low=0,
        lux=8200,
    )
    device.last_seen = stamp
    db_session.commit()

    response = client.get(f"/api/plants/{plant.id}")

    assert response.status_code == 200
    body = response.json()
    assert list(body) == [
        "id",
        "name",
        "species",
        "moisture_threshold",
        "target_ml",
        "jar_capacity_ml",
        "dry_raw",
        "wet_raw",
        "calibrated",
        "learning_epoch",
        "epoch_started_at",
        "device",
        "latest",
        "reservoir",
        "waterings_last_7_days",
        "light_hours_today",
        "water_request",
        "is_simulated",
    ]
    assert body["species"]["scientific_name"] == "Ocimum basilicum"
    assert body["species"]["days_between_waterings"] == 4.0
    assert body["species"]["toxic_to_cats"] is False
    assert body["species"]["image_url"] is None
    assert body["moisture_threshold"] == 30.0 and body["target_ml"] == 60.0
    assert body["calibrated"] is True
    assert body["device"]["last_seen"] == iso(stamp)
    assert body["latest"] == {
        "t": iso(stamp),
        "moisture_pct": 42.5,
        "lux": 8200,
        "battery_mv": 3810,
        "time_status": "synced",
    }
    assert body["reservoir"] == {"state": "ok", "estimated_pct": 100, "estimated_days_left": None}
    assert body["waterings_last_7_days"] == 0
    assert body["water_request"] is None


def test_reservoir_state_comes_from_the_float_switch(db_session, client):
    account = make_account(db_session)
    species = make_species(db_session)
    refill = make_plant(db_session, account, species, name="Refill")
    device = make_device(db_session, account, refill)
    make_reading(db_session, device, refill, reservoir_low=1)

    ok_plant = make_plant(db_session, account, species, name="Ok")
    ok_device = make_device(db_session, account, ok_plant)
    make_reading(db_session, ok_device, ok_plant, reservoir_low=0)

    unknown = make_plant(db_session, account, species, name="Unknown")
    make_device(db_session, account, unknown)

    bodies = {p.name: client.get(f"/api/plants/{p.id}").json() for p in (refill, ok_plant, unknown)}
    assert bodies["Refill"]["reservoir"]["state"] == "refill"
    assert bodies["Ok"]["reservoir"]["state"] == "ok"
    assert bodies["Unknown"]["reservoir"]["state"] == "unknown"


def test_estimated_days_left_is_null_with_fewer_than_two_waterings(db_session, client):
    # 13.2: estimated_days_left = remaining ml / average ml used per day over 14 days;
    # null with fewer than 2 waterings.
    account = make_account(db_session)
    species = make_species(db_session)
    plant = make_plant(db_session, account, species, name="One")
    device = make_device(db_session, account, plant)
    make_reading(db_session, device, plant)
    make_event(db_session, device, plant, device_time=now() - timedelta(days=1))

    none_plant = make_plant(db_session, account, species, name="None")
    none_device = make_device(db_session, account, none_plant)
    make_reading(db_session, none_device, none_plant)

    two_plant = make_plant(
        db_session, account, species, name="Two", ml_since_refill=Decimal("140")
    )
    two_device = make_device(db_session, account, two_plant)
    make_reading(db_session, two_device, two_plant)
    for days_ago in (1, 2):
        make_event(
            db_session,
            two_device,
            two_plant,
            device_time=now() - timedelta(days=days_ago),
            volume_ml=Decimal("70.0"),
        )

    assert client.get(f"/api/plants/{plant.id}").json()["reservoir"]["estimated_days_left"] is None
    assert (
        client.get(f"/api/plants/{none_plant.id}").json()["reservoir"]["estimated_days_left"]
        is None
    )
    # 860 ml left, 140 ml over 14 days = 10 ml/day -> 86 days
    two_body = client.get(f"/api/plants/{two_plant.id}").json()
    assert two_body["reservoir"]["estimated_days_left"] == 86


def test_water_request_state_is_pending_then_sent(db_session, client):
    # Card test 5 / 10.3: pending before sent_at is set, sent after it.
    account = make_account(db_session)
    species = make_species(db_session)
    plant = make_plant(db_session, account, species)
    make_device(db_session, account, plant)
    requested = now() - timedelta(hours=1)
    request = make_request(db_session, plant, requested_at=requested)

    body = client.get(f"/api/plants/{plant.id}").json()
    assert body["water_request"] == {
        "id": request.id,
        "state": "pending",
        "requested_at": iso(requested),
        "sent_at": None,
        "resolved_at": None,
    }

    sent_at = now()
    request.sent_at = sent_at
    db_session.commit()

    body = client.get(f"/api/plants/{plant.id}").json()
    assert body["water_request"]["state"] == "sent"
    assert body["water_request"]["sent_at"] == iso(sent_at)


def test_waterings_last_7_days_counts_ok_deliveries_only(db_session, client):
    account = make_account(db_session)
    species = make_species(db_session)
    plant = make_plant(db_session, account, species)
    device = make_device(db_session, account, plant)
    make_event(db_session, device, plant, device_time=now() - timedelta(days=3), delivery="ok")
    make_event(
        db_session, device, plant, device_time=now() - timedelta(days=10), delivery="ok"
    )  # outside 7 days
    make_event(
        db_session, device, plant, device_time=now() - timedelta(days=1), delivery="failed"
    )  # not a watering

    assert client.get(f"/api/plants/{plant.id}").json()["waterings_last_7_days"] == 1


def test_light_hours_today_counts_hours_over_2000_lux_in_the_owners_timezone(db_session, client):
    # Card test 5: counts hours with lux of 2,000 or more in the owner's time zone.
    account = make_account(db_session, timezone="UTC")
    species = make_species(db_session)
    plant = make_plant(db_session, account, species)
    device = make_device(db_session, account, plant)
    today = datetime.now(UTC).date()
    day_start = datetime(today.year, today.month, today.day)
    bright = [day_start + timedelta(hours=8 + h) for h in range(3)]
    for t in bright:
        make_reading(db_session, device, plant, device_time=t, lux=2500)
    make_reading(db_session, device, plant, device_time=bright[0], lux=1500)  # under 2,000

    assert client.get(f"/api/plants/{plant.id}").json()["light_hours_today"] == 3


def test_light_hours_today_uses_the_owners_timezone_not_utc(db_session, client):
    # A 02:00 UTC reading is yesterday evening in Los Angeles; 18:00 UTC is today there.
    account = make_account(db_session, timezone="America/Los_Angeles")
    species = make_species(db_session)
    plant = make_plant(db_session, account, species)
    device = make_device(db_session, account, plant)
    today = datetime.now(UTC).date()
    day_start = datetime(today.year, today.month, today.day)
    make_reading(db_session, device, plant, device_time=day_start + timedelta(hours=2), lux=2500)
    make_reading(db_session, device, plant, device_time=day_start + timedelta(hours=18), lux=2500)

    assert client.get(f"/api/plants/{plant.id}").json()["light_hours_today"] == 1


# --- GET /api/plants/:id/readings ---


def test_readings_window_default_and_unknown_time_left_out(db_session, client):
    account = make_account(db_session)
    species = make_species(db_session)
    plant = make_plant(db_session, account, species)
    device = make_device(db_session, account, plant)
    recent = now() - timedelta(days=10)
    old = now() - timedelta(days=20)
    make_reading(db_session, device, plant, device_time=recent, received_at=recent)
    make_reading(db_session, device, plant, device_time=old, received_at=old)
    make_reading(db_session, device, plant, device_time=None, time_status="unknown")  # left out

    default = client.get(f"/api/plants/{plant.id}/readings")
    wide = client.get(f"/api/plants/{plant.id}/readings?days=30")

    assert default.status_code == 200
    assert [r["t"] for r in default.json()["readings"]] == [iso(recent)]
    assert default.json()["plant_id"] == plant.id
    # Chart data is chronological, oldest first.
    assert [r["t"] for r in wide.json()["readings"]] == [iso(old), iso(recent)]


def test_days_out_of_range_or_not_a_number_is_422_invalid_query(db_session, client):
    # B6 Stop-and-ask 7, approved: 422, no clamping, parsed by the endpoint itself.
    account = make_account(db_session)
    species = make_species(db_session)
    plant = make_plant(db_session, account, species)
    make_device(db_session, account, plant)

    for days in ("0", "91", "abc", "-5"):
        for path in ("readings", "events"):
            response = client.get(f"/api/plants/{plant.id}/{path}?days={days}")
            assert response.status_code == 422, (days, path)
            assert response.json() == INVALID_QUERY_422

    assert client.get(f"/api/plants/{plant.id}/readings?days=1").status_code == 200
    assert client.get(f"/api/plants/{plant.id}/readings?days=90").status_code == 200


def test_gaps_carry_reason_dropped_and_null_bounded_gaps_are_left_out(db_session, client):
    # B6 Stop-and-ask 4, approved: reason is always "dropped"; gaps with a NULL bound are
    # left out because the frontend type expects both ends set.
    account = make_account(db_session)
    species = make_species(db_session)
    plant = make_plant(db_session, account, species)
    device = make_device(db_session, account, plant)
    start = now() - timedelta(days=2)
    end = now() - timedelta(days=1)
    good = make_gap(db_session, device, plant, gap_start=start, gap_end=end, dropped_count=5)
    make_gap(db_session, device, plant, gap_start=None, gap_end=end)  # left out
    make_gap(db_session, device, plant, gap_start=start, gap_end=None)  # left out

    body = client.get(f"/api/plants/{plant.id}/readings").json()

    assert body["gaps"] == [{"start": iso(start), "end": iso(end), "reason": "dropped"}]
    assert good.dropped_count == 5  # the column is not part of the 13.2 gap shape


# --- GET /api/plants/:id/events ---


def test_events_shape_and_unknown_time_left_out(db_session, client):
    account = make_account(db_session)
    species = make_species(db_session)
    plant = make_plant(db_session, account, species)
    device = make_device(db_session, account, plant)
    stamp = now() - timedelta(days=1)
    make_event(
        db_session,
        device,
        plant,
        device_time=stamp,
        trigger_type="auto",
        volume_ml=Decimal("60.0"),
        delivery="ok",
        moisture_before=Decimal("28.1"),
    )
    make_event(db_session, device, plant, device_time=None, time_status="unknown")  # left out

    body = client.get(f"/api/plants/{plant.id}/events").json()

    assert body == {
        "plant_id": plant.id,
        "events": [
            {
                "t": iso(stamp),
                "trigger": "auto",
                "duration_ms": 8400,
                "volume_ml": 60.0,
                "delivery": "ok",
                "moisture_before": 28.1,
            }
        ],
    }


# --- GET /api/plants/:id/model ---


def test_model_with_no_fits(db_session, client):
    # Card test 6: learned_interval_h and fit are null; species_interval_h =
    # days_between_waterings x 24; cycles_needed is 3 (11.3: effective is species_h).
    account = make_account(db_session)
    species = make_species(db_session)  # days_between_waterings 4.0 -> 96.0 h
    plant = make_plant(db_session, account, species)
    device = make_device(db_session, account, plant)
    for i in range(2):  # 2 valid cycles in this epoch
        start = make_event(db_session, device, plant, trigger_type="auto")
        end = make_event(db_session, device, plant, trigger_type="auto")
        db_session.add(
            Cycle(
                plant_id=plant.id,
                epoch=plant.learning_epoch,
                start_event_id=start.id,
                end_event_id=end.id,
                start_time=now() - timedelta(days=10 - i),
                end_time=now() - timedelta(days=6 - i),
                hours=Decimal("96.0"),
                valid=1,
                computed_at=now(),
            )
        )
    bad_start = make_event(db_session, device, plant, trigger_type="auto")
    bad_end = make_event(db_session, device, plant, trigger_type="auto")
    db_session.add(
        Cycle(  # an invalid cycle does not count (11.3: n is the valid cycles)
            plant_id=plant.id,
            epoch=plant.learning_epoch,
            start_event_id=bad_start.id,
            end_event_id=bad_end.id,
            start_time=now(),
            end_time=now(),
            hours=Decimal("10.0"),
            valid=0,
            computed_at=now(),
        )
    )
    db_session.commit()

    response = client.get(f"/api/plants/{plant.id}/model")

    assert response.status_code == 200
    assert response.json() == {
        "epoch": 1,
        "cycle_count": 2,
        "cycles_needed": 3,
        "species_interval_h": 96.0,
        "learned_interval_h": None,
        "effective_interval_h": 96.0,
        "model_type": "mean_interval",
        "fit": None,
        "history": [],
    }


def test_model_with_a_fit_in_use(db_session, client):
    account = make_account(db_session)
    species = make_species(db_session)
    plant = make_plant(db_session, account, species)
    fitted = now() - timedelta(days=1)
    db_session.add(
        ModelFit(
            plant_id=plant.id,
            epoch=1,
            fitted_at=fitted,
            model_type="mean_interval",
            model_version="v1",
            in_use=1,
            learned_interval_h=67.2,
            cycle_count=6,
            mae_learned_h=5.2,
            mae_species_h=14.8,
        )
    )
    db_session.commit()

    body = client.get(f"/api/plants/{plant.id}/model").json()

    assert body["learned_interval_h"] == 67.2
    assert body["model_type"] == "mean_interval"
    assert body["fit"] == {
        "intercept": None,
        "light_coef": None,
        "r2": None,
        "fitted_at": iso(fitted),
    }
    assert body["history"] == [
        {
            "fitted_at": iso(fitted),
            "model_type": "mean_interval",
            "cycle_count": 6,
            "in_use": True,
            "r2": None,
            "mae_learned_h": 5.2,
            "mae_species_h": 14.8,
        }
    ]


# --- GET /api/plants/:id/water-requests ---


def test_water_requests_endpoint_returns_200_with_null_when_there_never_was_one(db_session, client):
    # B6 Stop-and-ask 8, approved: 200 with null; the plant exists and that is normal.
    account = make_account(db_session)
    species = make_species(db_session)
    plant = make_plant(db_session, account, species)
    make_device(db_session, account, plant)

    response = client.get(f"/api/plants/{plant.id}/water-requests")

    assert response.status_code == 200
    assert response.json() is None


def test_water_requests_returns_the_latest_request_and_404_for_another_account(db_session, client):
    account = make_account(db_session)
    other = make_account(db_session, email="other@sprout.local")
    species = make_species(db_session)
    plant = make_plant(db_session, account, species)
    make_device(db_session, account, plant)
    older = now() - timedelta(days=2)
    newer = now() - timedelta(days=1)
    make_request(db_session, plant, requested_at=older, outcome="delivered", resolved_at=older)
    latest = make_request(db_session, plant, requested_at=newer, sent_at=newer)
    theirs = make_plant(db_session, other, species)

    response = client.get(f"/api/plants/{plant.id}/water-requests")
    forbidden = client.get(f"/api/plants/{theirs.id}/water-requests")

    assert response.status_code == 200
    assert response.json()["id"] == latest.id
    assert response.json()["state"] == "sent"
    assert forbidden.status_code == 404
    assert forbidden.json() == NOT_FOUND_404


# --- GET /api/plants/:id/alerts ---


def test_alerts_messages_match_the_approved_wording_and_only_open_ones(db_session, client):
    # B6 Stop-and-ask 1, approved: Kayden's exact wording per type. 10.4: a dismissed
    # alert is hidden and a cleared one is gone, so neither is returned.
    account = make_account(db_session)
    species = make_species(db_session)
    plant = make_plant(db_session, account, species)
    raised = now()
    for i, type_ in enumerate(ALERT_MESSAGES):
        make_alert(db_session, plant, type_, raised_at=raised - timedelta(minutes=i))
    make_alert(db_session, plant, "low_water", cleared_at=now())  # cleared: gone
    make_alert(db_session, plant, "low_water", dismissed=1)  # dismissed: hidden

    response = client.get(f"/api/plants/{plant.id}/alerts")

    assert response.status_code == 200
    items = response.json()
    # Newest raise first (open_alerts orders by raised_at descending).
    assert [item["message"] for item in items] == [
        "Refill the jar",
        "Battery is low. Charge the stake",
        "Not enough light for 3 days. Move it somewhere brighter",
        "The stake hasn't synced in over a day",
        "The last two waterings didn't reach the soil. Check the tube and the jar",
        "The target amount takes too long to pump. Lower the target ml",
    ]
    assert {item["type"] for item in items} == set(ALERT_MESSAGES)
    assert all(item["raised_at"].endswith("Z") for item in items)


def test_alerts_for_another_accounts_plant_are_404(db_session, client):
    # The main account is created first, so it gets id 1 = CURRENT_USER.
    make_account(db_session)
    other = make_account(db_session, email="other@sprout.local")
    species = make_species(db_session)
    theirs = make_plant(db_session, other, species)
    make_alert(db_session, theirs, "low_water")

    response = client.get(f"/api/plants/{theirs.id}/alerts")

    assert response.status_code == 404
    assert response.json() == NOT_FOUND_404


# --- GET /api/species ---


def test_species_search_returns_up_to_10_matches(db_session, client):
    # Card test 7: up to 10 matches.
    for i in range(12):
        make_species(db_session, common_name=f"Mint {i}", scientific_name=f"Mentha {i}")

    response = client.get("/api/species?q=mint")

    assert response.status_code == 200
    items = response.json()
    assert len(items) == 10
    assert all(set(item) == {"id", "common_name", "scientific_name"} for item in items)
    assert items[0]["common_name"] == "Mint 0"  # MySQL LIKE is case-insensitive


def test_species_search_without_a_query_returns_up_to_10(db_session, client):
    for i in range(3):
        make_species(db_session, common_name=f"Fern {i}", scientific_name=f"Nephrolepis {i}")

    response = client.get("/api/species")

    assert response.status_code == 200
    assert len(response.json()) == 3


# --- GET /api/devices ---


def test_devices_latest_raw_uses_received_at(db_session, client):
    # B6 Stop-and-ask 6, approved: latest_raw_at on GET /api/devices uses received_at,
    # because a new stake may not have synced its clock yet.
    account = make_account(db_session)
    species = make_species(db_session)
    plant = make_plant(db_session, account, species)
    device = make_device(db_session, account, plant)
    older_received = now() - timedelta(hours=3)
    newer_received = now() - timedelta(hours=1)
    make_reading(
        db_session,
        device,
        plant,
        device_time=now(),  # the newest device_time, but received earlier
        received_at=older_received,
        moisture_raw=2500,
    )
    make_reading(
        db_session,
        device,
        plant,
        device_time=now() - timedelta(hours=5),  # an older clock, but the latest thing sent
        received_at=newer_received,
        moisture_raw=1800,
    )

    response = client.get("/api/devices")

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": device.id,
            "name": None,
            "serial": device.serial,
            "plant_id": plant.id,
            "firmware_version": None,
            "last_seen": None,
            "retired": False,
            "latest_moisture_raw": 1800,
            "latest_raw_at": iso(newer_received),
        }
    ]


def test_latest_reading_on_the_plant_uses_device_time(db_session, client):
    # B6 Stop-and-ask 6, approved: latest is the newest by device_time, so a buffered
    # offline upload of old readings does not move it.
    account = make_account(db_session)
    species = make_species(db_session)
    plant = make_plant(db_session, account, species)
    device = make_device(db_session, account, plant)
    newer_clock = now() - timedelta(hours=1)
    make_reading(
        db_session,
        device,
        plant,
        device_time=newer_clock,
        received_at=now() - timedelta(hours=3),  # arrived earlier
        moisture_pct=Decimal("41.0"),
    )
    make_reading(
        db_session,
        device,
        plant,
        device_time=now() - timedelta(hours=6),  # older clock, arrived last
        received_at=now(),
        moisture_pct=Decimal("50.0"),
    )

    body = client.get(f"/api/plants/{plant.id}").json()
    listed = client.get("/api/plants").json()[0]

    assert body["latest"]["t"] == iso(newer_clock)
    assert body["latest"]["moisture_pct"] == 41.0
    assert listed["moisture_pct"] == 41.0
    assert listed["last_reading_at"] == iso(newer_clock)


def test_devices_lists_only_the_accounts_stakes(db_session, client):
    account = make_account(db_session)
    other = make_account(db_session, email="other@sprout.local")
    species = make_species(db_session)
    plant = make_plant(db_session, account, species)
    mine = make_device(db_session, account, plant)
    make_device(db_session, other, retired=True)  # another account's stake: not listed

    response = client.get("/api/devices")

    assert [item["id"] for item in response.json()] == [mine.id]
