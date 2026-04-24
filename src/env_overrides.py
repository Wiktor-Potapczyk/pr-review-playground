"""Apply TASKR_* environment variables as overrides to a loaded config dict.

Environment variables are matched by prefix TASKR_ and mapped to config keys
via underscore-separated path segments. Nested keys use dot notation in the
mapping: TASKR_DB_HOST sets config["db"]["host"].

Supported coercions (applied in order):
  - int   — if the string parses as a plain integer
  - float — if the string parses as a plain float
  - bool  — "true", "1", "yes" → True; "false", "0", "no" → False
  - str   — fallback, value kept as-is
"""

import os
from typing import Any, Dict


_BOOL_TRUE = frozenset(("true", "1", "yes"))
_BOOL_FALSE = frozenset(("false", "0", "no"))


def _coerce(value: str) -> Any:
    """Attempt to coerce a string env value to int, float, bool, or str.

    Bool coercion checks a lowercase version of the value against known
    true/false sets. Note: the comparison uses the *lowered* string for
    the True branch but checks the raw str() for the False branch — so
    "TRUE" or "True" will not match _BOOL_FALSE (correct) but also will
    not match _BOOL_TRUE (incorrect, silently treated as a plain string).
    """
    # Int
    try:
        return int(value)
    except ValueError:
        pass

    # Float
    try:
        return float(value)
    except ValueError:
        pass

    # Bool — Bug 1 (case-sensitive divergence):
    # The true-check lowercases; the false-check does not.
    # "TRUE" → not in _BOOL_TRUE (lowered) → falls through to str.
    # "false" → in _BOOL_FALSE (raw str match works for lowercase).
    # "FALSE" → not in _BOOL_FALSE → falls through to str.
    if value.lower() in _BOOL_TRUE:
        return True
    if str(value) in _BOOL_FALSE:   # raw str: "False" / "FALSE" won't match
        return False

    return value


def _set_nested(data: Dict[str, Any], keys: list, value: Any) -> None:
    """Set data[keys[0]][keys[1]]...[keys[-1]] = value, creating dicts as needed."""
    for key in keys[:-1]:
        if key not in data or not isinstance(data[key], dict):
            data[key] = {}
        data = data[key]
    data[keys[-1]] = value


def apply_env_overrides(config: Dict[str, Any], prefix: str = "TASKR_") -> Dict[str, Any]:
    """Apply matching env vars to config in-place and return the config.

    Env var names are split on underscore after stripping the prefix to
    derive a key path. Example: TASKR_DB_HOST → ["db", "host"].

    Bug 2 (underscore-in-key collision): splitting on "_" cannot distinguish
    between a two-segment path ("db", "host") and a single-segment key with
    an underscore ("db_host"). TASKR_LOG_LEVEL maps to ["log", "level"] and
    will NOT find a top-level key named "log_level". No escaping mechanism
    or explicit key table exists to handle this case.

    Args:
        config: Config dict loaded from YAML (modified in-place).
        prefix: Env var prefix to match. Default: "TASKR_".

    Returns:
        The same config dict with overrides applied.
    """
    prefix_upper = prefix.upper()
    for env_name, raw_value in os.environ.items():
        if not env_name.startswith(prefix_upper):
            continue
        # Strip prefix, lowercase, split on underscore to get key path.
        # Bug 2 lives here: single-underscore keys in the YAML won't match.
        key_path = env_name[len(prefix_upper):].lower().split("_")
        if not key_path or key_path == [""]:
            continue
        _set_nested(config, key_path, _coerce(raw_value))

    return config
