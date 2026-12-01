import unittest

from fastapi.testclient import TestClient

from app.main import app


class TestCorrelationMiddleware(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_generates_correlation_id_when_missing(self):
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        self.assertIn("X-Correlation-ID", res.headers)
        self.assertTrue(len(res.headers["X-Correlation-ID"]) > 0)

    def test_preserves_incoming_correlation_id(self):
        custom_id = "corr-trace-98765"
        res = self.client.get("/health", headers={"X-Correlation-ID": custom_id})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.headers.get("X-Correlation-ID"), custom_id)

