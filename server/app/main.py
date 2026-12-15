"""The Sprout FastAPI app.

POST /api/readings (task card B3) and the B6 read endpoints. Later checkpoints add more,
following spec sections 8 and 10.

B16: starts the scheduled jobs (only when SPROUT_SCHEDULER=1, see app/jobs/scheduler.py)
and serves the built dashboard from web/dist (spec 5.1).
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from starlette.convertors import Convertor, register_url_convertor

from app.api.alerts import router as alerts_router
from app.api.devices import router as devices_router
from app.api.me import router as me_router
from app.api.plants import router as plants_router
from app.api.readings import router as readings_router
from app.api.setup import router as setup_router
from app.api.species import router as species_router
from app.api.water import router as water_router
from app.errors import INVALID_BODY, INVALID_BODY_MESSAGE, ApiError, api_error_handler, error_body
from app.jobs.scheduler import shutdown_scheduler, start_scheduler


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """B16: start the scheduler (a no-op unless SPROUT_SCHEDULER=1) and stop it on exit."""
    start_scheduler()
    try:
        yield
    finally:
        shutdown_scheduler()


app = FastAPI(title="Sprout", lifespan=lifespan)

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
# B9: Water now and refill; one include_router line, as the card allows.
app.include_router(water_router)


# B16: the built dashboard (spec 5.1). The built React files in web/dist are served by
# this app, and "any path that is not /api/... returns index.html so React Router works".
WEB_DIST = Path(__file__).resolve().parents[2] / "web" / "dist"


class _NotApiPath(Convertor):
    """Matches any path except "api" and "api/...", so /api/... routing is untouched."""

    regex = r"(?!api(?:/|$)).*"

    def convert(self, value: str) -> str:
        return value

    def to_string(self, value: str) -> str:
        return value


register_url_convertor("not_api_path", _NotApiPath())


def add_dashboard(target: FastAPI, dist_dir: Path) -> bool:
    """Serve dist_dir's files, and index.html for every other path that is not /api/...
    Skipped (returns False) when dist_dir/index.html does not exist, as in CI and local
    development.

    The route never matches /api or /api/..., so every API path behaves exactly as without
    the dashboard (an unknown /api/... path keeps FastAPI's own 404 or 405).
    """
    dist = dist_dir.resolve()
    index = dist / "index.html"
    if not index.is_file():
        return False

    @target.api_route("/{path:not_api_path}", methods=["GET", "HEAD"], include_in_schema=False)
    def dashboard(path: str) -> FileResponse:
        if path:
            candidate = (dist / path).resolve()
            if candidate.is_relative_to(dist) and candidate.is_file():
                return FileResponse(candidate)
        return FileResponse(index)

    return True


add_dashboard(app, WEB_DIST)
