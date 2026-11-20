import json
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from app.models.schemas import OrderPayload
from app.services.ai_mapper import AISchemaMapper


class TestAISchemaMapper(unittest.IsolatedAsyncioTestCase):
    def test_clean_llm_json_response_strips_markdown(self):
        mapper = AISchemaMapper(api_key="test-key")
        raw = (
            "```json\n"
            '{"customer_id": "C-10", "customer_email": "c10@corp.com", '
            '"total_amount": 50.0, "items": [{"item_id": "I-1", "name": "Bolt", "quantity": 5, "unit_price": 10.0}]}'
            "\n```"
        )
        parsed = mapper._clean_llm_json_response(raw)
        self.assertEqual(parsed["customer_id"], "C-10")
        self.assertEqual(len(parsed["items"]), 1)

    async def test_heuristic_fallback_when_api_key_missing(self):
        mapper = AISchemaMapper(api_key="")
        legacy_payload = {
            "client_id": "LEGACY-88",
            "email": "ops@partner.org",
            "curr": "eur",
            "products": [
                {"sku": "SKU-9", "title": "Valve", "qty": 4, "price": 25.0}
            ],
        }
        order = await mapper.map_legacy_payload_to_order(legacy_payload)
        self.assertIsInstance(order, OrderPayload)
        self.assertEqual(order.customer_id, "LEGACY-88")
        self.assertEqual(order.customer_email, "ops@partner.org")
        self.assertEqual(order.currency, "EUR")
        self.assertEqual(order.total_amount, 100.0)
        self.assertEqual(order.items[0].item_id, "SKU-9")

    async def test_llama3_api_mapping_success(self):
        mapper = AISchemaMapper(api_key="mock-api-key")
        mock_response_data = {
            "choices": [
                {
                    "message": {
                        "content": json.dumps({
                            "order_id": "ORD-AI-001",
                            "customer_id": "ENT-500",
                            "customer_email": "buyer@acme.com",
                            "currency": "USD",
                            "total_amount": 300.0,
                            "items": [
                                {"item_id": "PART-X", "name": "Pump", "quantity": 2, "unit_price": 150.0}
                            ],
                        })
                    }
                }
            ]
        }
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = mock_response_data
        mock_resp.raise_for_status = MagicMock()

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=mock_resp):
            order = await mapper.map_legacy_payload_to_order({"raw_id": "X"})

        self.assertEqual(order.order_id, "ORD-AI-001")
        self.assertEqual(order.customer_id, "ENT-500")
        self.assertEqual(order.total_amount, 300.0)

    async def test_llama3_api_error_falls_back_to_heuristic(self):
        mapper = AISchemaMapper(api_key="mock-api-key")

        with patch("httpx.AsyncClient.post", new_callable=AsyncMock, side_effect=RuntimeError("Timeout")):
            order = await mapper.map_legacy_payload_to_order({
                "client_id": "FALLBACK-1",
                "email": "fb@corp.com",
                "total": 75.0,
            })

        self.assertEqual(order.customer_id, "FALLBACK-1")
        self.assertEqual(order.total_amount, 75.0)

    async def test_batch_legacy_mapping(self):
        mapper = AISchemaMapper(api_key="")
        orders = await mapper.map_batch_legacy_payloads([
            {"client_id": "B-1", "email": "b1@corp.com", "total": 10.0},
            {"client_id": "B-2", "email": "b2@corp.com", "total": 20.0},
        ])
        self.assertEqual(len(orders), 2)
        self.assertEqual(orders[0].customer_id, "B-1")
        self.assertEqual(orders[1].customer_id, "B-2")

