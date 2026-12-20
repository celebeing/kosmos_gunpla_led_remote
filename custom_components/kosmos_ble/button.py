from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from .entity import Datapoint


async def async_setup_entry(hass, entry, async_add_entities):
    hub = entry.runtime_data
    entities = [Probe(hub)]
    if hub.credentials_available:
        entities.append(Refresh(hub, 109, "Refresh", "mdi:refresh"))
    async_add_entities(entities)


class Probe(ButtonEntity):
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_name = "Read status"
    _attr_icon = "mdi:bluetooth-connect"

    def __init__(self, hub):
        self.hub = hub
        self._attr_device_info = hub.device_info
        self._attr_unique_id = f"{hub.address}_probe"

    async def async_press(self):
        await self.hub.probe()


class Refresh(Datapoint, ButtonEntity):
    @property
    def assumed_state(self):
        return False

    async def async_press(self):
        await self.set_value(True)
