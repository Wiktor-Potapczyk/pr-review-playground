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

    Checks int and float first (narrowest types). Falls through to bool,
    then returns the raw string if nothing matches.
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

    # Bool — check against known true/false token sets.
    # Lowercase before checking the true set so "True" and "true" both match.
    if value.lower() in _BOOL_TRUE:
        return True
    if str(value) in _BOOL_FALSE:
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
        # Strip prefix, lowercase the remainder, split on underscore to derive
        # the nested key path into the config dict.
        key_path = env_name[len(prefix_upper):].lower().split("_")
        if not key_path or key_path == [""]:
            continue
        _set_nested(config, key_path, _coerce(raw_value))

    return config
