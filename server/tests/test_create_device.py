"""B17: create_device creates a stake's devices row with hashes, not secrets (spec 10.8).

The tests call create_device against the test database. CLAIM_CODE_SECRET is set here
(never a real secret, and CI does not have one) because claim_code_hash reads it from
the environment at call time.
"""

import re

import pytest
from sqlalchemy import select

from app.device_auth import authenticate_device
from app.models import Device
from scripts.create_device import (
    CLAIM_CHARS,
    CLAIM_WORDS,
    claim_code_hash,
    create_device,
    generate_claim_code,
    generate_device_key,
    next_serial,
)

SECRET = "test-only-claim-code-secret"


@pytest.fixture(autouse=True)
def claim_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every test sets CLAIM_CODE_SECRET itself; CI has no such variable."""
    monkeypatch.setenv("CLAIM_CODE_SECRET", SECRET)


def claim_code_pattern() -> str:
    return rf"^(?:{'|'.join(CLAIM_WORDS)})-[{''.join(CLAIM_CHARS)}]{{4}}$"


def test_one_row_with_the_printed_serial(db_session) -> None:
    device, key, claim_code = create_device(db_session)

    rows = db_session.execute(select(Device)).scalars().all()
    assert len(rows) == 1
    assert rows[0].id == device.id
    assert rows[0].serial == device.serial
    assert key and claim_code  # the printed values exist (and exist only here)


def test_printed_serial_and_claim_code_match_the_approved_formats(db_session) -> None:
    device, key, claim_code = create_device(db_session)

    assert re.fullmatch(r"SPROUT-\d{3}", device.serial)  # 8.3: "SPROUT-" + 3 digits
    assert not re.fullmatch(r"SPROUT-9\d{2}", device.serial)  # 900-999 are the simulator's
    assert re.fullmatch(claim_code_pattern(), claim_code)


def test_row_holds_hashes_and_the_key_passes_b4_authenticate_device(db_session) -> None:
    device, key, claim_code = create_device(db_session)

    stored = db_session.execute(select(Device).where(Device.id == device.id)).scalar_one()
    assert stored.key_hash != key and key not in stored.key_hash
    assert stored.claim_code_hash != claim_code
    assert stored.claim_code_hash == claim_code_hash(claim_code)  # HMAC-SHA-256 under the secret
    assert authenticate_device(db_session, device.serial, f"Bearer {key}").id == device.id


def test_two_runs_create_two_different_serials_keys_and_claim_codes(db_session) -> None:
    first = create_device(db_session)
    second = create_device(db_session)

    assert first[0].serial != second[0].serial
    assert first[1] != second[1]
    assert first[2] != second[2]


def test_next_free_serial_starts_at_001_and_skips_900_999(db_session) -> None:
    assert next_serial(db_session) == "SPROUT-001"

    for serial in ("SPROUT-001", "SPROUT-002", "SPROUT-901", "SPROUT-903"):
        db_session.add(Device(serial=serial, key_hash="x"))
    db_session.commit()

    assert next_serial(db_session) == "SPROUT-003"  # 900-999 are never assigned


def test_generated_keys_and_claim_codes_use_the_approved_charsets() -> None:
    for _ in range(20):
        key = generate_device_key()
        assert len(key) == 32
        assert re.fullmatch(r"[0-9a-f]{32}", key)

        claim_code = generate_claim_code()
        word, chars = claim_code.split("-")
        assert word in CLAIM_WORDS
        assert len(chars) == 4 and all(c in CLAIM_CHARS for c in chars)
        assert "I" not in chars and "O" not in chars and "0" not in chars and "1" not in chars
