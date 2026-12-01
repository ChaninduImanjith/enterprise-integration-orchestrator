import logging
from typing import Optional

import httpx

from app.core.config import settings
from app.core.metrics import OUTBOUND_NOTIFICATIONS_TOTAL
from app.models.schemas import SagaContext

logger = logging.getLogger(__name__)


class OutboundNotifier:
    """
    Dispatches asynchronous HTTP webhook callbacks when a Saga reaches a terminal state.
    Target URL can be configured globally via CALLBACK_WEBHOOK_URL or per-order metadata.
    """

    async def notify_saga_terminal_state(self, context: SagaContext) -> bool:
        callback_url: Optional[str] = (
            context.order.metadata.get("callback_url")
            or settings.CALLBACK_WEBHOOK_URL
        )
        if not callback_url:
            return False

        payload = {
            "saga_id": context.saga_id,
            "order_id": context.order.order_id,
            "status": context.status.value,
            "current_step": context.current_step,
            "error_message": context.error_message,
            "updated_at": context.updated_at.isoformat(),
        }

        try:
            async with httpx.AsyncClient(timeout=settings.CALLBACK_TIMEOUT_SECONDS) as client:
                response = await client.post(str(callback_url), json=payload)
                response.raise_for_status()
            OUTBOUND_NOTIFICATIONS_TOTAL.labels(status="success").inc()
            logger.info(f"[{context.saga_id}] Dispatched terminal state notification to {callback_url}")
            return True
        except Exception as exc:
            OUTBOUND_NOTIFICATIONS_TOTAL.labels(status="failed").inc()
            logger.warning(f"[{context.saga_id}] Outbound notification to {callback_url} failed: {exc}")
            return False


notifier_service = OutboundNotifier()

