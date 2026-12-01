import time
import unittest
from unittest.mock import AsyncMock, patch

from app.core.circuit_breaker import AsyncCircuitBreaker, CircuitState
from app.services.ai_mapper import AISchemaMapper


class TestCircuitBreaker(unittest.IsolatedAsyncioTestCase):
    def test_circuit_breaker_trips_and_recovers(self):
        cb = AsyncCircuitBreaker(service_name="test_svc", failure_threshold=2, recovery_timeout=0.05)
        self.assertEqual(cb.state, CircuitState.CLOSED)
        self.assertTrue(cb.allow_request())

        cb.record_failure()
        self.assertEqual(cb.state, CircuitState.CLOSED)

        cb.record_failure()
        self.assertEqual(cb.state, CircuitState.OPEN)
        self.assertFalse(cb.allow_request())

        time.sleep(0.06)
        self.assertTrue(cb.allow_request())
        self.assertEqual(cb.state, CircuitState.HALF_OPEN)

        cb.record_success()
        self.assertEqual(cb.state, CircuitState.CLOSED)
        self.assertEqual(cb.failure_count, 0)

    async def test_ai_mapper_skips_http_when_circuit_open(self):
        mapper = AISchemaMapper(api_key="test-key")
        mapper.circuit_breaker.failure_threshold = 2

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock, side_effect=RuntimeError("Down")) as mock_post:
            await mapper.map_legacy_payload_to_order({"client_id": "C1", "email": "a@b.com", "total": 10.0})
            await mapper.map_legacy_payload_to_order({"client_id": "C2", "email": "a@b.com", "total": 10.0})
            self.assertEqual(mapper.circuit_breaker.state, CircuitState.OPEN)

            # Third call should bypass httpx completely
            order = await mapper.map_legacy_payload_to_order({"client_id": "C3", "email": "a@b.com", "total": 10.0})
            self.assertEqual(order.customer_id, "C3")
            self.assertEqual(mock_post.await_count, 2)

