import asyncio
import logging
import random
from typing import Awaitable, Callable, Tuple, Type, TypeVar

from app.core.metrics import SAGA_STEP_RETRIES_TOTAL

logger = logging.getLogger(__name__)
T = TypeVar("T")


async def retry_async(
    func: Callable[[], Awaitable[T]],
    step_name: str,
    max_retries: int = 2,
    base_delay: float = 0.2,
    retryable_exceptions: Tuple[Type[BaseException], ...] = (Exception,),
) -> T:
    """
    Executes an async callable with exponential backoff and jitter on retryable failures.
    """
    attempt = 0
    while True:
        try:
            return await func()
        except retryable_exceptions as exc:
            if attempt >= max_retries:
                raise
            attempt += 1
            SAGA_STEP_RETRIES_TOTAL.labels(step_name=step_name).inc()
            jitter = random.uniform(0.0, base_delay * 0.25)
            delay = (base_delay * (2 ** (attempt - 1))) + jitter
            logger.warning(
                f"Step '{step_name}' failed on attempt {attempt}/{max_retries + 1}: {exc}. "
                f"Retrying in {delay:.2f}s..."
            )
            await asyncio.sleep(delay)

