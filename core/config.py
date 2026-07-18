"""ConfigManager — five-stage lifecycle: Load → Merge → Resolve → Validate → Freeze.

Config is stored as nested dicts in the raw phases, then frozen into an
immutable Config object before workflow execution.
"""
from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import yaml


class ConfigError(Exception):
    """Configuration validation or loading error."""


class Config(dict):
    """A frozen (immutable) configuration object.

    Inherits from dict but blocks mutation via __setitem__ and __delitem__.
    Use ConfigManager.freeze() to create one.
    """

    _frozen: bool = False

    def __setitem__(self, key, value):
        if self._frozen:
            raise TypeError("Config is frozen and cannot be modified")
        super().__setitem__(key, value)

    def __delitem__(self, key):
        if self._frozen:
            raise TypeError("Config is frozen and cannot be modified")
        super().__delitem__(key)

    def freeze(self) -> None:
        """Make this Config immutable. Irreversible."""
        object.__setattr__(self, "_frozen", True)


class ConfigManager:
    """Manages the full configuration lifecycle.

    Load    — Read all YAML files from config_dir.
    Merge   — Deep-merge user overrides into the base config.
    Resolve — (placeholder) Map plugin_id → Plugin Class via PluginManager.
    Validate — Verify schema: named stages have registered plugins.
    Freeze  — Return an immutable Config object for the workflow run.
    """

    _FILE_KEYS = {
        "global.yaml": "global",
        "workflow.yaml": "workflow",
        "plugins.yaml": "plugins",
        "logging.yaml": "logging",
        "cache.yaml": "cache",
    }

    def load(self, config_dir: Path) -> dict[str, Any]:
        """Load all YAML configuration files from a directory.

        Returns a nested dict keyed by config layer name
        (global, workflow, plugins, logging, cache).
        """
        config: dict[str, Any] = {}
        for filename, key in self._FILE_KEYS.items():
            filepath = config_dir / filename
            if not filepath.exists():
                raise ConfigError(f"Configuration file not found: {filepath}")
            try:
                with open(filepath) as f:
                    config[key] = yaml.safe_load(f)
            except (OSError, yaml.YAMLError) as e:
                raise ConfigError(f"Failed to load {filepath}: {e}") from e
        return config

    def merge(self, base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
        """Deep-merge override into base. Override values win on conflict."""
        result = copy.deepcopy(base)
        self._deep_merge(result, override)
        return result

    def _deep_merge(self, base: dict, override: dict) -> None:
        for key, value in override.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                self._deep_merge(base[key], value)
            else:
                base[key] = value

    def resolve(
        self, config: dict[str, Any], plugin_manager: Any
    ) -> Config:
        """Resolve plugin_id references to registered plugin classes.

        Args:
            config: Raw configuration dict.
            plugin_manager: PluginManager instance (used for registry lookup).

        Returns:
            A new Config with plugin classes resolved (not frozen yet).
        """
        resolved = Config(copy.deepcopy(config))
        plugins_cfg = resolved.get("plugins", {})
        stages = plugins_cfg.get("stages", {})
        registry = plugin_manager.registry

        for stage_name, stage_cfg in stages.items():
            plugin_id = stage_cfg.get("plugin_id", "")
            if not plugin_id or plugin_id == "null":
                continue
            found = False
            for plugin_type, plugins in registry.items():
                if plugin_id in plugins:
                    found = True
                    break
            if not found and plugin_id != "null":
                raise ConfigError(
                    f"Stage '{stage_name}' references plugin_id '{plugin_id}' "
                    f"which is not registered in PluginManager"
                )
        return resolved

    def validate(self, config: Config) -> None:
        """Validate that all named stages have valid plugin references.

        Raises ConfigError on validation failure.
        """
        plugins_cfg = config.get("plugins", {})
        stages = plugins_cfg.get("stages", {})
        if not stages:
            raise ConfigError("plugins.yaml has no 'stages' section")
        for stage_name, stage_cfg in stages.items():
            if "plugin_id" not in stage_cfg:
                raise ConfigError(
                    f"Stage '{stage_name}' in plugins.yaml has no 'plugin_id' field"
                )

    def freeze(self, config: Config | dict[str, Any]) -> Config:
        """Freeze a Config object, making it immutable.

        If a plain dict is passed, it is wrapped in a Config first.
        """
        if not isinstance(config, Config):
            config = Config(config)
        config.freeze()
        return config
