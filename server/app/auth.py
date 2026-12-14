"""The current user and the ownership checks every read endpoint shares (spec 3.6).

Accounts do not exist until B15, so B6 builds against the seeded account: one
CURRENT_USER constant (account id 1), and every query filtered by that account. When B15
lands the constant becomes the session user and nothing else changes.

The approved alert messages (B6 Stop-and-ask 1, Kayden's wording in PR 20) also live
here, because the alerts endpoint and any later card that raises alerts quote them.
"""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import NOT_FOUND, ApiError
from app.models import Account, Plant

CURRENT_USER = 1  # The seeded account (spec 3.6). B15 replaces this with the session user.

# B6 Stop-and-ask 1 (approved by Kayden, PR 20): the dashboard message per alert type.
ALERT_MESSAGES = {
    "low_water": "Refill the jar",
    "low_battery": "Battery is low. Charge the stake",
    "low_light": "Not enough light for 3 days. Move it somewhere brighter",
    "device_offline": "The stake hasn't synced in over a day",
    "failed_delivery": "The last two waterings didn't reach the soil. Check the tube and the jar",
    "pump_shortfall": "The target amount takes too long to pump. Lower the target ml",
}


def iso_z(t: datetime | None) -> str | None:
    """A UTC ISO-8601 time ending in Z at second precision (spec 13.2, 8.8)."""
    if t is None:
        return None
    if t.tzinfo is not None:
        t = t.astimezone(UTC).replace(tzinfo=None)
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def get_account(session: Session) -> Account:
    """The CURRENT_USER account; 404 if it is missing (an empty test database)."""
    account = session.get(Account, CURRENT_USER)
    if account is None:
        raise ApiError(404, NOT_FOUND, "Account not found")
    return account


def owned_plant(session: Session, plant_id: int) -> Plant:
    """The plant with this id, if it belongs to CURRENT_USER; 404 otherwise.

    B6 Stop-and-ask 2 (approved): another account's data is 404 not_found everywhere, so
    a wrong id and someone else's id are indistinguishable.
    """
    plant = session.scalar(
        select(Plant).where(Plant.id == plant_id, Plant.account_id == CURRENT_USER)
    )
    if plant is None:
        raise ApiError(404, NOT_FOUND, "Plant not found")
    return plant
