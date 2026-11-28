from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator


class StepStatus(str, Enum):
    PENDING = "PENDING"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    COMPENSATED = "COMPENSATED"

class SagaStatus(str, Enum):
    STARTED = "STARTED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETING = "COMPLETING"
    COMPLETED = "COMPLETED"
    COMPENSATING = "COMPENSATING"
    COMPENSATED = "COMPENSATED"
    FAILED = "FAILED"

class OrderItem(BaseModel):
    item_id: str = Field(..., description="Unique product/item identifier")
    name: str = Field(..., description="Name of the product")
    quantity: int = Field(..., gt=0, description="Quantity of units")
    unit_price: float = Field(..., ge=0.0, description="Price per unit")

class OrderPayload(BaseModel):
    order_id: str = Field(
        default_factory=lambda: f"ORD-{uuid4().hex[:8].upper()}",
        description="Unique order reference",
    )
    customer_id: str = Field(..., description="Customer identifier")
    customer_email: str = Field(..., description="Customer email address for notifications")
    currency: str = Field(default="USD", description="Currency code (e.g. USD, EUR)")
    total_amount: float = Field(..., gt=0.0, description="Total order amount")
    items: List[OrderItem] = Field(..., min_length=1, description="List of items in the order")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Arbitrary enterprise metadata")

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        normalized = value.strip().upper()
        if len(normalized) != 3 or not normalized.isalpha():
            raise ValueError("Currency must be a valid 3-letter ISO code.")
        return normalized

    @field_validator("customer_email")
    @classmethod
    def validate_email_format(cls, value: str) -> str:
        trimmed = value.strip()
        if "@" not in trimmed or "." not in trimmed.split("@")[-1]:
            raise ValueError("customer_email must be a valid email address.")
        return trimmed

class InventoryStatus(BaseModel):
    step_name: str = "INVENTORY"
    status: StepStatus
    reservation_id: Optional[str] = None
    items_reserved: List[str] = Field(default_factory=list)
    detail: Optional[str] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class PaymentStatus(BaseModel):
    step_name: str = "PAYMENT"
    status: StepStatus
    transaction_id: Optional[str] = None
    amount: float
    currency: str = "USD"
    failure_reason: Optional[str] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class ShippingStatus(BaseModel):
    step_name: str = "SHIPPING"
    status: StepStatus
    tracking_number: Optional[str] = None
    carrier: Optional[str] = None
    detail: Optional[str] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class StepAuditEntry(BaseModel):
    step_name: str
    event: str
    detail: Optional[str] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class SagaContext(BaseModel):
    saga_id: str = Field(default_factory=lambda: f"SAGA-{uuid4().hex[:12].upper()}")
    idempotency_key: Optional[str] = None
    order: OrderPayload
    current_step: str = "INITIALIZED"
    status: SagaStatus = SagaStatus.STARTED
    inventory: Optional[InventoryStatus] = None
    payment: Optional[PaymentStatus] = None
    shipping: Optional[ShippingStatus] = None
    execution_history: List[StepAuditEntry] = Field(default_factory=list)
    error_message: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class WorkflowEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid4()))
    event_type: str = Field(..., description="Event action identifier, e.g. saga.order.start")
    saga_id: str = Field(..., description="Associated Saga ID")
    payload: Dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class WebhookResponse(BaseModel):
    success: bool
    saga_id: str
    order_id: str
    message: str
    deduplicated: bool = False
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class DLQMessageInfo(BaseModel):
    message_id: Optional[str] = None
    correlation_id: Optional[str] = None
    redelivered: bool = False
    headers: Dict[str, Any] = Field(default_factory=dict)
    body: Any


class DLQInspectResponse(BaseModel):
    queue_name: str
    inspected_count: int
    messages: List[DLQMessageInfo] = Field(default_factory=list)


class DLQReplayResponse(BaseModel):
    queue_name: str
    replayed_count: int
    failed_count: int
    replayed_correlation_ids: List[str] = Field(default_factory=list)


class DLQPurgeResponse(BaseModel):
    queue_name: str
    purged_count: int


class SagaTimelineResponse(BaseModel):
    saga_id: str
    order_id: str
    status: SagaStatus
    current_step: str
    events: List[StepAuditEntry] = Field(default_factory=list)


class SagaStatsResponse(BaseModel):
    total_sagas: int
    by_status: Dict[str, int] = Field(default_factory=dict)
    completion_rate: float = 0.0


class BatchWebhookResponse(BaseModel):
    success: bool
    accepted_count: int
    failed_count: int
    results: List[WebhookResponse] = Field(default_factory=list)


class HealthCheckResponse(BaseModel):
    status: str
    service: str
    version: str
    rabbitmq: str
    database: Optional[str] = None


class ErrorResponse(BaseModel):
    error: str
    detail: Any
    correlation_id: Optional[str] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class CleanupResponse(BaseModel):
    retention_days: int
    deleted_sagas: int
    deleted_idempotency_keys: int

