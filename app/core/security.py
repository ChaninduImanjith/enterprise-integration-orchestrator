import hashlib
import hmac
import logging

from fastapi import HTTPException, Request, status

from app.core.config import settings
from app.core.metrics import WEBHOOK_SIGNATURE_FAILURES_TOTAL

logger = logging.getLogger(__name__)


def compute_hmac_signature(payload_bytes: bytes, secret: str) -> str:
    """Computes a lowercase hex HMAC-SHA256 digest for the given payload."""
    return hmac.new(secret.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()


async def verify_webhook_signature(request: Request) -> None:
    """
    FastAPI dependency that validates HMAC-SHA256 webhook signatures
    when WEBHOOK_SECRET is configured. Skips verification if unset.
    """
    secret = settings.WEBHOOK_SECRET
    if not secret:
        return

    signature_header = settings.WEBHOOK_SIGNATURE_HEADER
    provided_sig = request.headers.get(signature_header)
    if not provided_sig:
        WEBHOOK_SIGNATURE_FAILURES_TOTAL.labels(reason="missing").inc()
        logger.warning(f"Missing {signature_header} header on webhook request.")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Missing required {signature_header} header.",
        )

    raw_body = await request.body()
    expected_sig = compute_hmac_signature(raw_body, secret)
    normalized_provided = provided_sig.removeprefix("sha256=").strip()

    if not hmac.compare_digest(expected_sig, normalized_provided):
        WEBHOOK_SIGNATURE_FAILURES_TOTAL.labels(reason="mismatch").inc()
        logger.warning("Webhook HMAC signature mismatch.")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid webhook signature.",
        )

