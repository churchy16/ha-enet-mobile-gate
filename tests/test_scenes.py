"""Scenes can be switched off in the integration options."""

from types import SimpleNamespace
from unittest.mock import Mock, patch

from custom_components.enet_mobile_gate import scene

PROJECT = {
    "ITEMS": [
        {"NUMBER": 0, "NAME": "Szene 1", "TYPE": "Scene"},
        {"NUMBER": 41, "NAME": "Alles Aus", "TYPE": "Scene"},
        {"NUMBER": 16, "NAME": "SchlaZi", "TYPE": "Jalousie"},
    ]
}


def entry(options):
    coordinator = SimpleNamespace(
        gateway_device_id="gw",
        config_entry=SimpleNamespace(unique_id="test", data={}, options=options),
        project=PROJECT,
    )
    return SimpleNamespace(entry_id="e1", options=options, runtime_data=coordinator)


async def test_scenes_imported_by_default():
    added = []
    await scene.async_setup_entry(Mock(), entry({}), lambda ents: added.extend(ents))
    assert [e.number for e in added] == [0, 41]


async def test_scenes_disabled_removes_existing():
    registry = Mock()
    existing = [
        SimpleNamespace(domain="scene", entity_id="scene.szene_1"),
        SimpleNamespace(domain="cover", entity_id="cover.schlazi"),
    ]
    added = []
    with (
        patch.object(scene.er, "async_get", return_value=registry),
        patch.object(scene.er, "async_entries_for_config_entry", return_value=existing),
    ):
        await scene.async_setup_entry(
            Mock(), entry({"import_scenes": False}), lambda ents: added.extend(ents)
        )
    assert added == []
    registry.async_remove.assert_called_once_with("scene.szene_1")
