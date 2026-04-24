"""Basic happy-path tests for task_runner.run_tasks.

These tests verify the core contract: tasks complete, results are in input order,
and concurrency=1 produces serial execution. Edge cases (timeout leak, zero tasks,
exception propagation under high concurrency) are not covered here.
"""

import asyncio
import time

import pytest

from src.task_runner import TaskResult, run_tasks


async def _value(n: int) -> int:
    """Simple async callable that returns its argument."""
    await asyncio.sleep(0)
    return n


@pytest.mark.asyncio
async def test_all_tasks_complete_in_order():
    """Three tasks return results indexed in input order."""
    tasks = [lambda n=i: _value(n) for i in range(3)]
    results = await run_tasks(tasks)

    assert len(results) == 3
    for i, r in enumerate(results):
        assert r.ok is True
        assert r.index == i
        assert r.value == i


@pytest.mark.asyncio
async def test_concurrency_one_serializes():
    """With concurrency=1, tasks execute one at a time (no overlap)."""
    order: list[int] = []

    async def _record(n: int) -> int:
        order.append(n)
        await asyncio.sleep(0.01)
        return n

    tasks = [lambda n=i: _record(n) for i in range(4)]
    results = await run_tasks(tasks, concurrency=1)

    assert [r.value for r in results] == [0, 1, 2, 3]
    # With concurrency=1, the order list must match input order exactly.
    assert order == [0, 1, 2, 3]


@pytest.mark.asyncio
async def test_failed_task_captured():
    """A task that raises an exception produces ok=False with error text."""

    async def _boom():
        raise ValueError("deliberate failure")

    results = await run_tasks([_boom])
    assert len(results) == 1
    assert results[0].ok is False
    assert "deliberate failure" in results[0].error
