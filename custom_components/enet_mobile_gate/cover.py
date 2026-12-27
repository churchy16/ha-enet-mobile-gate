"""eNet blinds, mapped from closed percentage to HA open percentage.

Channels marked as push-button actuators (e.g. Gira Funkbus) are driven by long
and short presses instead of positions and have no state feedback.
"""

from homeassistant.components.cover import (
    ATTR_POSITION,
    CoverDeviceClass,
    CoverEntity,
    CoverEntityFeature,
)

from .client import level
from .entity import GatewayEntity


async def async_setup_entry(hass, entry, async_add_entities):
    c = entry.runtime_data
    async_add_entities(GatewayCover(c, i) for i in c.items if i["TYPE"].upper() == "JALOUSIE")


class GatewayCover(GatewayEntity, CoverEntity):
    _attr_device_class = CoverDeviceClass.SHUTTER

    @property
    def supported_features(self):
        if self.is_pushbutton:
            return CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE | CoverEntityFeature.STOP
        return CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE | CoverEntityFeature.SET_POSITION

    @property
    def assumed_state(self):
        return self.is_pushbutton

    @property
    def invert_position(self):
        return self.coordinator.config_entry.data.get("invert_cover_position", True)

    @property
    def current_cover_position(self):
        if self.is_pushbutton:
            return None
        value = level(self.state_data)
        if value is None:
            return None
        return 100 - value if self.invert_position else value

    @property
    def is_closed(self):
        pos = self.current_cover_position
        return pos == 0 if pos is not None else None

    async def async_open_cover(self, **kwargs):
        if self.is_pushbutton:
            await self.pushbutton_call("long_press", True)
            return
        await self.async_set_cover_position(**{ATTR_POSITION: 100})

    async def async_close_cover(self, **kwargs):
        if self.is_pushbutton:
            await self.pushbutton_call("long_press", False)
            return
        await self.async_set_cover_position(**{ATTR_POSITION: 0})

    async def async_stop_cover(self, **kwargs):
        if self.is_pushbutton:
            await self.pushbutton_call("stop")

    async def async_set_cover_position(self, **kwargs):
        position = kwargs[ATTR_POSITION]
        await self.send("VALUE_BLINDS", 100 - position if self.invert_position else position)
