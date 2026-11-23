import logging

from fastapi import APIRouter, HTTPException, Query, status

from app.core.config import settings
from app.core.metrics import DLQ_PURGED_MESSAGES_TOTAL, DLQ_REPLAYED_MESSAGES_TOTAL
from app.core.rabbitmq import rabbitmq_client
from app.models.schemas import (
    CleanupResponse,
    DLQInspectResponse,
    DLQMessageInfo,
    DLQPurgeResponse,
    DLQReplayResponse,
)
from app.services.repository import saga_repository

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/admin", tags=["Admin & DLQ Management"])


@router.get(
    "/dlq",
    response_model=DLQInspectResponse,
    status_code=status.HTTP_200_OK,
    summary="Inspect messages currently stored in the Dead Letter Queue",
)
async def inspect_dlq(
    limit: int = Query(10, ge=1, le=100, description="Maximum number of messages to peek from the DLQ"),
):
    """
    Peeks at unprocessable or failed messages in the Dead Letter Queue without removing them.
    """
    if not rabbitmq_client.channel or rabbitmq_client.channel.is_closed:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Message broker is currently unavailable.",
        )

    try:
        raw_messages = await rabbitmq_client.peek_dlq(limit=limit)
        messages = [DLQMessageInfo.model_validate(item) for item in raw_messages]
        return DLQInspectResponse(
            queue_name=settings.DLQ_QUEUE,
            inspected_count=len(messages),
            messages=messages,
        )
    except Exception as exc:
        logger.exception(f"Failed to inspect DLQ: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to inspect Dead Letter Queue: {str(exc)}",
        )


@router.post(
    "/dlq/replay",
    response_model=DLQReplayResponse,
    status_code=status.HTTP_200_OK,
    summary="Replay messages from the Dead Letter Queue back to the primary workflow queue",
)
async def replay_dlq(
    limit: int = Query(10, ge=1, le=100, description="Maximum number of messages to replay from the DLQ"),
):
    """
    Re-drives dead-lettered messages back into the primary Saga workflow exchange for reprocessing.
    """
    if not rabbitmq_client.channel or rabbitmq_client.channel.is_closed:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Message broker is currently unavailable.",
        )

    try:
        result = await rabbitmq_client.replay_dlq(limit=limit)
        if result["replayed_count"] > 0:
            DLQ_REPLAYED_MESSAGES_TOTAL.labels(status="success").inc(result["replayed_count"])
        if result["failed_count"] > 0:
            DLQ_REPLAYED_MESSAGES_TOTAL.labels(status="failed").inc(result["failed_count"])
        return DLQReplayResponse.model_validate(result)
    except Exception as exc:
        logger.exception(f"Failed to replay DLQ messages: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to replay Dead Letter Queue messages: {str(exc)}",
        )


@router.delete(
    "/dlq",
    response_model=DLQPurgeResponse,
    status_code=status.HTTP_200_OK,
    summary="Purge all messages from the Dead Letter Queue",
)
async def purge_dlq():
    """Removes all dead-lettered messages from the Dead Letter Queue."""
    if not rabbitmq_client.channel or rabbitmq_client.channel.is_closed:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Message broker is currently unavailable.",
        )

    try:
        result = await rabbitmq_client.purge_dlq()
        if result["purged_count"] > 0:
            DLQ_PURGED_MESSAGES_TOTAL.inc(result["purged_count"])
        return DLQPurgeResponse.model_validate(result)
    except Exception as exc:
        logger.exception(f"Failed to purge DLQ: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to purge Dead Letter Queue: {str(exc)}",
        )


@router.post(
    "/maintenance/cleanup",
    response_model=CleanupResponse,
    status_code=status.HTTP_200_OK,
    summary="Purge expired saga and idempotency records from the state store",
)
async def cleanup_expired_records(
    retention_days: int = Query(30, ge=1, le=365, description="Delete records older than this many days"),
):
    """Runs retention cleanup on persisted saga instances and idempotency records."""
    result = await saga_repository.cleanup_old_records(retention_days=retention_days)
    return CleanupResponse.model_validate(result)

