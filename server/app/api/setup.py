"""The B8 write endpoints: claim a stake by its code, create and edit plants, edit stakes.

Spec 8.5 (claim), 13.2 (bodies and responses) and 10.10 (calibration). Errors use B4's
ApiError in the 10.6 shape. Every query filters by the CURRENT_USER account (spec 3.6),
and another account's data is 404 not_found, the same as a missing id (B6 Stop-and-ask
2, approved). Writes take JSON only (8.7): a body with another media type is 415
unsupported_media_type, and a body that is not valid JSON or not an object is 422
invalid_body. Everything one request changes happens in one transaction: the endpoint
commits once, at the end, and rolls back on any error.
"""

import re
import time
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.devices import device_item
from app.api.plants import plant_body
from app.auth import CURRENT_USER, owned_plant
from app.calibration import (
    RECALIBRATION,
    SENSOR_REPLACED,
    SETUP,
    assign_device,
    clear_calibration,
    now_utc,
    set_calibration,
)
from app.db import get_session
from app.errors import (
    INVALID_BODY,
    NOT_FOUND,
    RATE_LIMITED,
    UNSUPPORTED_MEDIA_TYPE,
    ApiError,
)
from app.models import Device, Plant, Species
from scripts.create_device import claim_code_hash

router = APIRouter()

BODY_MESSAGE = "The request body does not match the 13.2 format."
UNSUPPORTED_MEDIA_TYPE_MESSAGE = (
    "This endpoint takes a JSON body (Content-Type: application/json)."
)
CLAIM_NOT_FOUND_MESSAGE = "Claim code not found"
RATE_LIMITED_MESSAGE = "Too many failed claim attempts. Try again in a minute."
DEVICE_RETIRED_MESSAGE = (
    "The stake is retired. Un-retire it before assigning it to a different plant."
)
DEVICE_NOT_FOUND_MESSAGE = "Device not found"
SPECIES_NOT_FOUND_MESSAGE = "Species not found"

# B8 Stop-and-ask 10 (approved): assigning a retired stake to a plant other than its
# current one is 409 device_retired (8.5.1, 10.6).
DEVICE_RETIRED = "device_retired"

# The claim-code response and error rules (8.5 step 4, R-20): an unknown code and an
# already-burned one get the same 404, and failed attempts are rate limited.
CLAIM_NOT_FOUND = (404, NOT_FOUND, CLAIM_NOT_FOUND_MESSAGE)


def normalize_claim_code(code: str) -> str:
    """Clean a typed claim code before hashing (B8 Stop-and-ask 1, approved by Kayden).

    Trim it, upper-case it, and fold any run of spaces, underscores or hyphens into a
    single hyphen, so " basil _ ab12 " hashes exactly like BASIL-AB12. Look-alike
    characters are NOT substituted (no O/0, I/1): a wrong code simply fails the lookup
    and gets 404.
    """
    return re.sub(r"[\s_-]+", "-", code.strip().upper())


class FailureRateLimiter:
    """A sliding-window limiter for failed attempts, held in memory (B8 answer 2).

    Keyed by account id: at most `max_failures` failed attempts per `window_s` seconds.
    A successful attempt is never recorded. A per-IP limit (spec 8.6, planned for B15)
    can be added alongside this one by building a second instance keyed by IP address.
    """

    def __init__(self, max_failures: int = 5, window_s: float = 60.0) -> None:
        self.max_failures = max_failures
        self.window_s = window_s
        self._failures: dict[int, list[float]] = {}

    def _prune(self, key: int, now: float) -> None:
        events = self._failures.get(key)
        if events is not None:
            events[:] = [t for t in events if now - t < self.window_s]

    def blocked(self, key: int) -> bool:
        """True when the key already has max_failures failures inside the window."""
        self._prune(key, time.monotonic())
        return len(self._failures.get(key, ())) >= self.max_failures

    def record_failure(self, key: int) -> None:
        now = time.monotonic()
        self._prune(key, now)
        self._failures.setdefault(key, []).append(now)

    def reset(self) -> None:
        """Test isolation: tests clear the limiter between cases (B8 answer 2)."""
        self._failures.clear()


claim_rate_limiter = FailureRateLimiter()


async def json_body(request: Request) -> Any:
    """The parsed JSON object body, with the 8.7 content-type rule applied first.

    A non-JSON media type is 415 unsupported_media_type (B8 answer 12, spec 10.6);
    a body that is not valid JSON, or not an object, is 422 invalid_body.
    """
    media_type = (request.headers.get("content-type") or "").split(";", 1)[0].strip().lower()
    if media_type != "application/json":
        raise ApiError(415, UNSUPPORTED_MEDIA_TYPE, UNSUPPORTED_MEDIA_TYPE_MESSAGE)
    try:
        body = await request.json()
    except ValueError:
        raise ApiError(422, INVALID_BODY, BODY_MESSAGE) from None
    if not isinstance(body, dict):
        raise ApiError(422, INVALID_BODY, BODY_MESSAGE)
    return body


def parse_name(raw: Any) -> str:
    """A plant or stake name: trimmed, then 1 to 100 characters (B8 answer 6)."""
    if not isinstance(raw, str):
        raise ApiError(422, INVALID_BODY, BODY_MESSAGE)
    name = raw.strip()
    if not 1 <= len(name) <= 100:
        raise ApiError(422, INVALID_BODY, BODY_MESSAGE)
    return name


def parse_target_ml(raw: Any) -> Decimal:
    """target_ml: optional, default 60; when given, 0 < value <= 9999.9 (B8 answer 6)."""
    if raw is None:
        return Decimal("60.0")
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise ApiError(422, INVALID_BODY, BODY_MESSAGE)
    value = Decimal(str(raw))
    if not 0 < value <= Decimal("9999.9"):
        raise ApiError(422, INVALID_BODY, BODY_MESSAGE)
    return value


def parse_jar_capacity(raw: Any) -> int:
    """jar_capacity_ml: required, a whole number above 0 (B8 answer 6)."""
    if isinstance(raw, bool):
        raise ApiError(422, INVALID_BODY, BODY_MESSAGE)
    if isinstance(raw, float) and raw.is_integer():
        raw = int(raw)
    if not isinstance(raw, int) or raw <= 0:
        raise ApiError(422, INVALID_BODY, BODY_MESSAGE)
    return raw


def parse_id(raw: Any) -> int:
    """An id field in a body: a whole number, else the body is malformed."""
    if isinstance(raw, bool) or not isinstance(raw, int):
        raise ApiError(422, INVALID_BODY, BODY_MESSAGE)
    return raw


def parse_calibration_pair(body: dict) -> tuple[int, int] | None:
    """The dry_raw/wet_raw pair from a body, or None when neither is sent.

    The numbers are optional but must come as a pair or not at all (B8 answer 5):
    exactly one of them is a malformed body (422 invalid_body), while a complete pair
    that fails the 10.10 check is calibration_invalid, raised later by
    set_calibration. Explicit nulls count as "not sent".
    """
    dry_raw = body.get("dry_raw")
    wet_raw = body.get("wet_raw")
    if dry_raw is None and wet_raw is None:
        return None
    if dry_raw is None or wet_raw is None:
        raise ApiError(422, INVALID_BODY, BODY_MESSAGE)
    return (dry_raw, wet_raw)


def owned_device(session: Session, device_id: int) -> Device:
    """The stake with this id, if it is claimed by CURRENT_USER; 404 otherwise.

    An unclaimed stake has no account, so it belongs to nobody and is 404 too
    (B8 answer 9). Another account's stake is 404, not 403, so the reply never shows
    that the id exists (B6 precedent).
    """
    device = session.scalar(
        select(Device).where(Device.id == device_id, Device.account_id == CURRENT_USER)
    )
    if device is None:
        raise ApiError(404, NOT_FOUND, DEVICE_NOT_FOUND_MESSAGE)
    return device


@router.post("/api/devices/claim")
async def claim_device(request: Request) -> dict:
    """Claim a stake by its claim code (8.5 step 4): set the owner and burn the code.

    The code is normalized before hashing (B8 answer 1) and looked up by its hash.
    A used code was burned at claim time, so it no longer matches anything and gets
    the same 404 as an unknown code (R-20). Failed attempts are limited to 5 per
    minute per account (B8 answer 2); the limiter is checked before the lookup, so a
    blocked account gets 429 whatever code it sends, and successful claims never
    count toward the limit.
    """
    body = await json_body(request)
    code = body.get("code")
    if not isinstance(code, str):
        raise ApiError(422, INVALID_BODY, BODY_MESSAGE)
    if claim_rate_limiter.blocked(CURRENT_USER):
        raise ApiError(429, RATE_LIMITED, RATE_LIMITED_MESSAGE)
    digest = claim_code_hash(normalize_claim_code(code))
    session = get_session()
    try:
        device = session.scalar(select(Device).where(Device.claim_code_hash == digest))
        if device is None:
            claim_rate_limiter.record_failure(CURRENT_USER)
            raise ApiError(*CLAIM_NOT_FOUND)
        device.account_id = CURRENT_USER
        device.claimed_at = now_utc()
        device.claim_code_hash = None  # burn the code (8.5 step 4)
        session.commit()
        return device_item(session, device)
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@router.post("/api/plants", status_code=201)
async def create_plant(request: Request) -> dict:
    """Create a plant (13.2): species, name, sizes, optional calibration and stake.

    moisture_threshold is copied from the species' water_threshold_pct. The
    calibration numbers are optional but must come as a pair (B8 answer 5); a valid
    pair is logged with reason setup. Assigning a stake attaches its earlier rows and
    saves the numbers via assign_device. Any failure leaves nothing behind: the whole
    request is one transaction.
    """
    session = get_session()
    try:
        body = await json_body(request)
        name = parse_name(body.get("name"))
        species_id = parse_id(body.get("species_id"))
        jar_capacity_ml = parse_jar_capacity(body.get("jar_capacity_ml"))
        target_ml = parse_target_ml(body.get("target_ml"))
        numbers = parse_calibration_pair(body)
        device = None
        if body.get("device_id") is not None:
            device = owned_device(session, parse_id(body.get("device_id")))
            if device.retired_at is not None:
                raise ApiError(409, DEVICE_RETIRED, DEVICE_RETIRED_MESSAGE)
        species = session.get(Species, species_id)
        if species is None:
            raise ApiError(404, NOT_FOUND, SPECIES_NOT_FOUND_MESSAGE)
        plant = Plant(
            account_id=CURRENT_USER,
            species_id=species.id,
            name=name,
            moisture_threshold=species.water_threshold_pct,
            target_ml=target_ml,
            jar_capacity_ml=jar_capacity_ml,
        )
        session.add(plant)
        session.flush()  # plant.id exists for the calibrations row and the stake link
        if device is not None:
            assign_device(session, device, plant, new_numbers=numbers)
        elif numbers is not None:
            set_calibration(session, plant, numbers[0], numbers[1], SETUP, device_id=None)
        session.commit()
        return plant_body(session, plant)
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@router.patch("/api/plants/{plant_id}")
async def update_plant(plant_id: int, request: Request) -> dict:
    """Edit a plant (13.2): name, target_ml, jar_capacity_ml, or a new calibration.

    dry_raw and wet_raw are always changed together (B8 answer 5): exactly one of
    them is 422 invalid_body, and a complete pair that fails the 10.10 check is 422
    calibration_invalid with nothing changed. An accepted pair is logged with reason
    recalibration.
    """
    session = get_session()
    try:
        body = await json_body(request)  # the media-type rule fires before any lookup
        plant = owned_plant(session, plant_id)
        updates: dict[str, Any] = {}
        if "name" in body:
            updates["name"] = parse_name(body["name"])
        if "target_ml" in body:
            updates["target_ml"] = parse_target_ml(body["target_ml"])
        if "jar_capacity_ml" in body:
            updates["jar_capacity_ml"] = parse_jar_capacity(body["jar_capacity_ml"])
        numbers = parse_calibration_pair(body)
        if numbers is not None:
            set_calibration(session, plant, numbers[0], numbers[1], RECALIBRATION, device_id=None)
        for field, value in updates.items():
            setattr(plant, field, value)
        session.commit()
        return plant_body(session, plant)
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@router.patch("/api/devices/{device_id}")
async def update_device(device_id: int, request: Request) -> dict:
    """Edit a stake (13.2): rename, assign, retire or un-retire, mark sensor replaced.

    Retiring only sets or clears retired_at; it never touches the owner, the plant
    link, the plant's calibration or the key hash (8.5.1). plant_id null unassigns
    the stake, which is allowed even while retired, and the plant keeps its
    calibration (B8 answer 7). Assigning a retired stake to a plant other than its
    current one is 409 device_retired; re-assigning it to the plant it already
    waters is a no-op (B8 answer 7). sensor_replaced clears the stake's plant's
    calibration and logs the row; on a stake with no plant it is a no-op that
    returns 200 (B8 answer 9). The flags are applied in the order name, retired,
    plant_id, sensor_replaced, so a request that both reassigns and marks the sensor
    replaced clears the new plant's calibration.
    """
    session = get_session()
    try:
        body = await json_body(request)  # the media-type rule fires before any lookup
        device = owned_device(session, device_id)
        if "name" in body:
            device.name = None if body["name"] is None else parse_name(body["name"])
        if "retired" in body:
            flag = body["retired"]
            if not isinstance(flag, bool):
                raise ApiError(422, INVALID_BODY, BODY_MESSAGE)
            if flag:
                if device.retired_at is None:
                    device.retired_at = now_utc()
            else:
                device.retired_at = None
        if "plant_id" in body:
            raw = body["plant_id"]
            if raw is None:
                device.plant_id = None  # unassign; the plant keeps its calibration
            else:
                plant = owned_plant(session, parse_id(raw))
                if device.retired_at is not None and plant.id != device.plant_id:
                    raise ApiError(409, DEVICE_RETIRED, DEVICE_RETIRED_MESSAGE)
                assign_device(session, device, plant)
        if "sensor_replaced" in body:
            flag = body["sensor_replaced"]
            if not isinstance(flag, bool):
                raise ApiError(422, INVALID_BODY, BODY_MESSAGE)
            if flag and device.plant_id is not None:
                plant = session.get(Plant, device.plant_id)
                clear_calibration(session, plant, SENSOR_REPLACED, device_id=device.id)
        session.commit()
        return device_item(session, device)
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
