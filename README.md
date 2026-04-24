# PR Review Playground

Workshop sandbox for the PR Review Automator task. Contains synthetic Python code and open PRs for pairs to practice reviewing. Comments posted here during workshop sessions are expected and temporary.

## Purpose

This repository exists solely as a write-safe target for the PR Review Automator workshop task. The code is intentionally simple and contains known review-worthy patterns — the goal is to give attendees a real PR to post comments against without touching any production or third-party repository.

## Structure

```
src/
  task_runner.py     — async task runner with concurrency cap
  config_loader.py   — YAML config loader with validation
  retry.py           — (feature branch) exponential backoff wrapper
  env_overrides.py   — (feature branch) env var override support
tests/
  test_task_runner.py
  test_config_loader.py
```

## Branches

- `main` — baseline scaffold
- `fix/race-condition-retry` — PR #1 target: retry + concurrency controls
- `feat/config-env-overrides` — PR #2 target: env var overrides for config loader

## Notes

Maintainer resets branches between cohorts. Not a real codebase — do not import.

Task pack at [internal workshop distribution].
