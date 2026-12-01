import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from app.models.schemas import OrderItem, OrderPayload, SagaContext, SagaStatus
from app.services.notifier import OutboundNotifier


class TestOutboundNotifier(unittest.IsolatedAsyncioTestCase):
    def _make_context(self, callback_url: str | None = None) -> SagaContext:
        metadata = {"callback_url": callback_url} if callback_url else {}
        order = OrderPayload(
            order_id="ORD-NOTIF-1",
            customer_id="CUST-N",
            customer_email="n@corp.com",
            total_amount=40.0,
            items=[OrderItem(item_id="I-1", name="Item", quantity=1, unit_price=40.0)],
            metadata=metadata,
        )
        return SagaContext(order=order, status=SagaStatus.COMPLETED, current_step="SAGA_COMPLETED")

    async def test_skips_when_no_callback_url_configured(self):
        notifier = OutboundNotifier()
        ctx = self._make_context()
        with patch("app.services.notifier.settings.CALLBACK_WEBHOOK_URL", ""):
            sent = await notifier.notify_saga_terminal_state(ctx)
        self.assertFalse(sent)

    async def test_dispatches_callback_successfully(self):
        notifier = OutboundNotifier()
        ctx = self._make_context("https://hooks.example.com/saga")
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=mock_resp) as mock_post:
            sent = await notifier.notify_saga_terminal_state(ctx)

        self.assertTrue(sent)
        mock_post.assert_awaited_once()

    async def test_handles_callback_error_gracefully(self):
        notifier = OutboundNotifier()
        ctx = self._make_context("https://hooks.example.com/saga")

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock, side_effect=RuntimeError("Network down")):
            sent = await notifier.notify_saga_terminal_state(ctx)

        self.assertFalse(sent)

