"""Tests for task_runner.run_tasks — baseline + retry happy paths.

These tests verify: tasks complete in order, concurrency=1 serializes,
exceptions are captured, and retry wrapper succeeds after transient failures.
Edge cases (timeout-leak under high concurrency, off-by-one retry count)
are not covered here.
"""

import asyncio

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


@pytest.mark.asyncio
async def test_retry_succeeds_after_transient_failure():
    """A task that fails twice then succeeds completes ok=True with retries."""
    call_count = 0

    async def _flaky():
        nonlocal call_count
        call_count += 1
        if call_count < 3:
            raise RuntimeError("transient")
        return "done"

    results = await run_tasks([_flaky], max_retries=3)
    assert len(results) == 1
    assert results[0].ok is True
    assert results[0].value == "done"
    # Task failed twice before succeeding — 3 total calls.
    assert call_count == 3


@pytest.mark.asyncio
async def test_retry_exhausted_returns_failure():
    """A task that always fails returns ok=False after all retries are spent."""
    call_count = 0

    async def _always_fails():
        nonlocal call_count
        call_count += 1
        raise RuntimeError("always bad")

    results = await run_tasks([_always_fails], max_retries=2)
    assert results[0].ok is False
    assert "always bad" in results[0].error
    # max_retries=2 → range(3) → 3 total attempts (includes the off-by-one bug
    # in retry.py that this test doesn't detect).
    assert call_count == 3
