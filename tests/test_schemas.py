import unittest

from pydantic import ValidationError

from app.models.message import IntegrationMessage
from app.models.schemas import (
    DLQMessageInfo,
    OrderItem,
    OrderPayload,
    SagaStatus,
    SagaTimelineResponse,
    StepAuditEntry,
    WorkflowEvent,
)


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

    def test_dlq_message_info_and_timeline_response(self):
        dlq_msg = DLQMessageInfo(correlation_id="SAGA-ERR", body={"error": "bad json"})
        self.assertFalse(dlq_msg.redelivered)
        self.assertEqual(dlq_msg.body["error"], "bad json")

        timeline = SagaTimelineResponse(
            saga_id="SAGA-1",
            order_id="ORD-1",
            status=SagaStatus.COMPLETED,
            current_step="SAGA_COMPLETED",
            events=[StepAuditEntry(step_name="SAGA", event="COMPLETED")],
        )
        self.assertEqual(len(timeline.events), 1)
