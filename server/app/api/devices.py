"""GET /api/devices: the account's stakes, each with its latest raw moisture reading.

The setup screen shows latest_moisture_raw next to the calibration fields (spec 10.10).
"""

from fastapi import APIRouter
from sqlalchemy import select

from app.auth import CURRENT_USER, iso_z
from app.db import get_session
from app.models import Device, Reading

router = APIRouter()


@router.get("/api/devices")
def list_devices() -> list[dict]:
    session = get_session()
    try:
        items = []
        devices = session.scalars(
            select(Device).where(Device.account_id == CURRENT_USER).order_by(Device.id)
        ).all()
        for device in devices:
            # B6 Stop-and-ask 6 (approved): this one "latest" uses received_at, because a
            # new stake may not have synced its clock yet and the setup screen only needs
            # the latest thing it sent.
            latest_raw = session.scalar(
                select(Reading)
                .where(Reading.device_id == device.id)
                .order_by(Reading.received_at.desc(), Reading.id.desc())
                .limit(1)
            )
            items.append(
                {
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
            )
        return items
    finally:
        session.close()
