import logging

from fastapi import Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.models.schemas import ErrorResponse

logger = logging.getLogger(__name__)


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Returns a structured JSON error payload for Pydantic request validation errors."""
    correlation_id = getattr(request.state, "correlation_id", None)
    payload = ErrorResponse(
        error="ValidationError",
        detail=exc.errors(),
        correlation_id=correlation_id,
    )
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=payload.model_dump(mode="json"),
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catches unexpected server exceptions and returns a consistent JSON error response."""
    correlation_id = getattr(request.state, "correlation_id", None)
    logger.exception(f"[{correlation_id}] Unhandled exception: {exc}")
    payload = ErrorResponse(
        error="InternalServerError",
        detail="An unexpected internal error occurred.",
        correlation_id=correlation_id,
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=payload.model_dump(mode="json"),
    )

