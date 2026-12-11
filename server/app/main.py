"""The Sprout FastAPI app.

POST /api/readings (task card B3) and the B6 read endpoints. Later checkpoints add more,
following spec sections 8 and 10.
"""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.alerts import router as alerts_router
from app.api.devices import router as devices_router
from app.api.me import router as me_router
from app.api.plants import router as plants_router
from app.api.readings import router as readings_router
from app.api.setup import router as setup_router
from app.api.species import router as species_router
from app.errors import INVALID_BODY, INVALID_BODY_MESSAGE, ApiError, api_error_handler, error_body

app = FastAPI(title="Sprout")

app.add_exception_handler(ApiError, api_error_handler)


def request_validation_error_handler(
    request: Request, error: RequestValidationError
) -> JSONResponse:
    """FastAPI's own body-validation errors (bad JSON, a non-object body) in the 10.6 shape."""
    return JSONResponse(
        status_code=422, content=error_body(ApiError(422, INVALID_BODY, INVALID_BODY_MESSAGE))
    )


app.add_exception_handler(RequestValidationError, request_validation_error_handler)
app.include_router(readings_router)
# B6 read endpoints; one include_router line per file, as the card allows.
app.include_router(me_router)
app.include_router(plants_router)
app.include_router(species_router)
app.include_router(devices_router)
# B8: claim and plant setup; one include_router line, as the card allows.
app.include_router(setup_router)
app.include_router(alerts_router)
