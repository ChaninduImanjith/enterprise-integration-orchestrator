import json
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

from app.core.security import compute_hmac_signature
from app.main import app


class TestWebhookSecurity(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.payload = {
            "order_id": "ORD-SEC-1",
            "customer_id": "CUST-SEC",
            "customer_email": "sec@corp.com",
            "currency": "USD",
            "total_amount": 100.0,
            "items": [{"item_id": "SKU-1", "name": "Sensor", "quantity": 1, "unit_price": 100.0}],
        }

    def test_rejects_missing_signature_when_secret_configured(self):
        with patch("app.core.security.settings.WEBHOOK_SECRET", "super-secret"):
            res = self.client.post("/api/v1/webhooks/order", json=self.payload)
        self.assertEqual(res.status_code, 401)

    def test_rejects_invalid_signature_when_secret_configured(self):
        with patch("app.core.security.settings.WEBHOOK_SECRET", "super-secret"):
            res = self.client.post(
                "/api/v1/webhooks/order",
                json=self.payload,
                headers={"X-Webhook-Signature": "deadbeef"},
            )
        self.assertEqual(res.status_code, 401)

    def test_accepts_valid_hmac_signature(self):
        raw_bytes = json.dumps(self.payload).encode("utf-8")
        sig = compute_hmac_signature(raw_bytes, "super-secret")
        mock_channel = MagicMock()
        mock_channel.is_closed = False

        with patch("app.core.security.settings.WEBHOOK_SECRET", "super-secret"), \
             patch("app.api.webhooks.rabbitmq_client.channel", mock_channel), \
             patch("app.api.webhooks.rabbitmq_client.publish", new_callable=AsyncMock), \
             patch("app.api.webhooks.saga_repository.save_saga", new_callable=AsyncMock):
            res = self.client.post(
                "/api/v1/webhooks/order",
                content=raw_bytes,
                headers={"Content-Type": "application/json", "X-Webhook-Signature": f"sha256={sig}"},
            )
        self.assertEqual(res.status_code, 202)

