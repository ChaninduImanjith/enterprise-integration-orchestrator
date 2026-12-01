# System Architecture

The **Enterprise Integration Orchestrator** is an event-driven microservice built on FastAPI, RabbitMQ (`aio-pika`), Meta Llama 3, and an asynchronous SQLite state store.

## Core Components

1. **API Ingestion & Security Layer (`app/api/webhooks.py`, `app/core/security.py`, `app/core/middleware.py`)**
   - Propagates `X-Correlation-ID` across every request and response.
   - Validates optional HMAC-SHA256 webhook signatures (`X-Webhook-Signature`).
   - Enforces `Idempotency-Key` deduplication backed by SQLite so duplicate deliveries return the existing `saga_id`.

2. **AI Schema Mapper (`app/services/ai_mapper.py`, `app/core/circuit_breaker.py`)**
   - Translates unstructured or legacy ERP/CRM payloads into canonical `OrderPayload` schemas using Meta Llama 3.
   - Protected by an `AsyncCircuitBreaker` (`CLOSED` -> `OPEN` -> `HALF_OPEN`) that immediately engages the deterministic heuristic fallback if the upstream LLM API degrades.

3. **Saga Orchestrator (`app/services/orchestrator.py`, `app/core/retry.py`)**
   - Consumes messages from `saga.orders.queue` via `aio-pika`.
   - Executes a 3-step Saga State Machine (`Inventory -> Payment -> Shipping`) with exponential backoff retries on transient step failures.
   - Automatically executes backward compensating transactions (refunding payment and releasing inventory) when downstream steps fail.
   - Persists chronological `StepAuditEntry` records and dispatches terminal callbacks via `OutboundNotifier`.

4. **Dead Letter Queue (DLQ) & Fault Tolerance (`app/core/rabbitmq.py`, `app/api/admin.py`)**
   - Unprocessable or malformed messages are routed to `saga.dlx.queue` via RabbitMQ dead-letter exchange bindings.
   - Operators can inspect (`GET /api/v1/admin/dlq`), replay (`POST /api/v1/admin/dlq/replay`), or purge (`DELETE /api/v1/admin/dlq`) dead-lettered messages.

