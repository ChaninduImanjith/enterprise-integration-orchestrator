# Monitoring & Observability Stack

The `monitoring/` directory provides ready-to-use Prometheus and Grafana configurations for the Enterprise Integration Orchestrator.

## Launch with Prometheus

Start the application stack along with the optional Prometheus scraper:

```bash
docker compose --profile monitoring up -d --build
```

- **Prometheus UI**: `http://localhost:9090`
- **Target Metrics Endpoint**: `http://app:8000/metrics`

## Grafana Dashboard

Import `monitoring/grafana-dashboard.json` into Grafana and select your Prometheus data source to visualize:
- Saga execution throughput by terminal status (`completed`, `compensated`, `failed`)
- Compensating transaction counts per step
- 95th percentile Saga step latency
- Meta Llama 3 vs heuristic fallback schema mapping rates

