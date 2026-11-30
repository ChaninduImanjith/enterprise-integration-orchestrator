# API Reference (v1.1.0)

## Webhooks & Ingestion

- **`POST /api/v1/webhooks/order`**: Ingest a canonical `OrderPayload` and start a Saga workflow. Supports `Idempotency-Key` and `X-Webhook-Signature` headers.
- **`POST /api/v1/webhooks/legacy-order`**: Ingest an arbitrary legacy JSON payload, map via Meta Llama 3 / heuristic fallback, and start a Saga workflow.
- **`POST /api/v1/webhooks/legacy-batch`**: Ingest a list of legacy payloads in a single batch request.

## Saga Status & Audit

- **`GET /api/v1/sagas`**: List Saga transactions with optional `status`, `order_id`, `customer_id`, `limit`, and `offset` query parameters.
- **`GET /api/v1/sagas/stats`**: Return aggregate Saga counts grouped by status and overall completion rate.
- **`GET /api/v1/sagas/{saga_id}`**: Retrieve full state for a specific Saga transaction.
- **`GET /api/v1/sagas/{saga_id}/timeline`**: Retrieve chronological `StepAuditEntry` events for a Saga.

## Admin & Maintenance

- **`GET /api/v1/admin/dlq?limit=10`**: Peek at messages in `saga.dlx.queue` without removing them.
- **`POST /api/v1/admin/dlq/replay?limit=10`**: Re-drive messages from `saga.dlx.queue` back to the primary workflow exchange.
- **`DELETE /api/v1/admin/dlq`**: Purge all messages from `saga.dlx.queue`.
- **`POST /api/v1/admin/maintenance/cleanup?retention_days=30`**: Delete expired Saga and idempotency records.

## System & Observability

- **`GET /health`**: Overall service and RabbitMQ connectivity status.
- **`GET /health/live`**: Liveness probe (`200 OK`).
- **`GET /health/ready`**: Readiness probe verifying both RabbitMQ and SQLite (`200 OK` or `503 Service Unavailable`).
- **`GET /metrics`**: Prometheus metrics exposition endpoint.

