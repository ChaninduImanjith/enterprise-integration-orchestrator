# Changelog

All notable changes to the Enterprise Integration Orchestrator are documented in this file.

## [1.0.0] - 2026-11-02

### Added
- Asynchronous RabbitMQ messaging core using `aio-pika` with topic exchange and Dead Letter Queue (DLQ) topology.
- 3-step Saga State Machine (`Inventory -> Payment -> Shipping`) with automated compensating rollbacks.
- Meta Llama 3 AI schema mapper (`POST /api/v1/webhooks/legacy-order`) with deterministic heuristic fallback.
- Persistent Saga state store using async SQLite (WAL mode) and query/audit endpoints (`GET /api/v1/sagas`).
- Dead Letter Queue inspection and replay admin endpoints (`GET /api/v1/admin/dlq`, `POST /api/v1/admin/dlq/replay`).
- Prometheus observability metrics at `GET /metrics` and container health check at `GET /health`.
- Automated unit/integration test suite, E2E verification script, Docker Compose stack, and GitHub Actions CI pipeline.
