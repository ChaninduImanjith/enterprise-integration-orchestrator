# Enterprise Integration Orchestrator

[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688.svg)](https://fastapi.tiangolo.com)
[![RabbitMQ](https://img.shields.io/badge/RabbitMQ-aio--pika-FF6600.svg)](https://www.rabbitmq.com)
[![Llama 3](https://img.shields.io/badge/AI%20Engine-Meta%20Llama%203-blueviolet.svg)](https://ai.meta.com/llama/)
[![Prometheus](https://img.shields.io/badge/Metrics-Prometheus-E6522C.svg)](https://prometheus.io)
[![CI Pipeline](https://github.com/ChaninduImanjith/enterprise-integration-orchestrator/actions/workflows/ci.yml/badge.svg)](https://github.com/ChaninduImanjith/enterprise-integration-orchestrator/actions/workflows/ci.yml)

An event-driven enterprise integration microservice orchestrator implementing the **Saga Pattern** for distributed transactions with automatic compensating rollbacks. Features dynamic AI schema mapping using **Meta Llama 3**, persistent state management, robust fault tolerance with **RabbitMQ Dead Letter Queues (DLQ)**, and full observability with **Prometheus**.

---

## Architecture Overview

```mermaid
flowchart TD
    Client["Client / External Systems"] -->|POST /api/v1/webhooks/order| API["FastAPI Ingestion Webhook"]
    Legacy["Legacy ERP / CRM"] -->|POST /api/v1/webhooks/legacy-order| AIMapper["AI Schema Mapper (Llama 3)"]
    AIMapper -->|Canonical OrderPayload| API
    
    API -->|Persist Initial State| DB[(Saga State Store)]
    API -->|Publish saga.order.start| Exch["RabbitMQ Topic Exchange"]
    Exch -->|Route message| Queue["Order Saga Queue"]
    Queue -->|Consume| Worker["Saga Orchestrator Worker"]
    
    subgraph Saga State Machine
        Step1["Step 1: Reserve Inventory"]
        Step2["Step 2: Process Payment (Simulated 30% Failure)"]
        Step3["Step 3: Dispatch Shipping"]
        Comp1["Compensate: Release Reserved Inventory"]
    end
    
    Worker --> Step1
    Step1 -->|Success| Step2
    Step2 -->|Success| Step3
    Step2 -->|Failure| Comp1
    
    Worker -.->|Update State & Audit| DB
    Client -->|GET /api/v1/sagas/{id}| API
    API -->|Query| DB
    
    Queue -.->|Poison Pill / Unprocessable| DLX["Dead Letter Exchange (DLX)"]
    DLX --> DLQ["Dead Letter Queue (DLQ)"]
```

---

## Core Features

1. **Saga State Machine (Forward-Recovery & Backward-Compensation)**
   - **Step 1: Reserve Inventory** - Asynchronously reserves catalog items and generates reservation tokens.
   - **Step 2: Process Payment** - Simulates financial gateway processing with a configurable 30% failure rate.
   - **Step 3: Dispatch Shipping** - Books logistics carrier dispatch with package tracking numbers.
   - **Automatic Compensation**: Upon payment failure, the orchestrator initiates backward compensation, releasing all reserved inventory units to prevent phantom locks.

2. **Persistent Saga State Store & Audit API**
   - Built-in asynchronous SQLite repository using WAL (Write-Ahead Logging) mode.
   - Live querying of transaction status, tracking numbers, payment IDs, and step timestamps via `GET /api/v1/sagas/{saga_id}`.
   - Audited historical listing and filtering via `GET /api/v1/sagas?status=COMPLETED`.

3. **AI-Powered Schema Mapper (Meta Llama 3)**
   - Ingests arbitrary, heterogeneous, or legacy JSON payloads from older ERPs or CRMs.
   - Leverages Meta Llama 3 via OpenAI-compatible endpoints (`Groq`, `vLLM`, `Together`) to transform inputs into strict Pydantic `OrderPayload` models.
   - Includes a deterministic heuristic fallback for zero-downtime offline execution.

4. **Fault Tolerance & Dead Lettering**
   - Configured with `x-dead-letter-exchange` and `x-dead-letter-routing-key`.
   - Poison-pill or malformed messages are safely routed to a dedicated Dead Letter Queue (`saga.dlx.queue`) without blocking the primary ingestion queue.

5. **Observability & Prometheus Metrics**
   - Direct Prometheus endpoint exposed at `GET /metrics`.
   - Tracks in-progress requests, HTTP latency, saga execution rates, step durations, and compensation events.

---

## Tech Stack

- **Backend**: Python 3.12+, FastAPI, Uvicorn
- **Asynchronous Messaging**: RabbitMQ, `aio-pika`
- **AI Engine**: Meta Llama 3 (`llama3-70b-8192` via async `httpx`)
- **Persistence**: Async SQLite with WAL mode
- **Data Validation**: Pydantic v2
- **Metrics**: `prometheus-fastapi-instrumentator`, `prometheus_client`
- **Containerization**: Docker, Docker Compose

---

## Project Structure

```text
enterprise-integration-orchestrator/
├── app/
│   ├── api/
│   │   ├── admin.py            # DLQ inspection, replay, purge, and cleanup endpoints
│   │   ├── sagas.py            # Saga state query, timeline, stats, and audit endpoints
│   │   └── webhooks.py         # Webhook endpoints for standard, legacy, and batch orders
│   ├── core/
│   │   ├── circuit_breaker.py  # Async circuit breaker for external APIs
│   │   ├── config.py           # Environment, database, security, and broker settings
│   │   ├── exceptions.py       # Structured JSON exception handlers
│   │   ├── metrics.py          # Prometheus counters and histograms
│   │   ├── middleware.py       # HTTP correlation ID tracking middleware
│   │   ├── rabbitmq.py         # Async RabbitMQ client, topologies, and DLQ operations
│   │   ├── retry.py            # Async exponential backoff retry helper
│   │   └── security.py         # HMAC-SHA256 webhook signature verification
│   ├── models/
│   │   ├── message.py          # Enterprise integration message envelopes
│   │   └── schemas.py          # Pydantic schemas (Order, Saga, DLQ, Stats, Health)
│   ├── services/
│   │   ├── ai_mapper.py        # Meta Llama 3 dynamic schema transformation engine
│   │   ├── notifier.py         # Outbound terminal state webhook callback dispatcher
│   │   ├── orchestrator.py     # 3-step Saga State Machine & compensation worker
│   │   └── repository.py       # Asynchronous Saga state store & idempotency repository
│   └── main.py                 # FastAPI lifecycle, middleware, metrics, and routing
├── Dockerfile                  # Production container definition
├── docker-compose.yml          # Multi-container orchestration (App + RabbitMQ)
├── requirements.txt            # Python dependencies
└── .env.example                # Sample environment configuration
```

---

## Quickstart Guide

### 1. Running with Docker Compose (Recommended)

Start the entire stack (FastAPI app + RabbitMQ broker with Management UI):

```bash
docker compose up --build
```

- **FastAPI API & Docs**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **Prometheus Metrics**: [http://localhost:8000/metrics](http://localhost:8000/metrics)
- **Health Check**: [http://localhost:8000/health](http://localhost:8000/health)
- **RabbitMQ Management Dashboard**: [http://localhost:15672](http://localhost:15672) (User: `guest`, Pass: `guest`)

---

### 2. Local Development Setup

1. **Clone and create a virtual environment:**
   ```bash
   git clone https://github.com/ChaninduImanjith/enterprise-integration-orchestrator.git
   cd enterprise-integration-orchestrator
   python -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Configure environment variables:**
   ```bash
   cp .env.example .env
   ```

3. **Start RabbitMQ:**
   ```bash
   docker run -d --name rabbitmq -p 5672:5672 -p 15672:15672 rabbitmq:3-management
   ```

4. **Launch the Orchestrator:**
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```

---

## API Endpoints

### 1. Ingest Standard Enterprise Order
**`POST /api/v1/webhooks/order`**

```json
{
  "customer_id": "CUST-9874",
  "customer_email": "procurement@enterprise.com",
  "currency": "USD",
  "total_amount": 450.00,
  "items": [
    {
      "item_id": "SKU-99",
      "name": "Industrial Sensor Mod v2",
      "quantity": 3,
      "unit_price": 150.00
    }
  ]
}
```

### 2. Ingest Legacy / Unstructured Payload (AI-Mapped)
**`POST /api/v1/webhooks/legacy-order`**

```json
{
  "account_number": "LEGACY-ACC-01",
  "contact_email": "purchasing@client.org",
  "curr": "USD",
  "order_total": 300.0,
  "line_items": [
    {
      "sku": "VALVE-44",
      "description": "High Pressure Pneumatic Valve",
      "qty": 2,
      "cost": 150.0
    }
  ]
}
```

### 3. Query Saga Status by ID
**`GET /api/v1/sagas/{saga_id}`**

Returns the live status, step execution details, tracking numbers, payment transaction IDs, and compensation audit logs.

### 4. List Historical Saga Executions
**`GET /api/v1/sagas?status=COMPLETED&limit=20`**

Lists paginated transactions with optional status filtering (`STARTED`, `IN_PROGRESS`, `COMPLETED`, `COMPENSATED`, `FAILED`).

### 5. Dead Letter Queue (DLQ) Inspection & Replay
- **`GET /api/v1/admin/dlq?limit=10`**: Peeks at dead-lettered messages in `saga.dlx.queue` without removing them.
- **`POST /api/v1/admin/dlq/replay?limit=10`**: Re-drives dead-lettered messages back into the primary Saga workflow exchange.

### 6. Observability & Metrics
**`GET /metrics`**

Exposes Prometheus metrics including:
- `saga_executions_total{status="completed|compensated|failed"}`
- `saga_compensations_total{step_name="inventory|payment"}`
- `saga_step_duration_seconds_bucket`
- `ai_schema_mappings_total{method="llama3_api|heuristic_fallback",status="success|fallback"}`
- `dlq_replayed_messages_total{status="success|failed"}`

---

## Additional Documentation

- [System Architecture](docs/ARCHITECTURE.md)
- [API Reference](docs/API_REFERENCE.md)
- [Deployment Guide](docs/DEPLOYMENT.md)
- [Operations Runbook](docs/RUNBOOK.md)
- [Monitoring Stack](monitoring/README.md)

---

## Testing & Verification

Run the automated unit and integration test suite:

```bash
python -m unittest discover -s tests -v
```

Run the live end-to-end verification against the Docker Compose stack:

```bash
docker compose up -d --build
docker compose exec -T app python scripts/verify_e2e.py
```
