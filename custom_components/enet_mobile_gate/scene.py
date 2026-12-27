"""Gateway scenes. Exposed disabled by default, including empty scene slots.

Scenes can be switched off completely in the integration options.
"""

from homeassistant.components.scene import Scene
from homeassistant.helpers import entity_registry as er

from .const import import_scenes
from .entity import GatewayEntity


async def async_setup_entry(hass, entry, async_add_entities):
    if not import_scenes(entry):
        # Remove scene entities created while the option was enabled.
        registry = er.async_get(hass)
        for registered in er.async_entries_for_config_entry(registry, entry.entry_id):
            if registered.domain == "scene":
                registry.async_remove(registered.entity_id)
        return
    c = entry.runtime_data
    async_add_entities(
        GatewayScene(c, i) for i in c.project["ITEMS"] if i.get("TYPE", "").upper() == "SCENE"
    )


class GatewayScene(GatewayEntity, Scene):
    _attr_entity_registry_enabled_default = False

    async def async_activate(self, **kwargs):
        await self.send("ON")
