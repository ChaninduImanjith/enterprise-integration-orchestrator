import tempfile
import unittest
import warnings
from pathlib import Path

from app.models.schemas import OrderItem, OrderPayload, SagaContext, SagaStatus
from app.services.repository import SagaRepository


class TestSagaRepository(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.temp_dir.name) / "test_repo.db")
        self.repo = SagaRepository(db_path=self.db_path)
        await self.repo.init_db()

    async def asyncTearDown(self):
        self.temp_dir.cleanup()

    def _build_context(self, order_id: str, status: SagaStatus) -> SagaContext:
        order = OrderPayload(
            order_id=order_id,
            customer_id="CUST-REPO",
            customer_email="repo@corp.com",
            total_amount=100.0,
            items=[OrderItem(item_id="ITEM-1", name="Part", quantity=1, unit_price=100.0)],
        )
        return SagaContext(order=order, status=status, current_step="INIT")

    async def test_save_and_get_saga(self):
        ctx = self._build_context("ORD-1", SagaStatus.STARTED)
        await self.repo.save_saga(ctx)

        fetched = await self.repo.get_saga(ctx.saga_id)
        self.assertIsNotNone(fetched)
        self.assertEqual(fetched.saga_id, ctx.saga_id)
        self.assertEqual(fetched.order.order_id, "ORD-1")

    async def test_upsert_updates_existing_saga(self):
        ctx = self._build_context("ORD-2", SagaStatus.STARTED)
        await self.repo.save_saga(ctx)

        ctx.status = SagaStatus.COMPLETED
        ctx.current_step = "SAGA_COMPLETED"
        await self.repo.save_saga(ctx)

        fetched = await self.repo.get_saga(ctx.saga_id)
        self.assertEqual(fetched.status, SagaStatus.COMPLETED)
        self.assertEqual(fetched.current_step, "SAGA_COMPLETED")

    async def test_list_sagas_and_status_filter(self):
        await self.repo.save_saga(self._build_context("ORD-A", SagaStatus.COMPLETED))
        await self.repo.save_saga(self._build_context("ORD-B", SagaStatus.COMPENSATED))

        all_sagas = await self.repo.list_sagas()
        self.assertEqual(len(all_sagas), 2)

        completed = await self.repo.list_sagas(status="COMPLETED")
        self.assertEqual(len(completed), 1)
        self.assertEqual(completed[0].order.order_id, "ORD-A")

        by_order = await self.repo.list_sagas(order_id="ORD-B")
        self.assertEqual(len(by_order), 1)
        self.assertEqual(by_order[0].status, SagaStatus.COMPENSATED)

        by_customer = await self.repo.list_sagas(customer_id="CUST-REPO")
        self.assertEqual(len(by_customer), 2)

    async def test_cleanup_old_records_removes_expired_entries(self):
        ctx = self._build_context("ORD-OLD", SagaStatus.COMPLETED)
        await self.repo.save_saga(ctx)
        await self.repo.save_idempotency_key("old-key", ctx.saga_id)

        # retention_days=0 deletes records older than 'now'
        res = await self.repo.cleanup_old_records(retention_days=0)
        self.assertEqual(res["deleted_sagas"], 1)
        self.assertEqual(res["deleted_idempotency_keys"], 1)

    async def test_no_unclosed_database_resource_warnings(self):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", ResourceWarning)
            ctx = self._build_context("ORD-WARN", SagaStatus.STARTED)
            await self.repo.save_saga(ctx)
            await self.repo.get_saga(ctx.saga_id)
            await self.repo.get_saga_stats()
        resource_warnings = [w for w in caught if issubclass(w.category, ResourceWarning)]
        self.assertEqual(len(resource_warnings), 0)

