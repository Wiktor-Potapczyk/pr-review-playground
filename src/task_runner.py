"""Run a list of async tasks with a concurrency cap and optional timeout per task.

This module provides a simple interface for executing many async callables
concurrently without overwhelming downstream resources. The semaphore-based
concurrency cap ensures at most `concurrency` tasks run at the same time.
"""

import asyncio
from dataclasses import dataclass
from typing import Awaitable, Callable, List, Optional


@dataclass
class TaskResult:
    """Result of a single task execution.

    Attributes:
        index: Position of the task in the original input list.
        ok: True if the task completed without error or timeout.
        value: Return value of the task callable, if successful.
        error: Error message string, if the task failed or timed out.
    """

    index: int
    ok: bool
    value: Optional[object] = None
    error: Optional[str] = None


async def run_tasks(
    tasks: List[Callable[[], Awaitable]],
    concurrency: int = 5,
    timeout_sec: Optional[float] = None,
) -> List[TaskResult]:
    """Execute tasks with concurrency cap. Returns results in input order.

    Args:
        tasks: List of zero-argument async callables to execute.
        concurrency: Maximum number of tasks allowed to run simultaneously.
        timeout_sec: Per-task timeout in seconds. None means no timeout.

    Returns:
        List of TaskResult objects, one per input task, in original order.
        Tasks that raise an exception are returned with ok=False and the
        exception message in the error field.
    """
    sem = asyncio.Semaphore(concurrency)
    results: List[Optional[TaskResult]] = [None] * len(tasks)

    async def _run(i: int, task_fn: Callable[[], Awaitable]) -> None:
        """Acquire semaphore, run one task, store result at index i."""
        async with sem:
            try:
                if timeout_sec is not None:
                    val = await asyncio.wait_for(task_fn(), timeout=timeout_sec)
                else:
                    val = await task_fn()
                results[i] = TaskResult(index=i, ok=True, value=val)
            except asyncio.TimeoutError:
                results[i] = TaskResult(index=i, ok=False, error="timeout")
            except Exception as e:
                results[i] = TaskResult(index=i, ok=False, error=str(e))

    await asyncio.gather(*(_run(i, t) for i, t in enumerate(tasks)))
    return [r for r in results if r is not None]
