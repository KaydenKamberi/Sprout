"""build_config: the config reply sent after every upload (spec 8.2, 10.2).

The config is computed fresh from the database on each upload and never stored (spec
9.1). The five Stop-and-ask answers are Kayden's on PR #23:

1. A stake with no plant gets moisture_threshold 0.0, min_interval_hours 720.0,
   pump_duration_ms 8400 and status "attention". moisture_threshold and
   min_interval_hours are always decimals, including the clamped 12.0 and 720.0.
2. pump_duration_ms over 15,000 is capped and the cap is reported for B10, which raises
   and clears pump_shortfall in its own job; no alert row is written here.
3. tz_posix is the last line of the zone's TZif file, read from the system zone files
   (zoneinfo.TZPATH) or from the tzdata package when it is installed. If neither has
   the zone, or the last line is unusable, the America/Los_Angeles rule is sent and a
   warning is logged.
4. A retired stake is always "attention" (8.5.1); the retired check comes before the
   fault check.
5. The latest reading is the newest by device_time, skipping unknown time, ties broken
   by the highest id (B6 Stop-and-ask 6, PR #20). With no reading of known time the
   battery rule does not fire.
"""

import logging
import re
import zoneinfo
from decimal import Decimal
from importlib.resources import files
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Account, Alert, Device, Plant, Reading, Species, WaterRequest

logger = logging.getLogger(__name__)

WINDOW_START_LOCAL = "11:30"
WINDOW_END_LOCAL = "12:40"
SCAN_STEP_MIN = 10
DEFAULT_TIMEZONE = "America/Los_Angeles"
DEFAULT_TZ_POSIX = "PST8PDT,M3.2.0,M11.1.0"
FALLBACK_PUMP_MS = 8400
MIN_PUMP_MS = 1000
MAX_PUMP_MS = 15000
INTERVAL_FACTOR = Decimal("0.75")
MIN_INTERVAL_H = Decimal("12")
MAX_INTERVAL_H = Decimal("720")
LOW_BATTERY_MV = 3300
FAULT_ALERT_TYPES = {"failed_delivery", "pump_shortfall"}

_ZONE_NAME_RE = re.compile(r"^[A-Za-z0-9_+\-]+(/[A-Za-z0-9_+\-]+)*$")
_POSIX_TZ_RE = re.compile(r"^(?=[A-Za-z0-9+\-:<>,./]*\d)[A-Za-z0-9+\-:<>,./]+$")


def pump_duration_ms(plant: Plant | None, device: Device) -> tuple[int, bool]:
    """The 10.2 pump_duration_ms, with whether the 15,000 cap was applied.

    B10 imports this to raise pump_shortfall when the cap was applied. Before
    ml_per_s is measured (and for a stake with no plant) the value is 8,400. The
    computed value is raised to at least 1,000; only the 15,000 cap counts as capped.
    """
    if plant is None or device.ml_per_s is None or device.ml_per_s <= 0:
        return FALLBACK_PUMP_MS, False
    computed = round(plant.target_ml / device.ml_per_s * 1000)
    if computed > MAX_PUMP_MS:
        return MAX_PUMP_MS, True
    return max(MIN_PUMP_MS, computed), False


def _tzif_posix_rule(data: bytes) -> str | None:
    """The TZif footer: the POSIX rule between the final two newlines of the file."""
    if not data.endswith(b"\n"):
        return None
    candidate = data[:-1].rsplit(b"\n", 1)[-1]
    try:
        rule = candidate.decode("ascii")
    except UnicodeDecodeError:
        return None
    return rule if _POSIX_TZ_RE.fullmatch(rule) else None


def _zone_file_bytes(zone_name: str) -> bytes | None:
    """The zone's TZif file: first from the system zone files, then from tzdata."""
    if not _ZONE_NAME_RE.fullmatch(zone_name):
        return None
    parts = zone_name.split("/")
    for base in zoneinfo.TZPATH:
        path = Path(base).joinpath(*parts)
        if path.is_file():
            return path.read_bytes()
    try:
        target = files("tzdata").joinpath("zoneinfo", *parts)
        if target.is_file():
            return target.read_bytes()
    except (ModuleNotFoundError, FileNotFoundError, NotADirectoryError):
        return None
    return None


def tz_posix_for(timezone_name: str | None) -> str:
    """The POSIX rule for the owner's time zone; a stake with no owner gets LA."""
    if timezone_name:
        data = _zone_file_bytes(timezone_name)
        rule = _tzif_posix_rule(data) if data is not None else None
        if rule is not None:
            return rule
        logger.warning(
            "No TZif POSIX rule found for timezone %r; sending the %s default",
            timezone_name,
            DEFAULT_TIMEZONE,
        )
    fallback = _zone_file_bytes(DEFAULT_TIMEZONE)
    return (_tzif_posix_rule(fallback) if fallback is not None else None) or DEFAULT_TZ_POSIX


def _min_interval_hours(session: Session, plant: Plant) -> float:
    """0.75 x the effective interval (11.3), clamped to 12-720 h (DEC-25).

    Before the learning model exists the effective interval is the species default,
    species_h = days_between_waterings x 24; plants.effective_interval_h is used when
    it is set.
    """
    if plant.effective_interval_h is not None:
        effective_h = plant.effective_interval_h
    else:
        species = session.get(Species, plant.species_id)
        effective_h = species.days_between_waterings * 24
    interval = INTERVAL_FACTOR * effective_h
    interval = max(MIN_INTERVAL_H, min(MAX_INTERVAL_H, interval))
    return float(interval)


def _reservoir_pct(plant: Plant) -> int:
    pct = round(Decimal("100") * (Decimal("1") - plant.ml_since_refill / plant.jar_capacity_ml))
    return max(0, min(100, pct))


def _latest_battery_mv(session: Session, device: Device) -> int | None:
    reading = session.scalar(
        select(Reading)
        .where(Reading.device_id == device.id, Reading.device_time.is_not(None))
        .order_by(Reading.device_time.desc(), Reading.id.desc())
        .limit(1)
    )
    return reading.battery_mv if reading is not None else None


def _open_alert_types(session: Session, plant: Plant) -> set[str]:
    """Open alerts (10.4): not cleared, and not dismissed (dismissing hides an alert)."""
    return set(
        session.scalars(
            select(Alert.type).where(
                Alert.plant_id == plant.id,
                Alert.cleared_at.is_(None),
                Alert.dismissed == 0,
            )
        )
    )


def _status(session: Session, device: Device, plant: Plant | None) -> str:
    """The 10.2 status; the retired check comes first (8.5.1, Kayden on PR #23)."""
    if device.retired_at is not None:
        return "attention"
    if plant is None:
        return "attention"
    types = _open_alert_types(session, plant)
    if types & FAULT_ALERT_TYPES:
        return "fault"
    battery_mv = _latest_battery_mv(session, device)
    if battery_mv is not None and battery_mv < LOW_BATTERY_MV:
        return "fault"
    calibrated = plant.dry_raw is not None and plant.wet_raw is not None
    if types or not calibrated:
        return "attention"
    return "ok"


def build_config(session: Session, device: Device) -> dict:
    """The 8.2 reply fields for one stake, worked out by the 10.2 rules."""
    plant = session.get(Plant, device.plant_id) if device.plant_id is not None else None
    owner = session.get(Account, device.account_id) if device.account_id is not None else None
    retired = device.retired_at is not None
    pump_ms, _capped = pump_duration_ms(plant, device)

    if plant is None:
        moisture_threshold = 0.0
        min_interval_hours = float(MAX_INTERVAL_H)
        dry_raw = wet_raw = None
        reservoir_pct = None
        water_request_id = None
    else:
        moisture_threshold = float(plant.moisture_threshold)
        min_interval_hours = _min_interval_hours(session, plant)
        calibrated = plant.dry_raw is not None and plant.wet_raw is not None
        dry_raw = plant.dry_raw if calibrated and not retired else None
        wet_raw = plant.wet_raw if calibrated and not retired else None
        reservoir_pct = _reservoir_pct(plant)
        request = None
        if not retired:
            request = session.scalar(
                select(WaterRequest)
                .where(WaterRequest.plant_id == plant.id, WaterRequest.outcome == "pending")
                .order_by(WaterRequest.requested_at.asc(), WaterRequest.id.asc())
                .limit(1)
            )
        water_request_id = request.id if request is not None else None

    return {
        "moisture_threshold": moisture_threshold,
        "min_interval_hours": min_interval_hours,
        "pump_duration_ms": pump_ms,
        "window_start_local": WINDOW_START_LOCAL,
        "window_end_local": WINDOW_END_LOCAL,
        "scan_step_min": SCAN_STEP_MIN,
        "tz_posix": tz_posix_for(owner.timezone if owner is not None else None),
        "dry_raw": dry_raw,
        "wet_raw": wet_raw,
        "water_request_id": water_request_id,
        "reservoir_pct": reservoir_pct,
        "status": _status(session, device, plant),
    }
