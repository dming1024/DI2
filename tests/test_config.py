"""Tests for ConfigManager."""
from pathlib import Path
from unittest.mock import MagicMock
from core.config import ConfigManager, Config, ConfigError


CONFIG_DIR = Path(__file__).parent.parent / "configs"


def test_load_all_yaml_files():
    cm = ConfigManager()
    raw = cm.load(CONFIG_DIR)
    assert "global" in raw
    assert "workflow" in raw
    assert "plugins" in raw
    assert "logging" in raw
    assert "cache" in raw


def test_deep_merge():
    cm = ConfigManager()
    base = {"a": 1, "b": {"x": 2, "y": 3}}
    override = {"b": {"y": 99}, "c": 4}
    result = cm.merge(base, override)
    assert result == {"a": 1, "b": {"x": 2, "y": 99}, "c": 4}


def test_resolve_detects_unregistered_plugin():
    cm = ConfigManager()
    config = cm.load(CONFIG_DIR)
    config["plugins"]["stages"]["screening"]["plugin_id"] = "graphdta"
    mock_pm = MagicMock()
    mock_pm.registry = {}
    try:
        cm.resolve(config, mock_pm)
        assert False, "Should have raised ConfigError"
    except ConfigError:
        pass  # Expected


def test_freeze_returns_immutable_config():
    cm = ConfigManager()
    config = cm.load(CONFIG_DIR)
    frozen = cm.freeze(config)
    assert isinstance(frozen, Config)


def test_freeze_prevents_mutation():
    cm = ConfigManager()
    config = cm.load(CONFIG_DIR)
    frozen = cm.freeze(config)
    try:
        frozen["new_key"] = "value"
        assert False, "Should be frozen"
    except (TypeError, AttributeError):
        pass


def test_user_override_is_preserved():
    cm = ConfigManager()
    config = cm.load(CONFIG_DIR)
    override = {"global": {"work_dir": "/custom/path"}}
    merged = cm.merge(config, override)
    frozen = cm.freeze(merged)
    assert frozen["global"]["work_dir"] == "/custom/path"
