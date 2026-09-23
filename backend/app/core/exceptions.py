"""Application-level exceptions and their FastAPI exception handlers.

Business/service code raises these typed exceptions instead of
constructing HTTPException directly, keeping HTTP status-code
decisions in one place (this module) rather than scattered through
route handlers.
"""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse


class OceanSentinelError(Exception):
    """Base class for all application-raised errors."""

    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    error_code: str = "internal_error"

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class NotFoundError(OceanSentinelError):
    status_code = status.HTTP_404_NOT_FOUND
    error_code = "not_found"


class ValidationError(OceanSentinelError):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    error_code = "validation_error"


class ServiceUnavailableError(OceanSentinelError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    error_code = "service_unavailable"


def _error_body(error_code: str, message: str) -> dict[str, dict[str, str]]:
    return {"error": {"code": error_code, "message": message}}


async def ocean_sentinel_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handle any typed application error with a consistent JSON shape.

    Starlette's `add_exception_handler` typing requires the handler to accept
    a plain `Exception`; we register this handler only for `OceanSentinelError`
    and its subclasses, so the narrowing assert below is always satisfied.
    """
    assert isinstance(exc, OceanSentinelError)
    return JSONResponse(
        status_code=exc.status_code,
        content=_error_body(exc.error_code, exc.message),
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch-all fallback so unexpected errors never leak a raw traceback to clients."""
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=_error_body("internal_error", "An unexpected error occurred."),
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach all application exception handlers to the FastAPI app."""
    app.add_exception_handler(OceanSentinelError, ocean_sentinel_error_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
