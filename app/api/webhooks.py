import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, status

from app.core.config import settings
from app.core.metrics import IDEMPOTENCY_HITS_TOTAL
from app.core.rabbitmq import rabbitmq_client
from app.core.security import verify_webhook_signature
from app.models.schemas import BatchWebhookResponse, OrderPayload, SagaContext, SagaStatus, WebhookResponse
from app.services.ai_mapper import ai_mapper_service
from app.services.repository import saga_repository

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/webhooks", tags=["Webhooks & Ingestion"])


async def _publish_saga_event(
    order: OrderPayload,
    idempotency_key: Optional[str] = None,
) -> tuple[SagaContext, bool]:
    """Helper to initialize Saga state context, deduplicate via idempotency key, and publish to RabbitMQ."""
    if idempotency_key:
        existing = await saga_repository.get_saga_by_idempotency_key(idempotency_key)
        if existing:
            IDEMPOTENCY_HITS_TOTAL.inc()
            logger.info(f"Idempotency hit for key '{idempotency_key}'. Returning existing Saga {existing.saga_id}.")
            return existing, True

    saga_context = SagaContext(
        idempotency_key=idempotency_key,
        order=order,
        status=SagaStatus.STARTED,
        current_step="ORDER_RECEIVED"
    )

    logger.info(f"Initiating Saga {saga_context.saga_id} for order {order.order_id}")

    await saga_repository.save_saga(saga_context)
    if idempotency_key:
        await saga_repository.save_idempotency_key(idempotency_key, saga_context.saga_id)

    if not rabbitmq_client.channel or rabbitmq_client.channel.is_closed:
        logger.error("RabbitMQ broker connection is unavailable.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Message broker is currently unavailable. Workflow could not be queued."
        )

    try:
        await rabbitmq_client.publish(
            routing_key=settings.ORDER_SAGA_ROUTING_KEY,
            message=saga_context.model_dump(mode="json"),
            correlation_id=saga_context.saga_id
        )
    except Exception as exc:
        logger.exception(f"Failed to publish saga event to RabbitMQ: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to publish saga event to messaging queue: {str(exc)}"
        )

    return saga_context, False


@router.post(
    "/order",
    response_model=WebhookResponse,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(verify_webhook_signature)],
    summary="Ingest strictly-typed order and initiate asynchronous Saga workflow"
)
async def receive_order_webhook(
    order: OrderPayload,
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    """
    Accepts an incoming standard enterprise order payload, initializes a new Saga state context,
    and publishes the initiation event to the RabbitMQ workflow exchange.
    """
    saga_context, deduplicated = await _publish_saga_event(order, idempotency_key=idempotency_key)

    return WebhookResponse(
        success=True,
        saga_id=saga_context.saga_id,
        order_id=saga_context.order.order_id,
        deduplicated=deduplicated,
        message=(
            "Duplicate request detected; returning existing Saga workflow."
            if deduplicated
            else "Order accepted successfully. Saga orchestration workflow initiated."
        ),
    )


@router.post(
    "/legacy-order",
    response_model=WebhookResponse,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(verify_webhook_signature)],
    summary="Ingest unstructured/legacy JSON and map to target schema via AI Schema Mapper"
)
async def receive_legacy_order_webhook(
    payload: Dict[str, Any],
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
):
    """
    Accepts arbitrary, heterogeneous, or legacy enterprise payloads (e.g., from old ERP/CRM systems),
    uses Meta Llama 3 to transform it into canonical OrderPayload schema, and launches the Saga workflow.
    """
    logger.info(f"Received legacy payload with keys: {list(payload.keys())}")
    try:
        mapped_order = await ai_mapper_service.map_legacy_payload_to_order(payload)
        logger.info(f"Successfully mapped legacy payload to Order ID: {mapped_order.order_id}")
    except Exception as err:
        logger.exception(f"Failed to map legacy schema: {err}")
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"AI Schema Mapper could not map payload to canonical order model: {str(err)}"
        )

    saga_context, deduplicated = await _publish_saga_event(mapped_order, idempotency_key=idempotency_key)

    return WebhookResponse(
        success=True,
        saga_id=saga_context.saga_id,
        order_id=saga_context.order.order_id,
        deduplicated=deduplicated,
        message=(
            "Duplicate request detected; returning existing Saga workflow."
            if deduplicated
            else "Legacy order mapped successfully via AI engine. Saga orchestration workflow initiated."
        ),
    )


@router.post(
    "/legacy-batch",
    response_model=BatchWebhookResponse,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(verify_webhook_signature)],
    summary="Ingest a batch of legacy payloads, map via AI Mapper, and initiate Saga workflows",
)
async def receive_legacy_batch_webhook(payloads: List[Dict[str, Any]]):
    """Maps and queues multiple legacy payloads in a single batch request."""
    results: List[WebhookResponse] = []
    failed_count = 0

    for raw_payload in payloads:
        try:
            mapped_order = await ai_mapper_service.map_legacy_payload_to_order(raw_payload)
            saga_context, deduplicated = await _publish_saga_event(mapped_order)
            results.append(
                WebhookResponse(
                    success=True,
                    saga_id=saga_context.saga_id,
                    order_id=saga_context.order.order_id,
                    deduplicated=deduplicated,
                    message="Batch item mapped and queued successfully.",
                )
            )
        except Exception as exc:
            failed_count += 1
            logger.warning(f"Batch item failed during ingestion: {exc}")

    return BatchWebhookResponse(
        success=failed_count == 0,
        accepted_count=len(results),
        failed_count=failed_count,
        results=results,
    )
