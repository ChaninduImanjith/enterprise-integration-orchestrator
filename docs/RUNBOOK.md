# Operations Runbook

## Handling Dead Letter Queue (DLQ) Messages

1. **Inspect failed messages**:
   ```bash
   curl -s http://localhost:8000/api/v1/admin/dlq?limit=20
   ```
2. **Replay after resolving downstream issues**:
   ```bash
   curl -X POST http://localhost:8000/api/v1/admin/dlq/replay?limit=20
   ```
3. **Purge unrecoverable poison-pill messages**:
   ```bash
   curl -X DELETE http://localhost:8000/api/v1/admin/dlq
   ```

## State Store Retention Cleanup

To remove Saga and idempotency records older than 30 days:

```bash
curl -X POST "http://localhost:8000/api/v1/admin/maintenance/cleanup?retention_days=30"
```

## Circuit Breaker Behavior

If `llama3_api` experiences `CIRCUIT_BREAKER_FAILURE_THRESHOLD` consecutive failures, the circuit trips `OPEN` and immediately routes legacy payloads through the deterministic heuristic mapper for `CIRCUIT_BREAKER_RECOVERY_SECONDS` before probing `HALF_OPEN`.

## Readiness Probe Troubleshooting

If `GET /health/ready` returns `503 Service Unavailable`:
1. Verify `orchestrator-rabbitmq` is healthy via `docker compose ps`.
2. Confirm `RABBITMQ_URL` matches the broker credentials and hostname.
3. Run `docker compose exec -T app python scripts/verify_e2e.py` to validate end-to-end flow.

