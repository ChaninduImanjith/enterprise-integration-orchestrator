import logging
import time
from enum import Enum

from app.core.metrics import CIRCUIT_BREAKER_TRIPS_TOTAL

logger = logging.getLogger(__name__)


class CircuitState(str, Enum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class CircuitBreakerOpenError(Exception):
    """Raised when an operation is attempted while the circuit breaker is OPEN."""


class AsyncCircuitBreaker:
    """
    Lightweight async circuit breaker to protect external HTTP dependencies
    from cascading failures and prolonged timeouts.
    """

    def __init__(
        self,
        service_name: str,
        failure_threshold: int = 3,
        recovery_timeout: float = 30.0,
    ):
        self.service_name = service_name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.opened_at: float = 0.0

    def allow_request(self) -> bool:
        """Determines whether a request may proceed under the current circuit state."""
        if self.state == CircuitState.CLOSED:
            return True

        if self.state == CircuitState.OPEN:
            if (time.monotonic() - self.opened_at) >= self.recovery_timeout:
                self.state = CircuitState.HALF_OPEN
                logger.info(f"Circuit breaker '{self.service_name}' transitioned to HALF_OPEN.")
                return True
            return False

        return True

    def record_success(self) -> None:
        """Resets failure counters and closes the circuit on successful call."""
        if self.state != CircuitState.CLOSED:
            logger.info(f"Circuit breaker '{self.service_name}' recovered and transitioned to CLOSED.")
        self.state = CircuitState.CLOSED
        self.failure_count = 0

    def record_failure(self) -> None:
        """Increments failure count and opens the circuit when threshold is reached."""
        self.failure_count += 1
        if self.failure_count >= self.failure_threshold and self.state != CircuitState.OPEN:
            self.state = CircuitState.OPEN
            self.opened_at = time.monotonic()
            CIRCUIT_BREAKER_TRIPS_TOTAL.labels(service_name=self.service_name).inc()
            logger.warning(
                f"Circuit breaker '{self.service_name}' tripped OPEN after {self.failure_count} consecutive failures."
            )

