import json
import unittest
from unittest.mock import AsyncMock, MagicMock

from app.core.rabbitmq import RabbitMQManager


class TestRabbitMQDLQ(unittest.IsolatedAsyncioTestCase):
    def _make_mock_message(self, body: bytes, correlation_id: str = "SAGA-1", message_id: str = "MSG-1"):
        msg = MagicMock()
        msg.body = body
        msg.content_type = "application/json"
        msg.message_id = message_id
        msg.correlation_id = correlation_id
        msg.redelivered = False
        msg.headers = {"producer": "test"}
        msg.ack = AsyncMock()
        msg.nack = AsyncMock()
        return msg

    async def test_peek_dlq_returns_messages_and_requeues_them(self):
        manager = RabbitMQManager()
        manager.channel = MagicMock()
        manager.channel.is_closed = False

        msg1 = self._make_mock_message(json.dumps({"order_id": "ORD-1"}).encode("utf-8"), "SAGA-1", "M-1")
        msg2 = self._make_mock_message(b"not-valid-json", "SAGA-2", "M-2")

        dlq_mock = MagicMock()
        dlq_mock.get = AsyncMock(side_effect=[msg1, msg2, None])
        manager.channel.get_queue = AsyncMock(return_value=dlq_mock)

        results = await manager.peek_dlq(limit=5)

        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["body"], {"order_id": "ORD-1"})
        self.assertEqual(results[1]["body"], "not-valid-json")
        msg1.nack.assert_awaited_once_with(requeue=True)
        msg2.nack.assert_awaited_once_with(requeue=True)

    async def test_replay_dlq_republishes_and_acks_messages(self):
        manager = RabbitMQManager()
        manager.channel = MagicMock()
        manager.channel.is_closed = False
        manager.workflow_exchange = MagicMock()
        manager.workflow_exchange.publish = AsyncMock()

        msg1 = self._make_mock_message(json.dumps({"order_id": "ORD-9"}).encode("utf-8"), "SAGA-9", "M-9")
        dlq_mock = MagicMock()
        dlq_mock.get = AsyncMock(side_effect=[msg1, None])
        manager.channel.get_queue = AsyncMock(return_value=dlq_mock)

        result = await manager.replay_dlq(limit=5)

        self.assertEqual(result["replayed_count"], 1)
        self.assertEqual(result["failed_count"], 0)
        self.assertEqual(result["replayed_correlation_ids"], ["SAGA-9"])
        manager.workflow_exchange.publish.assert_awaited_once()
        msg1.ack.assert_awaited_once()

    async def test_purge_dlq_returns_purged_count(self):
        manager = RabbitMQManager()
        manager.channel = MagicMock()
        manager.channel.is_closed = False

        purge_res = MagicMock()
        purge_res.message_count = 4
        dlq_mock = MagicMock()
        dlq_mock.purge = AsyncMock(return_value=purge_res)
        manager.channel.get_queue = AsyncMock(return_value=dlq_mock)

        result = await manager.purge_dlq()
        self.assertEqual(result["purged_count"], 4)

