"""KOSMOS animation switches."""

from homeassistant.components.switch import SwitchEntity

from .entity import Datapoint, StudioControl


async def async_setup_entry(hass, entry, async_add_entities):
    hub = entry.runtime_data
    async_add_entities(
        [
            PlayerSwitch(hub, "player", "Playlist playback", "mdi:playlist-play"),
            Toggle(hub, 107, "Pause animation", "mdi:pause"),
            Toggle(hub, 110, "Auto cycle", "mdi:repeat"),
        ]
    )


class Toggle(Datapoint, SwitchEntity):
    @property
    def is_on(self):
        return self.value

    async def async_turn_on(self, **kwargs):
        await self.set_value(True)

    async def async_turn_off(self, **kwargs):
        await self.set_value(False)


class PlayerSwitch(StudioControl, SwitchEntity):
    @property
    def is_on(self):
        return self.coordinator.memory.studio.player.running

    async def async_turn_on(self, **kwargs):
        if not self.is_on:
            await self.coordinator.lamp.async_kosmos_studio("start")

    async def async_turn_off(self, **kwargs):
        await self.coordinator.lamp.async_kosmos_studio("stop")
