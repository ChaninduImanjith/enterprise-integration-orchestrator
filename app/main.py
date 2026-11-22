import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from prometheus_fastapi_instrumentator import Instrumentator

from app.api.admin import router as admin_router
from app.api.sagas import router as sagas_router
from app.api.webhooks import router as webhooks_router
from app.core.config import settings
from app.core.exceptions import unhandled_exception_handler, validation_exception_handler
from app.core.middleware import CorrelationIDMiddleware
from app.core.rabbitmq import rabbitmq_client
from app.models.schemas import HealthCheckResponse
from app.services.orchestrator import orchestrator_service
from app.services.repository import saga_repository

# Configure logging
logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Initialize DB and connect to RabbitMQ
    logger.info("Initializing Enterprise Integration Orchestrator...")
    await saga_repository.init_db()

    consumer_task = None
    try:
        await rabbitmq_client.connect()
        # Start the background Saga consumer task
        consumer_task = asyncio.create_task(orchestrator_service.start_consumer())
        logger.info("Saga background consumer task initiated.")
    except Exception as e:
        logger.error(
            f"Initial RabbitMQ connection failed: {e}. "
            "Orchestrator will run in degraded mode until broker is available."
        )

    yield

    # Shutdown: Stop consumer and close RabbitMQ connection
    logger.info("Shutting down Enterprise Integration Orchestrator...")
    orchestrator_service.stop_consumer()
    if consumer_task and not consumer_task.done():
        consumer_task.cancel()
        try:
            await consumer_task
        except asyncio.CancelledError:
            pass
    await rabbitmq_client.close()

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Event-Driven Microservices Saga Orchestrator with RabbitMQ, AI Schema Mapping, and Fault Tolerance.",
    lifespan=lifespan
)

app.add_middleware(CorrelationIDMiddleware)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)

# Instrument Prometheus Observability
instrumentator = Instrumentator(
    should_group_status_codes=False,
    should_ignore_untemplated=True,
    should_instrument_requests_inprogress=True,
    excluded_handlers=["/metrics", "/health"],
    inprogress_name="in_progress_requests",
)
instrumentator.instrument(app).expose(app, endpoint="/metrics", tags=["Observability"])

# Include Routers
app.include_router(webhooks_router)
app.include_router(sagas_router)
app.include_router(admin_router)

@app.get("/health", response_model=HealthCheckResponse, tags=["System"])
async def health_check():
    """System health check endpoint verifying broker connectivity."""
    is_connected = (
        rabbitmq_client.connection is not None
        and not rabbitmq_client.connection.is_closed
        and rabbitmq_client.channel is not None
        and not rabbitmq_client.channel.is_closed
    )
    return HealthCheckResponse(
        status="healthy" if is_connected else "degraded",
        service=settings.PROJECT_NAME,
        version=settings.VERSION,
        rabbitmq="connected" if is_connected else "disconnected",
    )


@app.get("/health/live", tags=["System"])
async def liveness_probe():
    """Kubernetes liveness probe indicating the ASGI process is responsive."""
    return {"status": "alive", "service": settings.PROJECT_NAME}


@app.get("/health/ready", response_model=HealthCheckResponse, tags=["System"])
async def readiness_probe():
    """Kubernetes readiness probe verifying both RabbitMQ and SQLite state store."""
    broker_ok = (
        rabbitmq_client.connection is not None
        and not rabbitmq_client.connection.is_closed
        and rabbitmq_client.channel is not None
        and not rabbitmq_client.channel.is_closed
    )
    db_ok = True
    try:
        await saga_repository.get_saga_stats()
    except Exception:
        db_ok = False

    body = HealthCheckResponse(
        status="ready" if (broker_ok and db_ok) else "not_ready",
        service=settings.PROJECT_NAME,
        version=settings.VERSION,
        rabbitmq="connected" if broker_ok else "disconnected",
        database="connected" if db_ok else "disconnected",
    )
    code = status.HTTP_200_OK if (broker_ok and db_ok) else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(status_code=code, content=body.model_dump(mode="json"))
