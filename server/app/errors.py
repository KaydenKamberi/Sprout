"""The one error shape for every API error (spec 10.6).

ApiError carries an HTTP status, a code and a message. The handler registered in
main.py turns any ApiError into the 10.6 body:

    { "error": { "code": ..., "message": ... } }

Later cards (B3, B6 and on) raise ApiError and reuse this shape.
"""

from fastapi import Request
from fastapi.responses import JSONResponse

# The 422 and 503 codes (B3 Stop-and-ask 5, approved by Kayden): they match the style of
# "unauthorized" (B4), "not_found" and "already_pending". The app-wide handler for
# FastAPI's own body-validation errors (main.py) and B3's endpoint use them.
INVALID_BODY = "invalid_body"
UNAVAILABLE = "unavailable"
INVALID_BODY_MESSAGE = "The upload body does not match the 8.1 format."

# The read-endpoint codes (B6 Stop-and-ask 2 and 9, approved by Kayden): another
# account's data is 404 not_found everywhere (a 403 would confirm the ID exists, and
# 403 stays unused), and an out-of-range or non-numeric ?days= is 422 invalid_query.
NOT_FOUND = "not_found"
INVALID_QUERY = "invalid_query"

# B8's codes (B8 Stop-and-ask answers 2 and 12, approved by Kayden): failed claim
# attempts are 429 rate_limited, and a write without the 8.7 JSON content type is
# 415 unsupported_media_type.
RATE_LIMITED = "rate_limited"
UNSUPPORTED_MEDIA_TYPE = "unsupported_media_type"


class ApiError(Exception):
    """An API error with an HTTP status, a code and a message (spec 10.6)."""

    def __init__(self, status: int, code: str, message: str):
        self.status = status
        self.code = code
        self.message = message
        super().__init__(f"{status} {code}: {message}")


def error_body(error: ApiError) -> dict:
    """The 10.6 body for an ApiError: { "error": { "code": ..., "message": ... } }."""
    return {"error": {"code": error.code, "message": error.message}}


def api_error_handler(request: Request, error: ApiError) -> JSONResponse:
    """The FastAPI exception handler registered in main.py for every ApiError."""
    return JSONResponse(status_code=error.status, content=error_body(error))
