"""The 10.10 calibration rules, shared by every write that touches calibration (task B8).

The calibrations table is history only (R-19): the current calibration is
plants.dry_raw and plants.wet_raw, and a calibrations row with both numbers NULL
means "cleared". Every write that sets, changes or clears a calibration, and every
stake-to-plant assignment, goes through this module so the reasons and the logged
rows stay consistent. Later cards (reset-learning, the alert rules) reuse it.
"""

from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import Calibration, DataGap, Device, Event, Plant, Reading

# The 10.10 code, in the style of B4's and B6's constants in app/errors.py (spec 10.6
# allows 422; the code name comes from 10.10 itself).
CALIBRATION_INVALID = "calibration_invalid"
CALIBRATION_INVALID_MESSAGE = "dry_raw and wet_raw fail the 10.10 calibration check."

# The 10.10 History reasons, as the ENUM in spec 9.2 names them.
SETUP = "setup"
RECALIBRATION = "recalibration"
REPOT = "repot"
SENSOR_REPLACED = "sensor_replaced"
REASSIGNED = "reassigned"

# 10.10 input check constants: 0 <= wet_raw < dry_raw <= 4095 and a span of at least 800.
RAW_MAX = 4095
MIN_SPAN = 800


def now_utc() -> datetime:
    """Naive UTC now, the shape the DATETIME(3) columns store (spec 9.2)."""
    return datetime.now(UTC).replace(tzinfo=None)


def check_calibration(dry_raw: object, wet_raw: object) -> None:
    """The 10.10 input check; raises 422 calibration_invalid when the pair fails it.

    Both numbers must be whole integers. A pair that is not two integers fails the
    check the same way an out-of-range pair does (B8 Stop-and-ask 5, approved).
    """
    whole = (
        isinstance(dry_raw, int)
        and not isinstance(dry_raw, bool)
        and isinstance(wet_raw, int)
        and not isinstance(wet_raw, bool)
    )
    if not (
        whole
        and 0 <= wet_raw < dry_raw <= RAW_MAX  # type: ignore[operator]
        and dry_raw - wet_raw >= MIN_SPAN  # type: ignore[operator]
    ):
        raise ApiError(422, CALIBRATION_INVALID, CALIBRATION_INVALID_MESSAGE)


def is_calibrated(plant: Plant) -> bool:
    """A plant is calibrated only when both numbers are present (R-19, 13.3)."""
    return plant.dry_raw is not None and plant.wet_raw is not None


def set_calibration(
    session: Session, plant: Plant, dry_raw: int, wet_raw: int, reason: str, device_id: int | None
) -> None:
    """Set the plant's current calibration and log a calibrations row (10.10 History)."""
    check_calibration(dry_raw, wet_raw)
    plant.dry_raw = dry_raw
    plant.wet_raw = wet_raw
    session.add(
        Calibration(
            plant_id=plant.id,
            device_id=device_id,
            dry_raw=dry_raw,
            wet_raw=wet_raw,
            reason=reason,
            set_at=now_utc(),
        )
    )


def clear_calibration(session: Session, plant: Plant, reason: str, device_id: int | None) -> None:
    """Clear the plant's calibration (both NULL) and log the row (10.10 Clearing, R-19)."""
    plant.dry_raw = None
    plant.wet_raw = None
    session.add(
        Calibration(
            plant_id=plant.id,
            device_id=device_id,
            dry_raw=None,
            wet_raw=None,
            reason=reason,
            set_at=now_utc(),
        )
    )


def assign_device(session: Session, device: Device, plant: Plant, new_numbers=None) -> None:
    """Assign the stake to the plant: the link, its earlier rows, and the calibration.

    The caller commits; everything here runs inside the request's one transaction.
    Three things happen (task card B8, "Assigning a stake to a plant"):

    - devices.plant_id is set. The column is UNIQUE, so if the plant already waters a
      different stake, that stake's link is set to NULL first (B8 Stop-and-ask 7).
    - every readings, events and data_gaps row of this stake with plant_id NULL gets
      the plant's id, so nothing recorded before setup is lost (10.1, last paragraph).
    - when a *different* stake takes over a calibrated plant, the calibration is
      cleared (10.10 Clearing) with reason reassigned, unless the same request
      supplies new numbers, which are saved with reason setup. Re-assigning a stake
      to the plant it already waters is a no-op that changes nothing (B8 answer 7).
    """
    if device.plant_id == plant.id:
        return
    previous = session.scalar(select(Device).where(Device.plant_id == plant.id))
    if previous is not None and previous.id != device.id:
        previous.plant_id = None  # the plant had another stake; it moves aside
    device.plant_id = plant.id
    for model in (Reading, Event, DataGap):
        session.execute(
            update(model)
            .where(model.device_id == device.id, model.plant_id.is_(None))
            .values(plant_id=plant.id)
        )
    if new_numbers is not None:
        dry_raw, wet_raw = new_numbers
        set_calibration(session, plant, dry_raw, wet_raw, SETUP, device_id=device.id)
    elif is_calibrated(plant):
        # Nothing to clear on a plant that has no calibration (e.g. a brand-new one).
        clear_calibration(session, plant, REASSIGNED, device_id=device.id)
