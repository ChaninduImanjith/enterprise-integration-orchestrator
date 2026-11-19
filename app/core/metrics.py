from prometheus_client import Counter, Histogram

# Metrics for Saga Orchestration tracking
SAGA_EXECUTIONS_TOTAL = Counter(
    "saga_executions_total",
    "Total count of saga executions by final status",
    ["status"]
)

SAGA_STEP_DURATION_SECONDS = Histogram(
    "saga_step_duration_seconds",
    "Duration of individual saga steps in seconds",
    ["step_name", "status"],
    buckets=[0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0]
)

SAGA_COMPENSATIONS_TOTAL = Counter(
    "saga_compensations_total",
    "Total count of compensating transactions triggered",
    ["step_name"]
)

AI_SCHEMA_MAPPINGS_TOTAL = Counter(
    "ai_schema_mappings_total",
    "Total number of schema mappings performed by method",
    ["method", "status"]
)

DLQ_REPLAYED_MESSAGES_TOTAL = Counter(
    "dlq_replayed_messages_total",
    "Total number of Dead Letter Queue messages replayed",
    ["status"]
)

HTTP_CORRELATED_REQUESTS_TOTAL = Counter(
    "http_correlated_requests_total",
    "Total HTTP requests processed with correlation tracking",
    ["source"]
)

WEBHOOK_SIGNATURE_FAILURES_TOTAL = Counter(
    "webhook_signature_failures_total",
    "Total number of rejected webhooks due to invalid HMAC signature",
    ["reason"]
)

IDEMPOTENCY_HITS_TOTAL = Counter(
    "idempotency_hits_total",
    "Total number of duplicate webhook requests deduplicated via idempotency key"
)

CIRCUIT_BREAKER_TRIPS_TOTAL = Counter(
    "circuit_breaker_trips_total",
    "Total number of times a service circuit breaker tripped open",
    ["service_name"]
)

SAGA_STEP_RETRIES_TOTAL = Counter(
    "saga_step_retries_total",
    "Total number of retry attempts executed for saga steps",
    ["step_name"]
)

OUTBOUND_NOTIFICATIONS_TOTAL = Counter(
    "outbound_notifications_total",
    "Total outbound webhook notifications dispatched on terminal saga states",
    ["status"]
)

DLQ_PURGED_MESSAGES_TOTAL = Counter(
    "dlq_purged_messages_total",
    "Total number of Dead Letter Queue messages purged"
)

