import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from app.models.schemas import OrderItem, OrderPayload, SagaContext, SagaStatus, StepStatus
from app.services.orchestrator import SagaOrchestrator
from app.services.repository import SagaRepository


def make_sample_order(order_id: str = "ORD-TEST-001") -> OrderPayload:
    return OrderPayload(
        order_id=order_id,
        customer_id="CUST-100",
        customer_email="buyer@enterprise.com",
        currency="USD",
        total_amount=250.0,
        items=[
            OrderItem(item_id="SKU-1", name="Industrial Sensor", quantity=2, unit_price=125.0)
        ],
    )


class TestSagaOrchestrator(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.temp_dir.name) / "test_orchestrator.db")
        self.repo = SagaRepository(db_path=self.db_path)
        await self.repo.init_db()

    async def asyncTearDown(self):
        self.temp_dir.cleanup()

    async def test_saga_completes_successfully(self):
        orchestrator = SagaOrchestrator(failure_rate=0.0)
        context = SagaContext(order=make_sample_order("ORD-SUCCESS-01"))

        with patch("app.services.orchestrator.saga_repository", self.repo), \
             patch("app.services.orchestrator.asyncio.sleep", new_callable=AsyncMock):
            result = await orchestrator.execute_saga(context)

        self.assertEqual(result.status, SagaStatus.COMPLETED)
        self.assertEqual(result.current_step, "SAGA_COMPLETED")
        self.assertIsNotNone(result.inventory)
        self.assertEqual(result.inventory.status, StepStatus.SUCCESS)
        self.assertIsNotNone(result.payment)
        self.assertEqual(result.payment.status, StepStatus.SUCCESS)
        self.assertIsNotNone(result.shipping)
        self.assertEqual(result.shipping.status, StepStatus.SUCCESS)

        persisted = await self.repo.get_saga(context.saga_id)
        self.assertIsNotNone(persisted)
        self.assertEqual(persisted.status, SagaStatus.COMPLETED)
        events = [(e.step_name, e.event) for e in persisted.execution_history]
        self.assertEqual(
            events,
            [
                ("INVENTORY", "RESERVED"),
                ("PAYMENT", "PROCESSED"),
                ("SHIPPING", "DISPATCHED"),
                ("SAGA", "COMPLETED"),
            ],
        )

    async def test_saga_compensates_inventory_on_payment_failure(self):
        orchestrator = SagaOrchestrator(failure_rate=1.0)
        context = SagaContext(order=make_sample_order("ORD-ROLLBACK-01"))

        with patch("app.services.orchestrator.saga_repository", self.repo), \
             patch("app.services.orchestrator.asyncio.sleep", new_callable=AsyncMock):
            result = await orchestrator.execute_saga(context)

        self.assertEqual(result.status, SagaStatus.COMPENSATED)
        self.assertIsNotNone(result.inventory)
        self.assertEqual(result.inventory.status, StepStatus.COMPENSATED)
        self.assertIsNotNone(result.payment)
        self.assertEqual(result.payment.status, StepStatus.FAILED)
        self.assertIsNone(result.shipping)
        self.assertIn("Payment declined", result.error_message)

        persisted = await self.repo.get_saga(context.saga_id)
        self.assertIsNotNone(persisted)
        self.assertEqual(persisted.status, SagaStatus.COMPENSATED)

    async def test_saga_compensates_payment_and_inventory_on_shipping_failure(self):
        orchestrator = SagaOrchestrator(failure_rate=0.0)
        context = SagaContext(order=make_sample_order("ORD-SHIP-FAIL-01"))

        with patch("app.services.orchestrator.saga_repository", self.repo), \
             patch("app.services.orchestrator.asyncio.sleep", new_callable=AsyncMock), \
             patch.object(orchestrator, "step_dispatch_shipping", side_effect=RuntimeError("Carrier API down")):
            result = await orchestrator.execute_saga(context)

        self.assertEqual(result.status, SagaStatus.COMPENSATED)
        self.assertEqual(result.inventory.status, StepStatus.COMPENSATED)
        self.assertEqual(result.payment.status, StepStatus.COMPENSATED)
        self.assertIsNone(result.shipping)
        self.assertIn("Shipping step failed", result.error_message)

    async def test_saga_invokes_outbound_notifier_on_completion(self):
        orchestrator = SagaOrchestrator(failure_rate=0.0)
        context = SagaContext(order=make_sample_order("ORD-NOTIF-CB"))

        with patch("app.services.orchestrator.saga_repository", self.repo), \
             patch("app.services.orchestrator.asyncio.sleep", new_callable=AsyncMock), \
             patch(
                 "app.services.orchestrator.notifier_service.notify_saga_terminal_state",
                 new_callable=AsyncMock,
             ) as mock_notify:
            await orchestrator.execute_saga(context)

        mock_notify.assert_awaited_once()

