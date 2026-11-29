import json
import unittest
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock, patch

from pydantic import ValidationError

from app.models.schemas import OrderItem, OrderPayload, SagaContext
from app.services.orchestrator import SagaOrchestrator


class TestOrchestratorConsumer(unittest.IsolatedAsyncioTestCase):
    def _make_incoming_message(self, body: bytes):
        msg = MagicMock()
        msg.body = body
        msg.correlation_id = "CORR-TEST"

        @asynccontextmanager
        async def fake_process(**kwargs):
            yield

        msg.process = fake_process
        return msg

    async def test_process_valid_message_executes_saga(self):
        orchestrator = SagaOrchestrator(failure_rate=0.0)
        order = OrderPayload(
            order_id="ORD-CONS-1",
            customer_id="CUST-C",
            customer_email="c@corp.com",
            total_amount=50.0,
            items=[OrderItem(item_id="I-1", name="Part", quantity=1, unit_price=50.0)],
        )
        ctx = SagaContext(order=order)
        msg = self._make_incoming_message(json.dumps(ctx.model_dump(mode="json")).encode("utf-8"))

        with patch.object(orchestrator, "execute_saga", new_callable=AsyncMock) as mock_exec:
            await orchestrator._process_incoming_message(msg)
        mock_exec.assert_awaited_once()

    async def test_process_malformed_json_raises_for_dlq(self):
        orchestrator = SagaOrchestrator()
        msg = self._make_incoming_message(b"{not-valid-json")

        with self.assertRaises(json.JSONDecodeError):
            await orchestrator._process_incoming_message(msg)

    async def test_process_invalid_schema_raises_for_dlq(self):
        orchestrator = SagaOrchestrator()
        msg = self._make_incoming_message(json.dumps({"unexpected": "fields"}).encode("utf-8"))

        with self.assertRaises(ValidationError):
            await orchestrator._process_incoming_message(msg)
