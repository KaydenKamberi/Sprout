"""The plant read endpoints (spec 13.2): list, detail, readings, events, model, water-requests.

Every query filters by the CURRENT_USER account (spec 3.6) and 404s data that belongs to
another account (B6 Stop-and-ask 2, approved). The 13.2 field names are used exactly.
"""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import CURRENT_USER, iso_z, owned_plant
from app.db import get_session
from app.errors import INVALID_QUERY, ApiError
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

router = APIRouter()

# B6 Stop-and-ask 7 (approved): 1 to 90 days, 422 with this exact error, no clamping, and
# the value is parsed here because FastAPI's own query validation would hit the app-wide
# handler in main.py, whose message is about the 8.1 upload body.
DAYS_DEFAULT = 14
INVALID_QUERY_MESSAGE = "days must be 1 to 90"

CYCLES_NEEDED = 3  # 11.3: the average starts after 3 valid cycles (also 13.2's example)
LIGHT_ALERT_LUX = 2000  # 10.4 low_light: hourly readings with lux of 2,000 or more
WATERING_DELIVERY = "ok"  # only a watering that reached the soil used water


def as_float(value: Decimal | None) -> float | None:
    return None if value is None else float(value)


def as_number(value) -> float | None:
    """The model-fit columns are DOUBLE, which the driver can hand back as strings."""
    return None if value is None else float(value)


def parse_days(raw: str | None) -> int:
    """The ?days= value: default 14, 422 invalid_query for anything but 1 to 90."""
    if raw is None:
        return DAYS_DEFAULT
    try:
        days = int(raw)
    except ValueError:
        raise ApiError(422, INVALID_QUERY, INVALID_QUERY_MESSAGE) from None
    if not 1 <= days <= 90:
        raise ApiError(422, INVALID_QUERY, INVALID_QUERY_MESSAGE)
    return days


def latest_reading(session: Session, plant_id: int) -> Reading | None:
    """The newest reading by device_time, skipping unknown time (B6 Stop-and-ask 6)."""
    return session.scalar(
        select(Reading)
        .where(Reading.plant_id == plant_id, Reading.device_time.is_not(None))
        .order_by(Reading.device_time.desc(), Reading.id.desc())
        .limit(1)
    )


def plant_device(session: Session, plant_id: int) -> Device | None:
    return session.scalar(select(Device).where(Device.plant_id == plant_id))


def open_alerts(session: Session, plant_id: int) -> list[Alert]:
    """Open alerts (10.4): not cleared, and not dismissed (dismissing hides an alert)."""
    return list(
        session.scalars(
            select(Alert)
            .where(
                Alert.plant_id == plant_id,
                Alert.cleared_at.is_(None),
                Alert.dismissed == 0,
            )
            .order_by(Alert.raised_at.desc(), Alert.id.desc())
        )
    )


def latest_request(session: Session, plant_id: int) -> WaterRequest | None:
    return session.scalar(
        select(WaterRequest)
        .where(WaterRequest.plant_id == plant_id)
        .order_by(WaterRequest.requested_at.desc(), WaterRequest.id.desc())
        .limit(1)
    )


def water_request_body(request: WaterRequest | None) -> dict | None:
    """The 13.2 water_request object; state is pending until sent_at is set (10.3)."""
    if request is None:
        return None
    if request.outcome == "pending":
        state = "sent" if request.sent_at is not None else "pending"
    else:
        state = request.outcome
    return {
        "id": request.id,
        "state": state,
        "requested_at": iso_z(request.requested_at),
        "sent_at": iso_z(request.sent_at),
        "resolved_at": iso_z(request.resolved_at),
    }


def light_hours_today(session: Session, account: Account, plant_id: int) -> int:
    """Hours with lux of 2,000 or more today, in the owner's time zone (10.4, 13.2)."""
    tz = ZoneInfo(account.timezone)
    today = datetime.now(tz).date()
    window_start = datetime.now(UTC).replace(tzinfo=None) - timedelta(days=2)
    rows = session.scalars(
        select(Reading).where(
            Reading.plant_id == plant_id,
            Reading.lux.is_not(None),
            Reading.lux >= LIGHT_ALERT_LUX,
            Reading.device_time.is_not(None),
            Reading.device_time >= window_start,
        )
    ).all()
    return sum(
        1
        for r in rows
        if r.device_time.replace(tzinfo=UTC).astimezone(tz).date() == today
    )


@router.get("/api/plants")
def list_plants() -> list[dict]:
    """One item per plant of the account, with the derived status (13.2).

    Simulated plants are included with is_simulated true (B6 Stop-and-ask 3, approved).
    status is no_data with no readings, offline with device_offline open, attention with
    any other open alert or a retired stake, else ok (13.2).
    """
    session = get_session()
    try:
        items = []
        plants = session.scalars(
            select(Plant).where(Plant.account_id == CURRENT_USER).order_by(Plant.id)
        ).all()
        for plant in plants:
            latest = latest_reading(session, plant.id)
            alerts = open_alerts(session, plant.id)
            device = plant_device(session, plant.id)
            species = session.get(Species, plant.species_id)
            if latest is None:
                status = "no_data"
            elif any(a.type == "device_offline" for a in alerts):
                status = "offline"
            elif alerts or (device is not None and device.retired_at is not None):
                status = "attention"
            else:
                status = "ok"
            items.append(
                {
                    "id": plant.id,
                    "name": plant.name,
                    "species": {"id": plant.species_id, "common_name": species.common_name},
                    "status": status,
                    "moisture_pct": as_float(latest.moisture_pct) if latest else None,
                    "last_reading_at": iso_z(latest.device_time) if latest else None,
                    "last_sync_at": iso_z(device.last_seen) if device else None,
                    "device": (
                        None
                        if device is None
                        else {"id": device.id, "name": device.name, "serial": device.serial}
                    ),
                    "open_alerts": len(alerts),
                    "is_simulated": bool(plant.is_simulated),
                }
            )
        return items
    finally:
        session.close()


@router.get("/api/plants/{plant_id}")
def get_plant(plant_id: int) -> dict:
    """One plant in full, with the derived fields (13.2)."""
    session = get_session()
    try:
        plant = owned_plant(session, plant_id)
        species = session.get(Species, plant.species_id)  # B1 has no relationship() helpers
        account = session.get(Account, CURRENT_USER)
        device = plant_device(session, plant.id)
        latest = latest_reading(session, plant.id)

        # reservoir.state comes from the float switch in the latest reading (13.2).
        if latest is None:
            state = "unknown"
        elif latest.reservoir_low:
            state = "refill"
        else:
            state = "ok"

        # The volume estimate: remaining ml against the last 14 days of waterings.
        jar = plant.jar_capacity_ml
        remaining_ml = float(jar) - float(plant.ml_since_refill or 0)
        estimated_pct = round(remaining_ml / jar * 100) if jar else None
        now = datetime.now(UTC).replace(tzinfo=None)
        waterings_14 = list(
            session.scalars(
                select(Event).where(
                    Event.plant_id == plant.id,
                    Event.delivery == WATERING_DELIVERY,
                    Event.device_time.is_not(None),
                    Event.device_time >= now - timedelta(days=14),
                )
            )
        )
        if len(waterings_14) < 2:
            estimated_days_left = None  # 13.2: null with fewer than 2 waterings
        else:
            ml_per_day = sum(float(e.volume_ml or 0) for e in waterings_14) / 14
            estimated_days_left = round(remaining_ml / ml_per_day) if ml_per_day > 0 else None

        waterings_7 = session.scalar(
            select(func.count())
            .select_from(Event)
            .where(
                Event.plant_id == plant.id,
                Event.delivery == WATERING_DELIVERY,
                Event.device_time.is_not(None),
                Event.device_time >= now - timedelta(days=7),
            )
        )

        return {
            "id": plant.id,
            "name": plant.name,
            "species": {
                "id": species.id,
                "common_name": species.common_name,
                "scientific_name": species.scientific_name,
                "days_between_waterings": float(species.days_between_waterings),
                "light_hours": float(species.light_hours),
                "water_threshold_pct": float(species.water_threshold_pct),
                "source_url": species.source_url,
                "toxic_to_cats": bool(species.toxic_to_cats),
                "toxic_to_dogs": bool(species.toxic_to_dogs),
                "image_url": species.image_url,
            },
            "moisture_threshold": float(plant.moisture_threshold),
            "target_ml": float(plant.target_ml),
            "jar_capacity_ml": plant.jar_capacity_ml,
            "dry_raw": plant.dry_raw,
            "wet_raw": plant.wet_raw,
            "calibrated": plant.dry_raw is not None and plant.wet_raw is not None,
            "learning_epoch": plant.learning_epoch,
            "epoch_started_at": iso_z(plant.epoch_started_at),
            "device": (
                None
                if device is None
                else {
                    "id": device.id,
                    "name": device.name,
                    "serial": device.serial,
                    "last_seen": iso_z(device.last_seen),
                }
            ),
            "latest": (
                None
                if latest is None
                else {
                    "t": iso_z(latest.device_time),
                    "moisture_pct": as_float(latest.moisture_pct),
                    "lux": latest.lux,
                    "battery_mv": latest.battery_mv,
                    "time_status": latest.time_status,
                }
            ),
            "reservoir": {
                "state": state,
                "estimated_pct": estimated_pct,
                "estimated_days_left": estimated_days_left,
            },
            "waterings_last_7_days": waterings_7,
            "light_hours_today": light_hours_today(session, account, plant.id),
            "water_request": water_request_body(latest_request(session, plant.id)),
            "is_simulated": bool(plant.is_simulated),
        }
    finally:
        session.close()


@router.get("/api/plants/{plant_id}/readings")
def plant_readings(plant_id: int, days: Annotated[str | None, Query()] = None) -> dict:
    """Chart data for 1 to 90 days, with the gaps the chart must draw (13.2)."""
    n_days = parse_days(days)
    session = get_session()
    try:
        plant = owned_plant(session, plant_id)
        cutoff = datetime.now(UTC).replace(tzinfo=None) - timedelta(days=n_days)
        rows = session.scalars(
            select(Reading)
            .where(
                Reading.plant_id == plant.id,
                Reading.device_time.is_not(None),  # unknown time is left out (13.2)
                Reading.device_time >= cutoff,
            )
            .order_by(Reading.device_time, Reading.id)
        ).all()
        # B6 Stop-and-ask 4 (approved): reason is always "dropped", and gaps whose
        # gap_start or gap_end is NULL are left out, because the frontend expects both.
        gaps = session.scalars(
            select(DataGap)
            .where(
                DataGap.plant_id == plant.id,
                DataGap.gap_start.is_not(None),
                DataGap.gap_end.is_not(None),
                DataGap.gap_end >= cutoff,
            )
            .order_by(DataGap.gap_start, DataGap.id)
        ).all()
        return {
            "plant_id": plant.id,
            "readings": [
                {
                    "t": iso_z(r.device_time),
                    "moisture_pct": as_float(r.moisture_pct),
                    "lux": r.lux,
                    "battery_mv": r.battery_mv,
                    "time_status": r.time_status,
                }
                for r in rows
            ],
            "gaps": [
                {"start": iso_z(g.gap_start), "end": iso_z(g.gap_end), "reason": "dropped"}
                for g in gaps
            ],
        }
    finally:
        session.close()


@router.get("/api/plants/{plant_id}/events")
def plant_events(plant_id: int, days: Annotated[str | None, Query()] = None) -> dict:
    """Watering markers for 1 to 90 days (13.2)."""
    n_days = parse_days(days)
    session = get_session()
    try:
        plant = owned_plant(session, plant_id)
        cutoff = datetime.now(UTC).replace(tzinfo=None) - timedelta(days=n_days)
        rows = session.scalars(
            select(Event)
            .where(
                Event.plant_id == plant.id,
                Event.device_time.is_not(None),  # unknown time is left out (13.2)
                Event.device_time >= cutoff,
            )
            .order_by(Event.device_time, Event.id)
        ).all()
        return {
            "plant_id": plant.id,
            "events": [
                {
                    "t": iso_z(e.device_time),
                    "trigger": e.trigger_type,
                    "duration_ms": e.duration_ms,
                    "volume_ml": as_float(e.volume_ml),
                    "delivery": e.delivery,
                    "moisture_before": as_float(e.moisture_before),
                }
                for e in rows
            ],
        }
    finally:
        session.close()


@router.get("/api/plants/{plant_id}/model")
def plant_model(plant_id: int) -> dict:
    """The AI card data (13.2); learned values stay null until learning starts (B11)."""
    session = get_session()
    try:
        plant = owned_plant(session, plant_id)
        species = session.get(Species, plant.species_id)
        species_h = float(species.days_between_waterings) * 24
        cycle_count = session.scalar(
            select(func.count())
            .select_from(Cycle)
            .where(
                Cycle.plant_id == plant.id,
                Cycle.epoch == plant.learning_epoch,
                Cycle.valid == 1,  # 11.3: n is the valid cycles in the current epoch
            )
        )
        fit = session.scalar(
            select(ModelFit)
            .where(ModelFit.plant_id == plant.id, ModelFit.in_use == 1)
            .order_by(ModelFit.fitted_at.desc(), ModelFit.id.desc())
            .limit(1)
        )
        history = session.scalars(
            select(ModelFit)
            .where(ModelFit.plant_id == plant.id)
            .order_by(ModelFit.fitted_at, ModelFit.id)
        ).all()
        return {
            "epoch": plant.learning_epoch,
            "cycle_count": cycle_count,
            "cycles_needed": CYCLES_NEEDED,
            "species_interval_h": species_h,
            "learned_interval_h": as_number(fit.learned_interval_h) if fit else None,
            # 11.3: before learning starts the effective interval is the species interval.
            "effective_interval_h": (
                float(plant.effective_interval_h)
                if plant.effective_interval_h is not None
                else species_h
            ),
            "model_type": fit.model_type if fit else "mean_interval",
            "fit": (
                None
                if fit is None
                else {
                    "intercept": as_number(fit.intercept),
                    "light_coef": as_number(fit.light_coef),
                    "r2": as_number(fit.r2),
                    "fitted_at": iso_z(fit.fitted_at),
                }
            ),
            "history": [
                {
                    "fitted_at": iso_z(f.fitted_at),
                    "model_type": f.model_type,
                    "cycle_count": f.cycle_count,
                    "in_use": bool(f.in_use),
                    "r2": as_number(f.r2),
                    "mae_learned_h": as_number(f.mae_learned_h),
                    "mae_species_h": as_number(f.mae_species_h),
                }
                for f in history
            ],
        }
    finally:
        session.close()


@router.get("/api/plants/{plant_id}/water-requests")
def plant_water_requests(plant_id: int) -> dict | None:
    """The latest request and its state; 200 with null when there never was one (13.2)."""
    session = get_session()
    try:
        plant = owned_plant(session, plant_id)
        return water_request_body(latest_request(session, plant.id))
    finally:
        session.close()
