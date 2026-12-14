"""POST /api/readings: the endpoint stakes upload to (spec 10.1).

Order (spec 10.1): check the stake and its key, validate the body, store the batch in
one transaction, commit, then reply 200 with the config. Every error uses the one 10.6
shape through B4's ApiError.

The config reply is B5's build_config (spec 10.2), computed fresh after the commit and
never stored. If it carries a water request whose sent_at is empty, that sent_at is set
to now before the reply (10.1 step 11).
"""

import re
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Body, Header
from pydantic import ValidationError

from app.config_reply import build_config
from app.db import get_session
from app.device_auth import authenticate_device
from app.errors import INVALID_BODY, INVALID_BODY_MESSAGE, UNAVAILABLE, ApiError
from app.ingest import ingest_batch
from app.models import WaterRequest
from app.schemas.upload import ReadingsUpload

router = APIRouter()

# 8.3: the serial format is "SPROUT-" + 3 digits. A serial in any other shape cannot be
# trusted to exist in devices (MySQL compares case-insensitively), so it is an unknown
# stake: 401 (B3 Stop-and-ask 3, approved by Kayden).
SERIAL_RE = re.compile(r"SPROUT-\d{3}")

UploadBody = Annotated[dict, Body()]
Authorization = Annotated[str | None, Header()]


@router.post("/api/readings")
def post_readings(payload: UploadBody, authorization: Authorization = None) -> dict:
    """Handle one stake upload, in the order spec 10.1 fixes."""
    session = get_session()
    try:
        # Step 1: the stake and its key. The serial rides in the body, so it is read
        # before the full validation in step 2. A malformed, missing or unknown serial
        # is an unknown stake: 401 (B3 Stop-and-ask 3, approved). authenticate_device
        # raises the one 401 with B4's code and message.
        serial = payload.get("serial")
        if not isinstance(serial, str) or not SERIAL_RE.fullmatch(serial):
            serial = None
        device = authenticate_device(session, serial, authorization)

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

        config = build_config(session, device)
        if config["water_request_id"] is not None:
            request = session.get(WaterRequest, config["water_request_id"])
            if request.sent_at is None:
                request.sent_at = datetime.now(UTC).replace(tzinfo=None)
                session.commit()
        return config
    finally:
        session.close()
