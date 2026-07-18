"""PluginManager — plugin discovery, registration, and lifecycle management.

Plugins are discovered from the plugins/ directory tree, registered
by class, and instantiated on demand via get(). The registry stores
PluginMeta (metadata only) until a plugin is actually needed.
"""
from __future__ import annotations

import importlib
import inspect
import sys
from pathlib import Path
from typing import Type

from core.plugin import BasePlugin, PluginMeta


class PluginError(Exception):
    """Plugin discovery, registration, or execution error."""


class PluginManager:
    """Manages the full plugin lifecycle.

    Usage:
        pm = PluginManager()
        pm.discover(plugin_dir)      # Find all BasePlugin subclasses
        for meta in pm.discovered:
            pm.register(meta.cls)    # Register each
        plugin = pm.get("screening", "graphdta")  # Instantiate + initialize
    """

    def __init__(self) -> None:
        self._registry: dict[str, dict[str, PluginMeta]] = {}
        # {plugin_type: {plugin_id: PluginMeta}}

    # -- Discovery --

    def discover(self, plugin_dir: Path) -> list[PluginMeta]:
        """Scan plugin_dir for BasePlugin subclasses and return their metadata.

        Does NOT register them. The caller must call register() for each.
        """
        discovered: list[PluginMeta] = []
        if not plugin_dir.exists():
            raise PluginError(f"Plugin directory not found: {plugin_dir}")

        for category_dir in sorted(plugin_dir.iterdir()):
            if not category_dir.is_dir() or category_dir.name.startswith("_"):
                continue
            category = category_dir.name
            for plugin_pkg in sorted(category_dir.iterdir()):
                if not plugin_pkg.is_dir() or plugin_pkg.name.startswith("_"):
                    continue
                init_file = plugin_pkg / "__init__.py"
                if not init_file.exists():
                    continue

                # Build module path for import
                relative = plugin_pkg.relative_to(Path.cwd())
                module_path = ".".join(relative.parts)

                try:
                    module = importlib.import_module(module_path)
                except ImportError as e:
                    raise PluginError(
                        f"Failed to import plugin at {plugin_pkg}: {e}"
                    ) from e

                for name, obj in inspect.getmembers(module, inspect.isclass):
                    if not issubclass(obj, BasePlugin) or obj is BasePlugin:
                        continue
                    if not obj.plugin_id:
                        continue
                    meta = PluginMeta(
                        plugin_id=obj.plugin_id,
                        plugin_name=obj.plugin_name,
                        plugin_version=obj.plugin_version,
                        plugin_type=obj.plugin_type,
                        supported_inputs=list(obj.supported_inputs),
                        supported_outputs=list(obj.supported_outputs),
                        cls=obj,
                    )
                    discovered.append(meta)

        return discovered

    # -- Registration --

    def register(self, plugin_cls: Type[BasePlugin]) -> None:
        """Register a plugin class in the registry.

        Raises PluginError on duplicate or incomplete metadata.
        """
        for attr in ("plugin_id", "plugin_name", "plugin_version", "plugin_type"):
            if not getattr(plugin_cls, attr, ""):
                raise PluginError(
                    f"Plugin {plugin_cls.__name__} is missing required "
                    f"class attribute '{attr}'"
                )

        plugin_type = plugin_cls.plugin_type
        plugin_id = plugin_cls.plugin_id

        meta = PluginMeta(
            plugin_id=plugin_id,
            plugin_name=plugin_cls.plugin_name,
            plugin_version=plugin_cls.plugin_version,
            plugin_type=plugin_type,
            supported_inputs=list(getattr(plugin_cls, "supported_inputs", [])),
            supported_outputs=list(getattr(plugin_cls, "supported_outputs", [])),
            cls=plugin_cls,
        )

        self._registry.setdefault(plugin_type, {})
        if plugin_id in self._registry[plugin_type]:
            raise PluginError(
                f"Duplicate plugin_id '{plugin_id}' for type '{plugin_type}'"
            )
        self._registry[plugin_type][plugin_id] = meta

    # -- Lookup & Instantiation --

    def get(self, plugin_type: str, plugin_id: str) -> BasePlugin:
        """Instantiate a plugin by type and id."""
        if plugin_type not in self._registry:
            raise PluginError(f"No plugins registered for type '{plugin_type}'")
        if plugin_id not in self._registry[plugin_type]:
            raise PluginError(
                f"Plugin '{plugin_id}' not registered for type '{plugin_type}'"
            )
        plugin_cls = self._registry[plugin_type][plugin_id].cls
        return plugin_cls()

    def list_by_type(self, plugin_type: str) -> list[PluginMeta]:
        """List all registered plugins for a given type."""
        if plugin_type not in self._registry:
            return []
        return list(self._registry[plugin_type].values())

    def validate(self, plugin: BasePlugin, input: "PluginInput") -> bool:
        """Delegate to plugin.validate()."""
        return plugin.validate(input)

    @property
    def registry(self) -> dict[str, dict[str, PluginMeta]]:
        """Full registry: {plugin_type: {plugin_id: PluginMeta}}."""
        return dict(self._registry)
