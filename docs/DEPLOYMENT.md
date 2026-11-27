# Deployment Guide

## Docker Compose

Start the API and RabbitMQ broker:

```bash
docker compose up -d --build
```

Start with the optional Prometheus monitoring profile:

```bash
docker compose --profile monitoring up -d --build
```

## Kubernetes Probes

Configure container health probes against the dedicated endpoints:

- **Liveness**: `GET /health/live` (port `8000`)
- **Readiness**: `GET /health/ready` (port `8000`)

## Container Security & Smoke Testing

The production container runs under a dedicated non-root `appuser` account. After deployment, run the concurrent smoke test inside the container:

```bash
docker compose exec -T app python scripts/smoke_load.py
```

## Environment Variables

Copy `.env.example` to `.env` and configure:
- `RABBITMQ_URL`: AMQP connection string
- `LLAMA_API_KEY`: Meta Llama 3 API key (optional; falls back to heuristic mapper if omitted)
- `WEBHOOK_SECRET`: HMAC-SHA256 shared secret for webhook verification (optional)
- `CALLBACK_WEBHOOK_URL`: Global outbound callback URL for terminal Saga states (optional)

