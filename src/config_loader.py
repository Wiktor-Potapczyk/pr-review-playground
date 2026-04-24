"""Load YAML config with basic validation and optional env var overrides.

Provides a single entry-point function, `load_config`, that reads a YAML file
from disk, checks that it's a top-level mapping, verifies required keys are
present, and applies any TASKR_* environment variable overrides via
`env_overrides.apply_env_overrides`.

Raises `ConfigError` (a subclass of Exception) on any validation failure
so callers can distinguish config problems from other IO errors.
"""

from pathlib import Path
from typing import Any, Dict

import yaml

from src.env_overrides import apply_env_overrides


class ConfigError(Exception):
    """Raised when a config file is missing, malformed, or fails validation."""


def load_config(path: Path) -> Dict[str, Any]:
    """Load a YAML config file, validate required keys, then apply env overrides.

    Env overrides are applied after validation so that TASKR_* vars can
    augment or override values in the validated config without affecting
    the required-key check (required keys must be present in the YAML itself).

    Args:
        path: Filesystem path to the YAML file.

    Returns:
        Parsed and env-overridden config as a plain dict.

    Raises:
        ConfigError: If the file doesn't exist, isn't a YAML mapping, or is
            missing required top-level keys.
    """
    if not path.exists():
        raise ConfigError(f"config file not found: {path}")

    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    if not isinstance(data, dict):
        raise ConfigError("config must be a YAML mapping at top level")

    required = ("app_name", "version")
    missing = [k for k in required if k not in data]
    if missing:
        raise ConfigError(f"missing required keys: {missing}")

    apply_env_overrides(data)
    return data


def get_str(config: Dict[str, Any], key: str, default: str = "") -> str:
    """Return config[key] as a string, or default if the key is absent.

    Useful for optional string fields where the caller doesn't want to
    handle KeyError.
    """
    return str(config.get(key, default))


def get_int(config: Dict[str, Any], key: str, default: int = 0) -> int:
    """Return config[key] coerced to int, or default if absent or not castable."""
    try:
        return int(config.get(key, default))
    except (ValueError, TypeError):
        return default
