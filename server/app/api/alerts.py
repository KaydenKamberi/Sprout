"""GET /api/plants/:id/alerts: the open alerts with their dashboard message (spec 10.4, 13.2)."""

from fastapi import APIRouter

from app.api.plants import open_alerts
from app.auth import ALERT_MESSAGES, iso_z, owned_plant
from app.db import get_session

router = APIRouter()


@router.get("/api/plants/{plant_id}/alerts")
def plant_alerts(plant_id: int) -> list[dict]:
    session = get_session()
    try:
        plant = owned_plant(session, plant_id)
        return [
            {
                "id": alert.id,
                "type": alert.type,
                "raised_at": iso_z(alert.raised_at),
                "message": ALERT_MESSAGES[alert.type],  # B6 Stop-and-ask 1, approved
            }
            for alert in open_alerts(session, plant.id)
        ]
    finally:
        session.close()
