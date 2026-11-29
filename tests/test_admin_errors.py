import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.main import app


class TestAdminErrorHandling(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_dlq_endpoints_return_503_when_broker_unavailable(self):
        closed_channel = MagicMock()
        closed_channel.is_closed = True

        with patch("app.api.admin.rabbitmq_client.channel", closed_channel):
            inspect_res = self.client.get("/api/v1/admin/dlq")
            replay_res = self.client.post("/api/v1/admin/dlq/replay")
            purge_res = self.client.delete("/api/v1/admin/dlq")

        self.assertEqual(inspect_res.status_code, 503)
        self.assertEqual(replay_res.status_code, 503)
        self.assertEqual(purge_res.status_code, 503)
