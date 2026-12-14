"""GET /api/me: the current account (spec 13.2)."""

from fastapi import APIRouter

from app.auth import get_account
from app.db import get_session

router = APIRouter()


@router.get("/api/me")
def me() -> dict:
    session = get_session()
    try:
        account = get_account(session)
        return {"id": account.id, "email": account.email, "timezone": account.timezone}
    finally:
        session.close()
