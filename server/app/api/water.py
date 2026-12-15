"""The B9 owner write endpoints: Water now and Refill (spec 10.3, 7.3, 13.2).

Water now is never instant (10.3): it queues a request that rides in every config
reply (B5) until the stake's manual event for it arrives (10.1 step 10, B2). Refill
resets the jar estimate (6.5) and is allowed while the plant is uncalibrated or has
no reading (B9 Stop-and-ask 6, approved). Both endpoints take no body (B9 answer 7):
a request with no body and no Content-Type is accepted, any body that is sent is
ignored, and neither endpoint ever answers 415. Errors use B4's ApiError in the 10.6
shape, everything one request changes happens in one transaction, and the water
request object itself is B6's (13.2), imported from app/api/plants.py.
"""

from fastapi import APIRouter
from sqlalchemy.orm import Session

from app.api.plants import latest_request, plant_device, water_request_body
from app.api.setup import DEVICE_RETIRED
from app.auth import owned_plant
from app.calibration import now_utc
from app.db import get_session
from app.errors import ApiError
from app.models import Plant, WaterRequest

router = APIRouter()

# B9 Stop-and-ask 1 (DEC-37, approved): a plant with no stake gets 409 no_device from
# both endpoints, and nothing is created or changed.
NO_DEVICE = "no_device"
NO_DEVICE_MESSAGE = "This plant has no stake. Assign one on the Devices page"

# B8's message for device_retired is about assigning (10.6), so this card imports B8's
# code and writes its own message, the 10.3 wording (task card B9, "Rules").
DEVICE_RETIRED_MESSAGE = (
    "This stake is retired, so it will not water. Un-retire it on the Devices page"
)

ALREADY_PENDING = "already_pending"
ALREADY_PENDING_MESSAGE = "This plant already has a pending water request"


def require_active_stake(session: Session, plant: Plant) -> None:
    """409 unless the plant has a stake that is not retired (10.3, DEC-37)."""
    device = plant_device(session, plant.id)
    if device is None:
        raise ApiError(409, NO_DEVICE, NO_DEVICE_MESSAGE)
    if device.retired_at is not None:
        raise ApiError(409, DEVICE_RETIRED, DEVICE_RETIRED_MESSAGE)


@router.post("/api/plants/{plant_id}/water-now", status_code=202)
def water_now(plant_id: int) -> dict:
    """Queue a water request (10.3): 202 with the water_request object in state pending.

    At most one pending request per plant, enforced in code (spec 9.2): a second
    Water now while one is pending is 409 already_pending and creates nothing.
    """
    session = get_session()
    try:
        plant = owned_plant(session, plant_id)
        require_active_stake(session, plant)
        pending = latest_request(session, plant.id)
        if pending is not None and pending.outcome == "pending":
            raise ApiError(409, ALREADY_PENDING, ALREADY_PENDING_MESSAGE)
        request = WaterRequest(plant_id=plant.id, requested_at=now_utc(), outcome="pending")
        session.add(request)
        session.flush()
        body = water_request_body(request)
        session.commit()
        return body
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@router.post("/api/plants/{plant_id}/refill")
def refill(plant_id: int) -> dict:
    """Reset the jar estimate (6.5): ml_since_refill back to 0; nothing else recorded."""
    session = get_session()
    try:
        plant = owned_plant(session, plant_id)
        require_active_stake(session, plant)
        plant.ml_since_refill = 0
        session.commit()
        return {"ml_since_refill": 0}
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
