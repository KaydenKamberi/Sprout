"""GET /api/species: species search, up to 10 results (spec 8.4, 13.2)."""

from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import or_, select

from app.db import get_session
from app.models import Species

router = APIRouter()

SEARCH_LIMIT = 10


@router.get("/api/species")
def search_species(q: Annotated[str | None, Query()] = None) -> list[dict]:
    """Up to 10 matches on the common or scientific name (MySQL compares case-insensitively)."""
    session = get_session()
    try:
        statement = select(Species).order_by(Species.common_name).limit(SEARCH_LIMIT)
        if q:
            pattern = f"%{q}%"
            statement = (
                select(Species)
                .where(
                    or_(
                        Species.common_name.like(pattern),
                        Species.scientific_name.like(pattern),
                    )
                )
                .order_by(Species.common_name)
                .limit(SEARCH_LIMIT)
            )
        return [
            {"id": s.id, "common_name": s.common_name, "scientific_name": s.scientific_name}
            for s in session.scalars(statement)
        ]
    finally:
        session.close()
