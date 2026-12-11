"""GET /api/devices: the account's stakes, each with its latest raw moisture reading.

The setup screen shows latest_moisture_raw next to the calibration fields (spec 10.10).
"""

from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import CURRENT_USER, iso_z
from app.db import get_session
from app.models import Device, Reading

router = APIRouter()


def device_item(session: Session, device: Device) -> dict:
    """One stake as the 13.2 device item: the GET /api/devices shape.

    Shared with B8's claim and PATCH replies (B8 Stop-and-ask answers 3 and 13,
    approved by Kayden), so the shapes cannot drift. The latest raw reading uses
    received_at, because a new stake may not have synced its clock yet and the setup
    screen only needs the latest thing it sent (B6 Stop-and-ask 6, approved).
    """
    latest_raw = session.scalar(
        select(Reading)
        .where(Reading.device_id == device.id)
        .order_by(Reading.received_at.desc(), Reading.id.desc())
        .limit(1)
    )
    return {
        "id": device.id,
        "name": device.name,
        "serial": device.serial,
        "plant_id": device.plant_id,
        "firmware_version": device.firmware_version,
        "last_seen": iso_z(device.last_seen),
        "retired": device.retired_at is not None,
        "latest_moisture_raw": latest_raw.moisture_raw if latest_raw else None,
        "latest_raw_at": iso_z(latest_raw.received_at) if latest_raw else None,
    }


@router.get("/api/devices")
def list_devices() -> list[dict]:
    session = get_session()
    try:
        devices = session.scalars(
            select(Device).where(Device.account_id == CURRENT_USER).order_by(Device.id)
        ).all()
        return [device_item(session, device) for device in devices]
    finally:
        session.close()
