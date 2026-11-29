import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.main import app


class TestWebhookErrorHandling(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.valid_order = {
            "order_id": "ORD-ERR-1",
            "customer_id": "CUST-ERR",
            "customer_email": "err@corp.com",
            "currency": "USD",
            "total_amount": 50.0,
            "items": [{"item_id": "I-1", "name": "Item", "quantity": 1, "unit_price": 50.0}],
        }

    def test_order_webhook_returns_503_when_broker_unavailable(self):
        closed_channel = MagicMock()
        closed_channel.is_closed = True

        with patch("app.api.webhooks.rabbitmq_client.channel", closed_channel), \
             patch("app.api.webhooks.saga_repository.save_saga"):
            res = self.client.post("/api/v1/webhooks/order", json=self.valid_order)

        self.assertEqual(res.status_code, 503)

    def test_legacy_batch_records_failure_when_broker_unavailable(self):
        closed_channel = MagicMock()
        closed_channel.is_closed = True

        with patch("app.api.webhooks.rabbitmq_client.channel", closed_channel), \
             patch("app.api.webhooks.saga_repository.save_saga"):
            res = self.client.post(
                "/api/v1/webhooks/legacy-batch",
                json=[{"client_id": "C-1", "email": "c1@corp.com", "total": 25.0}],
            )

        self.assertEqual(res.status_code, 202)
        self.assertFalse(res.json()["success"])
        self.assertEqual(res.json()["failed_count"], 1)

    def test_legacy_webhook_returns_503_when_broker_unavailable(self):
        closed_channel = MagicMock()
        closed_channel.is_closed = True

        with patch("app.api.webhooks.rabbitmq_client.channel", closed_channel), \
             patch("app.api.webhooks.saga_repository.save_saga"):
            res = self.client.post(
                "/api/v1/webhooks/legacy-order",
                json={"client_id": "C-1", "email": "c1@corp.com", "total": 25.0},
            )

        self.assertEqual(res.status_code, 503)

    def test_legacy_batch_records_failure_when_broker_unavailable(self):
        closed_channel = MagicMock()
        closed_channel.is_closed = True

        with patch("app.api.webhooks.rabbitmq_client.channel", closed_channel), \
             patch("app.api.webhooks.saga_repository.save_saga"):
            res = self.client.post(
                "/api/v1/webhooks/legacy-batch",
                json=[{"client_id": "C-1", "email": "c1@corp.com", "total": 25.0}],
            )

        self.assertEqual(res.status_code, 202)
        self.assertFalse(res.json()["success"])
        self.assertEqual(res.json()["failed_count"], 1)
