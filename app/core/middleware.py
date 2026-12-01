import logging
import time
from uuid import uuid4

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.config import settings
from app.core.metrics import HTTP_CORRELATED_REQUESTS_TOTAL

logger = logging.getLogger(__name__)


class CorrelationIDMiddleware(BaseHTTPMiddleware):
    """
    Propagates or generates a correlation ID header on every HTTP request and response,
    and logs request latency for distributed tracing.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        header_name = settings.CORRELATION_HEADER
        incoming_id = request.headers.get(header_name)
        correlation_id = incoming_id.strip() if incoming_id and incoming_id.strip() else str(uuid4())
        source = "client" if incoming_id and incoming_id.strip() else "generated"

        request.state.correlation_id = correlation_id
        HTTP_CORRELATED_REQUESTS_TOTAL.labels(source=source).inc()

        start_time = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - start_time) * 1000.0

        response.headers[header_name] = correlation_id
        logger.debug(
            f"[{correlation_id}] {request.method} {request.url.path} -> "
            f"{response.status_code} ({elapsed_ms:.2f} ms)"
        )
        return response

