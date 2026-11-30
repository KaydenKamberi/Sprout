"""create_device: turn a bare stake into a devices row (spec 10.8, DEC-21).

Run from server/ with `uv run python -m scripts.create_device`. Prints, once, the
serial, a new random device key and a claim code (WORD-4CHARS). Only hashes are
stored, never the plain values (spec 8.7, DEC-18):

- the device key as argon2, via B4's hash_device_key, so the stake passes B4's
  authenticate_device check;
- the claim code as HMAC-SHA-256 under CLAIM_CODE_SECRET (B17 Stop-and-ask 4).
  The code must be findable from the code alone when someone claims the stake
  (8.5 step 4), and HMAC also keeps a leaked database from cracking the codes
  (10 words x 32^4 is only about 10 million codes).

The claim code is printed on a sticker and typed once to claim the stake; after
claiming it is burned and any later attempt returns 404 (8.5 step 4, R-20).

Approved in B17's Stop-and-ask (PR 11): serials are the next free SPROUT-001,
002, ... and never 900-999 (SPROUT-901 to 903 belong to the simulator, B2);
the device key is 32 lowercase hex characters; claim codes use the fixed word
list and unambiguous character set below.
"""

import hashlib
import hmac
import os
import re
import secrets

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_session
from app.device_auth import hash_device_key
from app.models import Device

# Approved (B17 Stop-and-ask 3): a fixed list of short single words, uppercase, in the
# code. The species CSV is not read: its names change and some are two words.
CLAIM_WORDS = (
    "BASIL",
    "MINT",
    "FERN",
    "JADE",
    "LILY",
    "SAGE",
    "THYME",
    "IVY",
    "CHIVE",
    "POTHOS",
)

# Approved (B17 Stop-and-ask 3): A-Z minus I and O, plus digits 2-9. Look-alikes are
# left out because people type the code from a sticker (32 characters).
CLAIM_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

SERIAL_RE = re.compile(r"SPROUT-(\d{3})")
SERIAL_MAX = 899  # never assign 900-999: SPROUT-901 to 903 belong to the simulator (B2)
SERIAL_ATTEMPTS = 5  # retries if another run takes the serial first


def generate_device_key() -> str:
    """The device key: 32 lowercase hex characters (B17 Stop-and-ask 2)."""
    return secrets.token_hex(16)


def generate_claim_code() -> str:
    """A claim code, WORD-4CHARS (8.5), from the approved word list and charset."""
    word = secrets.choice(CLAIM_WORDS)
    chars = "".join(secrets.choice(CLAIM_CHARS) for _ in range(4))
    return f"{word}-{chars}"


def claim_code_hash(claim_code: str) -> str:
    """The HMAC-SHA-256 of the claim code under CLAIM_CODE_SECRET, for devices.claim_code_hash.

    Lookupable by code alone (8.5 step 4); not crackable from the database alone,
    because the attacker would need the secret too (B17 Stop-and-ask 4).
    """
    secret = os.environ.get("CLAIM_CODE_SECRET")
    if not secret:
        raise RuntimeError("CLAIM_CODE_SECRET is not set. See .env.example at the repo root.")
    return hmac.new(secret.encode("utf-8"), claim_code.encode("utf-8"), hashlib.sha256).hexdigest()


def next_serial(session: Session) -> str:
    """The next free serial: SPROUT-001, 002, ...; never 900-999 (B17 Stop-and-ask 1)."""
    used = {
        int(match.group(1))
        for serial in session.execute(select(Device.serial)).scalars()
        if (match := SERIAL_RE.fullmatch(serial))
    }
    for number in range(1, SERIAL_MAX + 1):
        if number not in used:
            return f"SPROUT-{number:03d}"
    raise RuntimeError("No free serial: SPROUT-001 to SPROUT-899 are all in use.")


def create_device(session: Session) -> tuple[Device, str, str]:
    """Create the stake's devices row; return (device, device key, claim code).

    Only hashes are stored. The key and claim code come back so main() can print them
    once; they are stored nowhere else (not in the database, logs, tests or the repo).
    """
    key = generate_device_key()
    claim_code = generate_claim_code()
    for _ in range(SERIAL_ATTEMPTS):
        device = Device(
            serial=next_serial(session),
            key_hash=hash_device_key(key),
            claim_code_hash=claim_code_hash(claim_code),
        )
        session.add(device)
        try:
            session.commit()
        except IntegrityError:
            session.rollback()  # another run took the serial; take the next free one
            continue
        return device, key, claim_code
    raise RuntimeError(f"Could not allocate a free serial after {SERIAL_ATTEMPTS} attempts.")


def main() -> None:
    """Print, once, the serial, the device key and the claim code (spec 10.8)."""
    session = get_session()
    try:
        device, key, claim_code = create_device(session)
    finally:
        session.close()
    print(f"serial:     {device.serial}")
    print(f"device key: {key}")
    print(f"claim code: {claim_code}")
    print("Keep these out of logs and screenshots. The claim code goes on a sticker (8.5).")


if __name__ == "__main__":
    main()
