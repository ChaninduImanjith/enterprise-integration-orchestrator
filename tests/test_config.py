import unittest

from app.core.config import Settings


class TestConfig(unittest.TestCase):
    def test_default_settings_values(self):
        cfg = Settings()
        self.assertEqual(cfg.PROJECT_NAME, "Enterprise Integration Orchestrator")
        self.assertGreaterEqual(cfg.RETRY_COUNT, 1)
        self.assertGreaterEqual(cfg.CIRCUIT_BREAKER_FAILURE_THRESHOLD, 1)
        self.assertEqual(cfg.CORRELATION_HEADER, "X-Correlation-ID")
