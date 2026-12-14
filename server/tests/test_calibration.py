"""B8: the 10.10 calibration rules in app/calibration.py, at the rule's edges.

The check tests cover every edge of "0 <= wet_raw < dry_raw <= 4095 and
dry_raw - wet_raw >= 800" named in task card B8 section 6. The set/clear tests prove
the history rule (10.10): the current calibration lives on the plant, every accepted
change logs a calibrations row, and a cleared row has both numbers NULL (R-19).
"""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.calibration import (
    CALIBRATION_INVALID,
    REASSIGNED,
    SETUP,
    check_calibration,
    clear_calibration,
    set_calibration,
)
from app.errors import ApiError
from app.models import Account, Calibration, Plant, Species


def now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)


def make_account(db_session) -> Account:
    """The CURRENT_USER account; inserted first, so it gets id 1 (spec 3.6)."""
    account = Account(email="dev@sprout.local", password_hash="x", timezone="UTC")
    db_session.add(account)
    db_session.commit()
    return account


def make_species(db_session) -> Species:
    species = Species(
        common_name="Basil",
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


@pytest.mark.parametrize(
    ("dry_raw", "wet_raw"),
    [
        (800, 0),  # card test: the smallest span at the bottom of the range
        (801, 1),  # span of exactly 800, off the 0 edge
        (4095, 3295),  # card test: the top of the range
        (4095, 0),  # both edges at once
        (2650, 1180),  # the 13.2 example pair
    ],
)
def test_valid_pairs_pass(dry_raw: int, wet_raw: int) -> None:
    assert check_calibration(dry_raw, wet_raw) is None


@pytest.mark.parametrize(
    ("dry_raw", "wet_raw"),
    [
        (4096, 3296),  # dry_raw above 4095 (card test)
        (1000, -1),  # wet_raw below 0 (card test)
        (1000, 1000),  # wet_raw == dry_raw (card test)
        (1000, 1001),  # wet_raw above dry_raw
        (999, 200),  # span of 799 (card test)
        (799, 0),  # span of 799 at the bottom edge
        (0, 0),  # nothing measured
        ("2650", 1180),  # not an integer
        (2650, 1180.0),  # not an integer
        (True, False),  # bools are not calibration numbers
        (None, None),  # a missing pair is not a valid pair
    ],
)
def test_invalid_pairs_raise_422_calibration_invalid(dry_raw, wet_raw) -> None:
    with pytest.raises(ApiError) as raised:
        check_calibration(dry_raw, wet_raw)
    assert raised.value.status == 422
    assert raised.value.code == CALIBRATION_INVALID


def test_set_calibration_updates_the_plant_and_logs_the_reason(db_session) -> None:
    account = make_account(db_session)
    species = make_species(db_session)
    plant = make_plant(db_session, account, species)

    set_calibration(db_session, plant, 2650, 1180, SETUP, device_id=None)
    db_session.commit()

    assert (plant.dry_raw, plant.wet_raw) == (2650, 1180)
    row = db_session.scalar(select(Calibration))
    assert row is not None
    assert (row.plant_id, row.device_id, row.dry_raw, row.wet_raw) == (
        plant.id,
        None,
        2650,
        1180,
    )
    assert row.reason == SETUP
    assert row.set_at is not None


def test_clear_calibration_writes_both_null_and_means_uncalibrated(db_session) -> None:
    account = make_account(db_session)
    species = make_species(db_session)
    plant = make_plant(db_session, account, species, dry_raw=2650, wet_raw=1180)

    clear_calibration(db_session, plant, REASSIGNED, device_id=None)
    db_session.commit()

    assert plant.dry_raw is None and plant.wet_raw is None  # R-19: NULL = uncalibrated
    row = db_session.scalar(select(Calibration))
    assert row.dry_raw is None and row.wet_raw is None and row.reason == REASSIGNED


def test_set_calibration_checks_the_pair_before_touching_anything(db_session) -> None:
    account = make_account(db_session)
    species = make_species(db_session)
    plant = make_plant(db_session, account, species)

    with pytest.raises(ApiError):
        set_calibration(db_session, plant, 1000, 1000, SETUP, device_id=None)
    db_session.rollback()  # the caller's transaction is discarded, so nothing is saved

    assert plant.dry_raw is None and plant.wet_raw is None
    assert db_session.scalar(select(Calibration)) is None


def test_the_same_plant_can_be_recalibrated_and_keeps_its_history(db_session) -> None:
    account = make_account(db_session)
    species = make_species(db_session)
    plant = make_plant(db_session, account, species)
    set_calibration(db_session, plant, 2650, 1180, SETUP, device_id=None)

    set_calibration(db_session, plant, 2700, 1200, "recalibration", device_id=None)
    db_session.commit()

    assert (plant.dry_raw, plant.wet_raw) == (2700, 1200)
    rows = db_session.scalars(select(Calibration).order_by(Calibration.id)).all()
    assert [row.reason for row in rows] == [SETUP, "recalibration"]
    assert all(row.set_at >= now() - timedelta(seconds=60) for row in rows)
