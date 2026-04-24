"""Basic happy-path tests for config_loader.load_config.

These tests cover the valid-YAML path, missing-file error, and missing-required-key
error. Type coercion edge cases and env-var overrides are not covered here.
"""

from pathlib import Path

import pytest
import yaml

from src.config_loader import ConfigError, load_config


def _write_yaml(tmp_path: Path, data: dict) -> Path:
    """Write a dict as YAML to a temp file and return its path."""
    p = tmp_path / "config.yaml"
    p.write_text(yaml.dump(data), encoding="utf-8")
    return p


def test_load_valid_config(tmp_path):
    """A well-formed YAML file with required keys loads without error."""
    path = _write_yaml(tmp_path, {"app_name": "myapp", "version": "1.0.0"})
    config = load_config(path)
    assert config["app_name"] == "myapp"
    assert config["version"] == "1.0.0"


def test_missing_file_raises(tmp_path):
    """ConfigError is raised when the file does not exist."""
    with pytest.raises(ConfigError, match="not found"):
        load_config(tmp_path / "nonexistent.yaml")


def test_missing_required_key_raises(tmp_path):
    """ConfigError is raised when a required key is absent from the config."""
    path = _write_yaml(tmp_path, {"app_name": "myapp"})  # 'version' missing
    with pytest.raises(ConfigError, match="missing required keys"):
        load_config(path)


def test_non_mapping_raises(tmp_path):
    """ConfigError is raised when the top-level YAML value is not a dict."""
    p = tmp_path / "config.yaml"
    p.write_text("- item1\n- item2\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="mapping"):
        load_config(p)
