import unittest

from pydantic import ValidationError

from app.models.message import IntegrationMessage
from app.models.schemas import OrderItem, OrderPayload, WorkflowEvent


class TestSchemas(unittest.TestCase):
    def test_order_payload_normalizes_currency_and_validates_email(self):
        order = OrderPayload(
            customer_id="C-1",
            customer_email=" buyer@corp.com ",
            currency=" eur ",
            total_amount=50.0,
            items=[OrderItem(item_id="I-1", name="Part", quantity=1, unit_price=50.0)],
        )
        self.assertEqual(order.currency, "EUR")
        self.assertEqual(order.customer_email, "buyer@corp.com")

        with self.assertRaises(ValidationError):
            OrderPayload(
                customer_id="C-1",
                customer_email="invalid-email",
                currency="USD",
                total_amount=50.0,
                items=[OrderItem(item_id="I-1", name="Part", quantity=1, unit_price=50.0)],
            )

        with self.assertRaises(ValidationError):
            OrderPayload(
                customer_id="C-1",
                customer_email="buyer@corp.com",
                currency="US",
                total_amount=50.0,
                items=[OrderItem(item_id="I-1", name="Part", quantity=1, unit_price=50.0)],
            )

    def test_integration_message_and_workflow_event_defaults(self):
        msg = IntegrationMessage(event_type="order.created", source="erp-service")
        self.assertTrue(len(msg.id) > 0)
        self.assertTrue(len(msg.correlation_id) > 0)

        evt = WorkflowEvent(event_type="saga.order.start", saga_id="SAGA-1")
        self.assertEqual(evt.saga_id, "SAGA-1")
        self.assertIsNotNone(evt.timestamp)
