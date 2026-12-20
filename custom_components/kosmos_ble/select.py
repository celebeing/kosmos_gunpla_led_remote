"""KOSMOS work mode."""

from typing import ClassVar

from homeassistant.components.select import SelectEntity

from .datapoints import MODES
from .entity import Datapoint, StudioControl
from .studio import EYES


async def async_setup_entry(hass, entry, async_add_entities):
    hub = entry.runtime_data
    async_add_entities(
        [
            Mode(hub, 2, "Mode", "mdi:palette"),
            Eyes(hub, "eyes", "Eye effect", "mdi:eye"),
            Playlist(hub, "playlist", "Playlist", "mdi:playlist-music"),
        ]
    )


class Mode(Datapoint, SelectEntity):
    _attr_options: ClassVar[list[str]] = list(MODES)

    @property
    def current_option(self):
        return self.value

    async def async_select_option(self, option):
        await self.set_value(option)


class Eyes(StudioControl, SelectEntity):
    _attr_options: ClassVar[list[str]] = list(EYES)

    @property
    def current_option(self):
        return EYES[self.records[3]["mode"]] if self.records else None

    async def async_select_option(self, option):
        await self.tune(EYES.index(option))


class Playlist(StudioControl, SelectEntity):
    @property
    def options(self):
        return list(self.coordinator.memory.studio.data["playlists"])

    @property
    def current_option(self):
        return self.coordinator.memory.studio.data["selected"]

    async def async_select_option(self, option):
        await self.coordinator.lamp.async_kosmos_studio("select_playlist", name=option)
