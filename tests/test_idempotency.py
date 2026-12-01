import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.services.repository import SagaRepository


class TestWebhookIdempotency(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.temp_dir.name) / "test_idempotency.db")
        self.repo = SagaRepository(db_path=self.db_path)
        self.repo._sync_init_db()
        self.client = TestClient(app)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_duplicate_idempotency_key_returns_existing_saga(self):
        payload = {
            "order_id": "ORD-IDEM-1",
            "customer_id": "CUST-IDEM",
            "customer_email": "idem@corp.com",
            "currency": "USD",
            "total_amount": 120.0,
            "items": [{"item_id": "SKU-1", "name": "Module", "quantity": 1, "unit_price": 120.0}],
        }
        mock_channel = MagicMock()
        mock_channel.is_closed = False

        with patch("app.api.webhooks.saga_repository", self.repo), \
             patch("app.api.webhooks.rabbitmq_client.channel", mock_channel), \
             patch("app.api.webhooks.rabbitmq_client.publish", new_callable=AsyncMock) as mock_pub:
            first_res = self.client.post(
                "/api/v1/webhooks/order",
                json=payload,
                headers={"Idempotency-Key": "idem-key-123"},
            )
            second_res = self.client.post(
                "/api/v1/webhooks/order",
                json=payload,
                headers={"Idempotency-Key": "idem-key-123"},
            )

        self.assertEqual(first_res.status_code, 202)
        self.assertFalse(first_res.json()["deduplicated"])

        self.assertEqual(second_res.status_code, 202)
        self.assertTrue(second_res.json()["deduplicated"])
        self.assertEqual(first_res.json()["saga_id"], second_res.json()["saga_id"])
        mock_pub.assert_awaited_once()

