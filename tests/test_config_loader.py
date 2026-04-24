"""Tests for config_loader.load_config — baseline + env override happy paths.

These tests cover: valid YAML loads, missing-file error, missing-required-key
error, and simple TASKR_* env var overrides (top-level string, nested two-level,
int coercion). Case-sensitivity of bool coercion and underscore-in-key collision
are not covered here.
"""

import os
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


def test_env_override_top_level_string(tmp_path, monkeypatch):
    """TASKR_APP_NAME env var overrides config['app_name']."""
    path = _write_yaml(tmp_path, {"app_name": "original", "version": "1.0"})
    monkeypatch.setenv("TASKR_APP_NAME", "overridden")
    config = load_config(path)
    assert config["app_name"] == "overridden"


def test_env_override_nested_two_levels(tmp_path, monkeypatch):
    """TASKR_DB_HOST sets config['db']['host'] via nested key path."""
    path = _write_yaml(tmp_path, {"app_name": "myapp", "version": "1.0",
                                   "db": {"host": "localhost", "port": 5432}})
    monkeypatch.setenv("TASKR_DB_HOST", "prod-db.internal")
    config = load_config(path)
    assert config["db"]["host"] == "prod-db.internal"


def test_env_override_int_coercion(tmp_path, monkeypatch):
    """TASKR_PORT env var is coerced to int when the value is a plain integer."""
    path = _write_yaml(tmp_path, {"app_name": "myapp", "version": "1.0",
                                   "port": 8080})
    monkeypatch.setenv("TASKR_PORT", "9090")
    config = load_config(path)
    assert config["port"] == 9090
    assert isinstance(config["port"], int)
