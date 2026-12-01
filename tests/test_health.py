import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

from app.main import app


class TestHealthAndErrorHandlers(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_liveness_probe(self):
        res = self.client.get("/health/live")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "alive")

    def test_readiness_probe_returns_503_when_broker_down(self):
        with patch("app.main.saga_repository.get_saga_stats", new_callable=AsyncMock, return_value={}):
            res = self.client.get("/health/ready")
        self.assertEqual(res.status_code, 503)
        self.assertEqual(res.json()["status"], "not_ready")

    def test_readiness_probe_returns_200_when_healthy(self):
        mock_conn = MagicMock()
        mock_conn.is_closed = False
        mock_chan = MagicMock()
        mock_chan.is_closed = False

        with patch("app.main.rabbitmq_client.connection", mock_conn), \
             patch("app.main.rabbitmq_client.channel", mock_chan), \
             patch("app.main.saga_repository.get_saga_stats", new_callable=AsyncMock, return_value={}):
            res = self.client.get("/health/ready")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "ready")

    def test_validation_error_returns_structured_error_response(self):
        res = self.client.post("/api/v1/webhooks/order", json={"invalid": "payload"})
        self.assertEqual(res.status_code, 422)
        body = res.json()
        self.assertEqual(body["error"], "ValidationError")
        self.assertIn("correlation_id", body)

