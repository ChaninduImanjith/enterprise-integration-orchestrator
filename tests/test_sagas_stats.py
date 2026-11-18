import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from app.models.schemas import OrderItem, OrderPayload, SagaContext, SagaStatus, StepAuditEntry
from app.services.repository import SagaRepository


class TestSagaStatsAndTimeline(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.temp_dir.name) / "test_stats.db")
        self.repo = SagaRepository(db_path=self.db_path)
        self.repo._sync_init_db()
        self.client = TestClient(app)

    def tearDown(self):
        self.temp_dir.cleanup()

    def _create_saga(self, order_id: str, status: SagaStatus) -> SagaContext:
        order = OrderPayload(
            order_id=order_id,
            customer_id="CUST-STAT",
            customer_email="stat@corp.com",
            total_amount=50.0,
            items=[OrderItem(item_id="I-1", name="Part", quantity=1, unit_price=50.0)],
        )
        ctx = SagaContext(
            order=order,
            status=status,
            current_step="SAGA_COMPLETED" if status == SagaStatus.COMPLETED else "PAYMENT_FAILED",
            execution_history=[StepAuditEntry(step_name="INVENTORY", event="RESERVED", detail="RES-1")],
        )
        self.repo._sync_save_saga(ctx)
        return ctx

    def test_saga_stats_and_timeline_endpoints(self):
        c1 = self._create_saga("ORD-S1", SagaStatus.COMPLETED)
        self._create_saga("ORD-S2", SagaStatus.COMPENSATED)

        with patch("app.api.sagas.saga_repository", self.repo):
            stats_res = self.client.get("/api/v1/sagas/stats")
            self.assertEqual(stats_res.status_code, 200)
            stats = stats_res.json()
            self.assertEqual(stats["total_sagas"], 2)
            self.assertEqual(stats["by_status"]["COMPLETED"], 1)
            self.assertEqual(stats["by_status"]["COMPENSATED"], 1)
            self.assertEqual(stats["completion_rate"], 50.0)

            tl_res = self.client.get(f"/api/v1/sagas/{c1.saga_id}/timeline")
            self.assertEqual(tl_res.status_code, 200)
            self.assertEqual(len(tl_res.json()["events"]), 1)
            self.assertEqual(tl_res.json()["events"][0]["step_name"], "INVENTORY")

    def test_empty_stats_and_missing_timeline_return_defaults(self):
        with patch("app.api.sagas.saga_repository", self.repo):
            stats_res = self.client.get("/api/v1/sagas/stats")
            self.assertEqual(stats_res.status_code, 200)
            self.assertEqual(stats_res.json()["total_sagas"], 0)
            self.assertEqual(stats_res.json()["completion_rate"], 0.0)

            tl_res = self.client.get("/api/v1/sagas/SAGA-MISSING/timeline")
            self.assertEqual(tl_res.status_code, 404)

    def test_list_sagas_filters_by_order_and_customer(self):
        self._create_saga("ORD-FILTER-1", SagaStatus.COMPLETED)
        self._create_saga("ORD-FILTER-2", SagaStatus.COMPENSATED)

        with patch("app.api.sagas.saga_repository", self.repo):
            by_order = self.client.get("/api/v1/sagas?order_id=ORD-FILTER-1")
            self.assertEqual(by_order.status_code, 200)
            self.assertEqual(len(by_order.json()), 1)
            self.assertEqual(by_order.json()[0]["order"]["order_id"], "ORD-FILTER-1")

            by_cust = self.client.get("/api/v1/sagas?customer_id=CUST-STAT")
            self.assertEqual(by_cust.status_code, 200)
            self.assertEqual(len(by_cust.json()), 2)
