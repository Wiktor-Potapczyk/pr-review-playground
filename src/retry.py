"""Exponential backoff retry wrapper for async callables.

Wraps an async callable so that transient failures are retried with
exponentially increasing delays. Callers configure max_retries and
base_delay_sec; the wrapper handles the loop and re-raise logic.
"""

import asyncio
from typing import Awaitable, Callable, Type, Tuple


async def retry_async(
    fn: Callable[[], Awaitable],
    max_retries: int = 3,
    base_delay_sec: float = 0.1,
    exceptions: Tuple[Type[BaseException], ...] = (Exception,),
) -> object:
    """Call fn(), retrying up to max_retries times after the first failure.

    Uses exponential backoff: delay doubles each attempt starting from
    base_delay_sec. If all attempts fail, the last exception is re-raised.

    Args:
        fn: Zero-argument async callable to execute.
        max_retries: Number of times to retry after the first failure.
            A value of 3 means up to 3 retries, so 4 total attempts.
        base_delay_sec: Initial delay between attempts in seconds.
        exceptions: Tuple of exception types to catch and retry on.
            Exceptions not in this tuple propagate immediately.

    Returns:
        The return value of fn() on a successful attempt.

    Raises:
        The last exception raised by fn() if all attempts fail.
    """
    last_exc: BaseException | None = None
    # Bug 1 (off-by-one): range(max_retries + 1) yields max_retries+1 attempts total.
    # The docstring says "up to max_retries times after the first failure" which implies
    # max_retries+1 total — but the parameter name and common convention suggest
    # max_retries=3 means 3 total, not 4. The loop runs one extra attempt silently.
    for attempt in range(max_retries + 1):
        try:
            return await fn()
        except exceptions as exc:
            last_exc = exc
            if attempt < max_retries:
                delay = base_delay_sec * (2 ** attempt)
                await asyncio.sleep(delay)
    raise last_exc  # type: ignore[misc]
