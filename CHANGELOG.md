# Changelog

All notable changes to the Enterprise Integration Orchestrator are documented in this file.

## [1.1.0] - 2026-12-01

### Added
- HTTP `CorrelationIDMiddleware` (`X-Correlation-ID`) and structured JSON exception handlers.
- Optional HMAC-SHA256 webhook signature verification (`X-Webhook-Signature`) and `Idempotency-Key` deduplication.
- `AsyncCircuitBreaker` protecting Meta Llama 3 API calls and async exponential backoff retries (`retry_async`) on Saga steps.
- Chronological `StepAuditEntry` timeline (`GET /api/v1/sagas/{saga_id}/timeline`), aggregate stats (`GET /api/v1/sagas/stats`), and `order_id`/`customer_id` filtering.
- `OutboundNotifier` webhook callbacks on terminal Saga states.
- Bulk legacy ingestion (`POST /api/v1/webhooks/legacy-batch`), DLQ purge (`DELETE /api/v1/admin/dlq`), and state store retention cleanup (`POST /api/v1/admin/maintenance/cleanup`).
- Kubernetes liveness/readiness probes (`/health/live`, `/health/ready`), Prometheus/Grafana monitoring configs, non-root `Dockerfile`, and expanded unit/integration test suite.

## [1.0.0] - 2026-11-02

### Added
- Asynchronous RabbitMQ messaging core using `aio-pika` with topic exchange and Dead Letter Queue (DLQ) topology.
- 3-step Saga State Machine (`Inventory -> Payment -> Shipping`) with automated compensating rollbacks.
- Meta Llama 3 AI schema mapper (`POST /api/v1/webhooks/legacy-order`) with deterministic heuristic fallback.
- Persistent Saga state store using async SQLite (WAL mode) and query/audit endpoints (`GET /api/v1/sagas`).
- Dead Letter Queue inspection and replay admin endpoints (`GET /api/v1/admin/dlq`, `POST /api/v1/admin/dlq/replay`).
- Prometheus observability metrics at `GET /metrics` and container health check at `GET /health`.
- Automated unit/integration test suite, E2E verification script, Docker Compose stack, and GitHub Actions CI pipeline.

