import unittest
from unittest.mock import AsyncMock, patch

from app.core.retry import retry_async


class TestRetryAsync(unittest.IsolatedAsyncioTestCase):
    async def test_retry_succeeds_after_transient_failure(self):
        attempts = {"count": 0}

        async def flaky_op():
            attempts["count"] += 1
            if attempts["count"] < 3:
                raise RuntimeError("Transient glitch")
            return "ok"

        with patch("app.core.retry.asyncio.sleep", new_callable=AsyncMock):
            result = await retry_async(flaky_op, step_name="test_step", max_retries=2, base_delay=0.01)

        self.assertEqual(result, "ok")
        self.assertEqual(attempts["count"], 3)

    async def test_retry_raises_when_max_retries_exhausted(self):
        async def always_fails():
            raise ValueError("Permanent error")

        with patch("app.core.retry.asyncio.sleep", new_callable=AsyncMock):
            with self.assertRaises(ValueError):
                await retry_async(always_fails, step_name="test_step", max_retries=1, base_delay=0.01)

