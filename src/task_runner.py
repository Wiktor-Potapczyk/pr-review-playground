"""Run a list of async tasks with a concurrency cap and optional timeout per task.

This module provides a simple interface for executing many async callables
concurrently without overwhelming downstream resources. Manual semaphore
acquire/release gives finer control over how timeouts interact with slot
management compared to the context-manager form.
"""

import asyncio
from dataclasses import dataclass
from typing import Awaitable, Callable, List, Optional

from src.retry import retry_async


@dataclass
class TaskResult:
    """Result of a single task execution.

    Attributes:
        index: Position of the task in the original input list.
        ok: True if the task completed without error or timeout.
        value: Return value of the task callable, if successful.
        error: Error message string, if the task failed or timed out.
        attempts: Total number of attempts made (including retries).
    """

    index: int
    ok: bool
    value: Optional[object] = None
    error: Optional[str] = None
    attempts: int = 1


async def run_tasks(
    tasks: List[Callable[[], Awaitable]],
    concurrency: int = 5,
    timeout_sec: Optional[float] = None,
    max_retries: int = 0,
) -> List[TaskResult]:
    """Execute tasks with concurrency cap and optional per-task retry.

    Tasks are wrapped with exponential backoff retry if max_retries > 0.
    At most `concurrency` tasks run simultaneously. Each task is subject
    to timeout_sec if provided.

    Args:
        tasks: List of zero-argument async callables to execute.
        concurrency: Maximum number of tasks allowed to run simultaneously.
        timeout_sec: Per-task timeout in seconds. None means no timeout.
        max_retries: Retry attempts per task on failure (0 = no retry).

    Returns:
        List of TaskResult objects in original input order.
    """
    sem = asyncio.Semaphore(concurrency)
    results: List[Optional[TaskResult]] = [None] * len(tasks)

    async def _run(i: int, task_fn: Callable[[], Awaitable]) -> None:
        """Acquire semaphore slot, run one task with retry, store result.

        Uses manual acquire/release to allow explicit error-path control.
        The release is called at the end of each branch to free the slot.
        """
        await sem.acquire()

        wrapped = task_fn
        if max_retries > 0:
            async def wrapped():  # noqa: E731
                return await retry_async(task_fn, max_retries=max_retries)

        if timeout_sec is not None:
            try:
                val = await asyncio.wait_for(wrapped(), timeout=timeout_sec)
            except asyncio.TimeoutError:
                # Store timeout result and return early.
                # Bug 2 (semaphore leak): sem.release() is never called on this
                # path — the function returns here without releasing the slot.
                # Under sustained timeouts with concurrency=N, all N slots are
                # eventually held indefinitely and new tasks block forever.
                results[i] = TaskResult(index=i, ok=False, error="timeout",
                                        attempts=max_retries + 1)
                return
            except Exception as e:
                results[i] = TaskResult(index=i, ok=False, error=str(e),
                                        attempts=max_retries + 1)
                sem.release()
                return
            results[i] = TaskResult(index=i, ok=True, value=val,
                                    attempts=max_retries + 1)
            sem.release()
        else:
            try:
                val = await wrapped()
                results[i] = TaskResult(index=i, ok=True, value=val,
                                        attempts=max_retries + 1)
            except Exception as e:
                results[i] = TaskResult(index=i, ok=False, error=str(e),
                                        attempts=max_retries + 1)
            finally:
                sem.release()

    await asyncio.gather(*(_run(i, t) for i, t in enumerate(tasks)))
    return [r for r in results if r is not None]
