"""POST /api/readings: the endpoint stakes upload to (spec 10.1).

Order (spec 10.1): check the stake and its key, validate the body, store the batch in
one transaction, commit, then reply 200 with the config. Every error uses the one 10.6
shape through B4's ApiError.

The real config reply is B5's build_config. Until B5 merges, this route replies with the
safe no-plant config from B3 Stop-and-ask 1 (approved by Kayden in PR 19).
"""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Body, Header
from pydantic import ValidationError

from app.db import get_session
from app.device_auth import authenticate_device
from app.errors import INVALID_BODY, INVALID_BODY_MESSAGE, UNAVAILABLE, ApiError
from app.ingest import ingest_batch
from app.schemas.upload import ReadingsUpload

router = APIRouter()

# The 10.2 config for a stake with no plant: moisture_threshold 0.0 (never triggers),
# min_interval_hours 720 (the 10.2 upper clamp), pump_duration_ms 8400 (10.2's
# "before ml_per_s is measured" value) - all non-null, as 8.2 requires. Null dry_raw and
# wet_raw already stop the stake watering; status is "attention"; a stake with no owner
# gets the America/Los_Angeles POSIX rule; the window fields are the 10.2 server
# constants; no plant means no water request and no reservoir estimate.
NO_PLANT_CONFIG = {
    "moisture_threshold": 0.0,
    "min_interval_hours": 720,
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


UploadBody = Annotated[dict, Body()]
Authorization = Annotated[str | None, Header()]


@router.post("/api/readings")
def post_readings(payload: UploadBody, authorization: Authorization) -> dict:
    """Handle one stake upload, in the order spec 10.1 fixes."""
    session = get_session()
    try:
        # Step 1: the stake and its key. The serial rides in the body, so it is read
        # before the full validation in step 2. A malformed, missing or unknown serial
        # cannot exist in devices, so it is a 401 (B3 Stop-and-ask 3, approved).
        serial = payload.get("serial")
        device = authenticate_device(
            session, serial if isinstance(serial, str) else None, authorization
        )

        # Step 2: validate the body against the 8.1 model; 422 on failure.
        try:
            upload = ReadingsUpload.model_validate(payload)
        except ValidationError as error:
            raise ApiError(422, INVALID_BODY, INVALID_BODY_MESSAGE) from error

        # Steps 3 to 10 in one transaction; step 11 commits. Only after the commit
        # succeeds is the config replied. If the commit fails, nothing is stored and the
        # stake keeps its buffer (10.1 step 11).
        received_at = datetime.now(UTC).replace(tzinfo=None)
        try:
            ingest_batch(session, device, upload, received_at)
            session.commit()
        except ApiError:
            raise
        except Exception:
            session.rollback()
            raise ApiError(
                503, UNAVAILABLE, "Could not store the batch; the stake keeps its buffer."
            ) from None

        return NO_PLANT_CONFIG  # B5 replaces this with the real build_config (10.2)
    finally:
        session.close()
