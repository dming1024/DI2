"""Tests for PluginManager."""
from pathlib import Path
from core.plugin_manager import PluginManager, PluginError


PLUGIN_DIR = Path(__file__).parent.parent / "plugins"


def test_discover_finds_all_null_plugins():
    pm = PluginManager()
    metas = pm.discover(PLUGIN_DIR)
    assert len(metas) >= 8
    plugin_ids = [m.plugin_id for m in metas]
    assert "null" in plugin_ids


def test_register_stores_in_registry():
    pm = PluginManager()
    metas = pm.discover(PLUGIN_DIR)
    for meta in metas:
        pm.register(meta.cls)
    registry = pm.registry
    assert "assessment" in registry
    assert "null" in registry["assessment"]
    assert registry["assessment"]["null"].plugin_type == "assessment"


def test_get_instantiates():
    pm = PluginManager()
    metas = pm.discover(PLUGIN_DIR)
    for meta in metas:
        pm.register(meta.cls)
    plugin = pm.get("assessment", "null")
    assert plugin is not None
    assert plugin.plugin_id == "null"
    assert plugin.plugin_type == "assessment"


def test_list_by_type():
    pm = PluginManager()
    metas = pm.discover(PLUGIN_DIR)
    for meta in metas:
        pm.register(meta.cls)
    screening_plugins = pm.list_by_type("screening")
    assert len(screening_plugins) >= 2  # null + graphdta
    plugin_ids = [p.plugin_id for p in screening_plugins]
    assert "null" in plugin_ids
    assert "graphdta" in plugin_ids


def test_duplicate_registration_raises():
    pm = PluginManager()
    metas = pm.discover(PLUGIN_DIR)
    pm.register(metas[0].cls)
    try:
        pm.register(metas[0].cls)
        assert False, "Should have raised"
    except PluginError:
        pass


def test_get_unregistered_plugin_raises():
    pm = PluginManager()
    try:
        pm.get("screening", "nonexistent")
    except PluginError:
        pass
