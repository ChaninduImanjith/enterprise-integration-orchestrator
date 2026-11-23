import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.models.schemas import OrderItem, OrderPayload, SagaContext, SagaStatus
from app.services.repository import SagaRepository


class TestAPI(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.temp_dir.name) / "test_api.db")
        self.test_repo = SagaRepository(db_path=self.db_path)
        self.test_repo._sync_init_db()
        self.client = TestClient(app)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_health_endpoint(self):
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertIn("status", body)
        self.assertIn("rabbitmq", body)

    def test_metrics_endpoint(self):
        res = self.client.get("/metrics")
        self.assertEqual(res.status_code, 200)
        self.assertIn("saga_executions_total", res.text)

    def test_order_webhook_accepts_valid_payload(self):
        payload = {
            "order_id": "ORD-API-001",
            "customer_id": "CUST-API",
            "customer_email": "api@corp.com",
            "currency": "USD",
            "total_amount": 200.0,
            "items": [
                {"item_id": "SKU-1", "name": "Widget", "quantity": 2, "unit_price": 100.0}
            ],
        }
        mock_channel = MagicMock()
        mock_channel.is_closed = False

        with patch("app.api.webhooks.saga_repository", self.test_repo), \
             patch("app.api.webhooks.rabbitmq_client.channel", mock_channel), \
             patch("app.api.webhooks.rabbitmq_client.publish", new_callable=AsyncMock) as mock_pub:
            res = self.client.post("/api/v1/webhooks/order", json=payload)

        self.assertEqual(res.status_code, 202)
        data = res.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["order_id"], "ORD-API-001")
        mock_pub.assert_awaited_once()

    def test_legacy_order_webhook_maps_and_queues(self):
        mock_channel = MagicMock()
        mock_channel.is_closed = False

        with patch("app.api.webhooks.saga_repository", self.test_repo), \
             patch("app.api.webhooks.rabbitmq_client.channel", mock_channel), \
             patch("app.api.webhooks.rabbitmq_client.publish", new_callable=AsyncMock):
            res = self.client.post(
                "/api/v1/webhooks/legacy-order",
                json={"client_id": "CRM-42", "email": "crm@corp.com", "total": 150.0},
            )

        self.assertEqual(res.status_code, 202)
        self.assertTrue(res.json()["success"])

    def test_saga_query_endpoints(self):
        order = OrderPayload(
            order_id="ORD-QUERY-1",
            customer_id="CUST-Q",
            customer_email="q@corp.com",
            total_amount=99.0,
            items=[OrderItem(item_id="I-1", name="Item", quantity=1, unit_price=99.0)],
        )
        ctx = SagaContext(order=order, status=SagaStatus.COMPLETED, current_step="SAGA_COMPLETED")
        self.test_repo._sync_save_saga(ctx)

        with patch("app.api.sagas.saga_repository", self.test_repo):
            list_res = self.client.get("/api/v1/sagas?status=COMPLETED")
            self.assertEqual(list_res.status_code, 200)
            self.assertEqual(len(list_res.json()), 1)

            get_res = self.client.get(f"/api/v1/sagas/{ctx.saga_id}")
            self.assertEqual(get_res.status_code, 200)
            self.assertEqual(get_res.json()["saga_id"], ctx.saga_id)

            not_found_res = self.client.get("/api/v1/sagas/SAGA-DOES-NOT-EXIST")
            self.assertEqual(not_found_res.status_code, 404)

    def test_dlq_admin_inspect_and_replay_endpoints(self):
        mock_channel = MagicMock()
        mock_channel.is_closed = False

        peeked = [
            {
                "message_id": "M-100",
                "correlation_id": "SAGA-DEAD-1",
                "redelivered": False,
                "headers": {"producer": "test"},
                "body": {"raw": "poison-pill"},
            }
        ]
        replay_result = {
            "queue_name": "saga.dlx.queue",
            "replayed_count": 1,
            "failed_count": 0,
            "replayed_correlation_ids": ["SAGA-DEAD-1"],
        }

        with patch("app.api.admin.rabbitmq_client.channel", mock_channel), \
             patch("app.api.admin.rabbitmq_client.peek_dlq", new_callable=AsyncMock, return_value=peeked), \
             patch("app.api.admin.rabbitmq_client.replay_dlq", new_callable=AsyncMock, return_value=replay_result):
            inspect_res = self.client.get("/api/v1/admin/dlq?limit=5")
            self.assertEqual(inspect_res.status_code, 200)
            self.assertEqual(inspect_res.json()["inspected_count"], 1)
            self.assertEqual(inspect_res.json()["messages"][0]["correlation_id"], "SAGA-DEAD-1")

            replay_res = self.client.post("/api/v1/admin/dlq/replay?limit=5")
            self.assertEqual(replay_res.status_code, 200)
            self.assertEqual(replay_res.json()["replayed_count"], 1)
            self.assertEqual(replay_res.json()["replayed_correlation_ids"], ["SAGA-DEAD-1"])

    def test_legacy_batch_webhook_and_dlq_purge(self):
        mock_channel = MagicMock()
        mock_channel.is_closed = False

        with patch("app.api.webhooks.saga_repository", self.test_repo), \
             patch("app.api.webhooks.rabbitmq_client.channel", mock_channel), \
             patch("app.api.webhooks.rabbitmq_client.publish", new_callable=AsyncMock):
            batch_res = self.client.post(
                "/api/v1/webhooks/legacy-batch",
                json=[
                    {"client_id": "BATCH-1", "email": "b1@corp.com", "total": 25.0},
                    {"client_id": "BATCH-2", "email": "b2@corp.com", "total": 35.0},
                ],
            )
        self.assertEqual(batch_res.status_code, 202)
        self.assertEqual(batch_res.json()["accepted_count"], 2)
        self.assertEqual(batch_res.json()["failed_count"], 0)

        with patch("app.api.admin.rabbitmq_client.channel", mock_channel), \
             patch(
                 "app.api.admin.rabbitmq_client.purge_dlq",
                 new_callable=AsyncMock,
                 return_value={"queue_name": "saga.dlx.queue", "purged_count": 3},
             ):
            purge_res = self.client.delete("/api/v1/admin/dlq")
        self.assertEqual(purge_res.status_code, 200)
        self.assertEqual(purge_res.json()["purged_count"], 3)

    def test_maintenance_cleanup_endpoint(self):
        with patch("app.api.admin.saga_repository", self.test_repo):
            res = self.client.post("/api/v1/admin/maintenance/cleanup?retention_days=30")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["retention_days"], 30)

