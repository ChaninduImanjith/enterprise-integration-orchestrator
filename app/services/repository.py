import asyncio
import json
import logging
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Dict, Iterator, List, Optional

from app.core.config import settings
from app.models.schemas import SagaContext

logger = logging.getLogger(__name__)

class SagaRepository:
    """
    Asynchronous persistent repository for Saga state machine contexts.
    Utilizes SQLite with WAL (Write-Ahead Logging) for durability and safe concurrency.
    """

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or settings.DATABASE_PATH
        self._init_lock = asyncio.Lock()
        self._initialized = False

    def _get_connection(self) -> sqlite3.Connection:
        """Creates a configured connection with row dictionary access."""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        return conn

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        """Context manager that ensures SQLite connections are always closed."""
        conn = self._get_connection()
        try:
            yield conn
        finally:
            conn.close()

    def _sync_init_db(self) -> None:
        """Synchronously initializes schema and performance indexes."""
        with self._get_connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS saga_instances (
                    saga_id TEXT PRIMARY KEY,
                    order_id TEXT NOT NULL,
                    customer_id TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL,
                    current_step TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    error_message TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
            """)
            cursor = conn.execute("PRAGMA table_info(saga_instances);")
            columns = {row["name"] for row in cursor.fetchall()}
            if "customer_id" not in columns:
                conn.execute("ALTER TABLE saga_instances ADD COLUMN customer_id TEXT NOT NULL DEFAULT '';")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_saga_order_id ON saga_instances(order_id);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_saga_customer_id ON saga_instances(customer_id);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_saga_status ON saga_instances(status);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_saga_created_at ON saga_instances(created_at);")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS idempotency_records (
                    idempotency_key TEXT PRIMARY KEY,
                    saga_id TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
            """)
            conn.commit()
        logger.info(f"Saga repository initialized successfully at {self.db_path}")

    async def init_db(self) -> None:
        """Asynchronously initializes database schema."""
        async with self._init_lock:
            if not self._initialized:
                await asyncio.to_thread(self._sync_init_db)
                self._initialized = True

    def _sync_save_saga(self, context: SagaContext) -> None:
        """Synchronously upserts a SagaContext record."""
        payload_json = json.dumps(context.model_dump(mode="json"))
        now_iso = datetime.now(timezone.utc).isoformat()

        with self._get_connection() as conn:
            conn.execute("""
                INSERT INTO saga_instances (
                    saga_id, order_id, customer_id, status, current_step, payload, error_message, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(saga_id) DO UPDATE SET
                    customer_id = excluded.customer_id,
                    status = excluded.status,
                    current_step = excluded.current_step,
                    payload = excluded.payload,
                    error_message = excluded.error_message,
                    updated_at = excluded.updated_at;
            """, (
                context.saga_id,
                context.order.order_id,
                context.order.customer_id,
                context.status.value,
                context.current_step,
                payload_json,
                context.error_message,
                context.created_at.isoformat(),
                now_iso
            ))
            conn.commit()

    async def save_saga(self, context: SagaContext) -> None:
        """Asynchronously persists or updates a saga context."""
        await asyncio.to_thread(self._sync_save_saga, context)

    def _sync_get_saga(self, saga_id: str) -> Optional[SagaContext]:
        """Synchronously retrieves a saga context by saga_id."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT payload FROM saga_instances WHERE saga_id = ?", (saga_id,))
            row = cursor.fetchone()
            if not row:
                return None
            return SagaContext.model_validate_json(row["payload"])

    async def get_saga(self, saga_id: str) -> Optional[SagaContext]:
        """Asynchronously retrieves a saga context by saga_id."""
        return await asyncio.to_thread(self._sync_get_saga, saga_id)

    def _sync_list_sagas(
        self,
        status: Optional[str] = None,
        order_id: Optional[str] = None,
        customer_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[SagaContext]:
        """Synchronously retrieves paginated sagas with optional filters."""
        query = "SELECT payload FROM saga_instances"
        clauses: List[str] = []
        params: List[object] = []

        if status:
            clauses.append("status = ?")
            params.append(status.upper())
        if order_id:
            clauses.append("order_id = ?")
            params.append(order_id)
        if customer_id:
            clauses.append("customer_id = ?")
            params.append(customer_id)

        if clauses:
            query += " WHERE " + " AND ".join(clauses)

        query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            rows = cursor.fetchall()
            return [SagaContext.model_validate_json(row["payload"]) for row in rows]

    async def list_sagas(
        self,
        status: Optional[str] = None,
        order_id: Optional[str] = None,
        customer_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[SagaContext]:
        """Asynchronously retrieves paginated saga instances."""
        return await asyncio.to_thread(
            self._sync_list_sagas,
            status,
            order_id,
            customer_id,
            limit,
            offset,
        )

    def _sync_save_idempotency_key(self, idempotency_key: str, saga_id: str) -> None:
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO idempotency_records (idempotency_key, saga_id, created_at)
                VALUES (?, ?, ?);
                """,
                (idempotency_key, saga_id, now_iso),
            )
            conn.commit()

    async def save_idempotency_key(self, idempotency_key: str, saga_id: str) -> None:
        """Persists an idempotency key mapping to a saga_id."""
        await asyncio.to_thread(self._sync_save_idempotency_key, idempotency_key, saga_id)

    def _sync_get_saga_by_idempotency_key(self, idempotency_key: str) -> Optional[SagaContext]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT s.payload
                FROM idempotency_records i
                JOIN saga_instances s ON i.saga_id = s.saga_id
                WHERE i.idempotency_key = ?
                """,
                (idempotency_key,),
            )
            row = cursor.fetchone()
            if not row:
                return None
            return SagaContext.model_validate_json(row["payload"])

    async def get_saga_by_idempotency_key(self, idempotency_key: str) -> Optional[SagaContext]:
        """Retrieves an existing SagaContext if the idempotency key was already processed."""
        return await asyncio.to_thread(self._sync_get_saga_by_idempotency_key, idempotency_key)

    def _sync_get_saga_stats(self) -> Dict[str, object]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT status, COUNT(*) AS cnt FROM saga_instances GROUP BY status")
            rows = cursor.fetchall()
            by_status = {row["status"]: int(row["cnt"]) for row in rows}
            total = sum(by_status.values())
            completed = by_status.get("COMPLETED", 0)
            completion_rate = round((completed / total) * 100.0, 2) if total > 0 else 0.0
            return {
                "total_sagas": total,
                "by_status": by_status,
                "completion_rate": completion_rate,
            }

    async def get_saga_stats(self) -> Dict[str, object]:
        """Returns aggregate saga execution counts and completion rate."""
        return await asyncio.to_thread(self._sync_get_saga_stats)

    def _sync_cleanup_old_records(self, retention_days: int) -> Dict[str, int]:
        cutoff = (datetime.now(timezone.utc) - timedelta(days=retention_days)).isoformat()
        with self._get_connection() as conn:
            cur_sagas = conn.execute(
                "DELETE FROM saga_instances WHERE updated_at < ?",
                (cutoff,),
            )
            cur_idem = conn.execute(
                "DELETE FROM idempotency_records WHERE created_at < ?",
                (cutoff,),
            )
            conn.commit()
            return {
                "retention_days": retention_days,
                "deleted_sagas": cur_sagas.rowcount,
                "deleted_idempotency_keys": cur_idem.rowcount,
            }

    async def cleanup_old_records(self, retention_days: int = 30) -> Dict[str, int]:
        """Removes saga instances and idempotency keys older than retention_days."""
        return await asyncio.to_thread(self._sync_cleanup_old_records, retention_days)

saga_repository = SagaRepository()

