"""B8: claim and plant setup through the real endpoints (spec 8.5, 13.2, 10.10).

Each test builds its own rows: the CURRENT_USER account (id 1, spec 3.6), a second
account for the ownership tests, species, plants and stakes. Every one of the 13
approved Stop-and-ask answers is covered. The rate limiter is in memory, so tests
reset it between cases (B8 answer 2), and CLAIM_CODE_SECRET is set here (never a real
secret; CI has none) because claim_code_hash reads it from the environment.
"""

from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api import setup as setup_module
from app.api.setup import claim_rate_limiter
from app.main import app
from app.models import (
    Account,
    Calibration,
    DataGap,
    Device,
    Event,
    Plant,
    Reading,
    Species,
)
from scripts.create_device import claim_code_hash, create_device

SECRET = "test-only-claim-code-secret"

CLAIM_NOT_FOUND_404 = {"error": {"code": "not_found", "message": "Claim code not found"}}
DEVICE_NOT_FOUND_404 = {"error": {"code": "not_found", "message": "Device not found"}}
PLANT_NOT_FOUND_404 = {"error": {"code": "not_found", "message": "Plant not found"}}
SPECIES_NOT_FOUND_404 = {"error": {"code": "not_found", "message": "Species not found"}}
INVALID_BODY_422 = {
    "error": {"code": "invalid_body", "message": "The request body does not match the 13.2 format."}
}
CALIBRATION_INVALID_422 = {
    "error": {
        "code": "calibration_invalid",
        "message": "dry_raw and wet_raw fail the 10.10 calibration check.",
    }
}
UNSUPPORTED_MEDIA_TYPE_415 = {
    "error": {
        "code": "unsupported_media_type",
        "message": "This endpoint takes a JSON body (Content-Type: application/json).",
    }
}
DEVICE_RETIRED_409 = {
    "error": {
        "code": "device_retired",
        "message": "The stake is retired. Un-retire it before assigning it to a different plant.",
    }
}
RATE_LIMITED_429 = {
    "error": {
        "code": "rate_limited",
        "message": "Too many failed claim attempts. Try again in a minute.",
    }
}

DEVICE_ITEM_KEYS = {
    "id",
    "name",
    "serial",
    "plant_id",
    "firmware_version",
    "last_seen",
    "retired",
    "latest_moisture_raw",
    "latest_raw_at",
}

_serials = iter(range(1, 1000))
_item_ids = iter(range(1, 1000000))


def now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)


def next_serial() -> str:
    return f"SPROUT-{next(_serials):03d}"


def fresh(db_session) -> None:
    """Drop cached rows: the endpoints run in their own session and commit."""
    db_session.expire_all()


@pytest.fixture(autouse=True)
def claim_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every test sets CLAIM_CODE_SECRET itself; CI has no such variable."""
    monkeypatch.setenv("CLAIM_CODE_SECRET", SECRET)


@pytest.fixture(autouse=True)
def isolated_rate_limiter():
    """The limiter is module state; reset it around every test (B8 answer 2)."""
    claim_rate_limiter.reset()
    yield
    claim_rate_limiter.reset()


@pytest.fixture
def client():
    # raise_server_exceptions=False: the transaction test expects a real 500 reply.
    return TestClient(app, raise_server_exceptions=False)


def count(db_session, model) -> int:
    return db_session.scalar(select(func.count()).select_from(model))


def make_account(db_session, email="dev@sprout.local") -> Account:
    """Inserted first, so the CURRENT_USER account gets id 1 (spec 3.6)."""
    account = Account(email=email, password_hash="x", timezone="UTC")
    db_session.add(account)
    db_session.commit()
    return account


def make_species(db_session, common_name="Basil") -> Species:
    species = Species(
        common_name=common_name,
        scientific_name="Ocimum basilicum",
        days_between_waterings=Decimal("4.0"),
        light_hours=Decimal("6.0"),
        water_threshold_pct=Decimal("30.0"),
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
        moisture_threshold=Decimal("30.0"),
        jar_capacity_ml=1000,
        **over,
    )
    db_session.add(plant)
    db_session.commit()
    return plant


def make_device(db_session, account=None, plant=None, code=None, retired=False, **over) -> Device:
    device = Device(
        serial=next_serial(),
        key_hash="x",
        claim_code_hash=claim_code_hash(code) if code else None,
        account_id=account.id if account else None,
        plant_id=plant.id if plant else None,
        retired_at=now() if retired else None,
        **over,
    )
    db_session.add(device)
    db_session.commit()
    return device


def make_reading(db_session, device: Device, **over) -> Reading:
    n = next(_item_ids)
    reading = Reading(
        plant_id=None,
        device_id=device.id,
        reading_id=f"{device.serial}-R{n}",
        boot_id=1,
        uptime_s=1000 + n,
        device_time=now(),
        time_status="synced",
        received_at=now(),
        moisture_raw=2500 + n,
        moisture_pct=Decimal("42.5"),
        lux=8200,
        battery_mv=3810,
        reservoir_low=0,
        **over,
    )
    db_session.add(reading)
    db_session.commit()
    return reading


def make_event(db_session, device: Device, **over) -> Event:
    n = next(_item_ids)
    event = Event(
        plant_id=None,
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
        **over,
    )
    db_session.add(event)
    db_session.commit()
    return event


def make_gap(db_session, device: Device, **over) -> DataGap:
    gap = DataGap(
        device_id=device.id,
        plant_id=None,
        received_at=now(),
        dropped_count=3,
        gap_start=now(),
        gap_end=now(),
        **over,
    )
    db_session.add(gap)
    db_session.commit()
    return gap


def plant_payload(species: Species, **over) -> dict:
    body = {"name": "Basil", "species_id": species.id, "jar_capacity_ml": 1000}
    body.update(over)
    return body


def fail_five_claims(client) -> None:
    for _ in range(5):
        response = client.post("/api/devices/claim", json={"code": "MINT-99XX"})
        assert response.status_code == 404


# --- Q1: claim code normalization (B8 answer 1) ---


@pytest.mark.parametrize(
    "typed",
    [
        "BASIL-AB12",  # exactly as printed
        " basil _ ab12 ",  # the approved example
        "basil  -  ab12",  # spaces around the hyphen
        " BASIL-ab12",  # leading space, mixed case
        "basil-AB12 ",  # trailing space
        "basil_-ab12",  # underscore and hyphen together
        "\tBASIL _ ab12\n",  # other whitespace
        "BASIL__AB12",  # underscores instead of the hyphen
    ],
)
def test_a_typed_claim_code_is_normalized_before_hashing(db_session, client, typed):
    account = make_account(db_session)
    device = make_device(db_session, code="BASIL-AB12")

    response = client.post("/api/devices/claim", json={"code": typed})

    assert response.status_code == 200
    fresh(db_session)
    stored = db_session.get(Device, device.id)
    assert stored.account_id == account.id
    assert stored.claimed_at is not None
    assert stored.claim_code_hash is None  # the code is burned (8.5 step 4)


def test_look_alike_characters_are_not_substituted(db_session, client):
    make_account(db_session)
    make_device(db_session, code="BASIL-AB10")  # hash of the digit 0

    response = client.post("/api/devices/claim", json={"code": "BASIL-AB1O"})  # letter O

    assert response.status_code == 404
    assert response.json() == CLAIM_NOT_FOUND_404


def test_a_body_without_a_string_code_is_422(db_session, client):
    make_account(db_session)
    make_device(db_session, code="BASIL-AB12")

    for code in (None, 123, ["BASIL-AB12"]):
        response = client.post("/api/devices/claim", json={"code": code})
        assert response.status_code == 422
        assert response.json() == INVALID_BODY_422
