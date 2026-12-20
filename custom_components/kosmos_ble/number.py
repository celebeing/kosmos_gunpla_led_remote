"""Integer controls in controller wire units."""

from homeassistant.components.number import NumberEntity, NumberMode

from .entity import Datapoint, StudioControl

NUMBERS = (
    (104, "Preset", "mdi:animation-play", NumberMode.BOX),
    (102, "Music mode", "mdi:music", NumberMode.BOX),
    (108, "Microphone sensitivity", "mdi:microphone", NumberMode.SLIDER),
)


async def async_setup_entry(hass, entry, async_add_entities):
    hub = entry.runtime_data
    async_add_entities(
        [Setting(hub, *args) for args in NUMBERS]
        + [
            Level(hub, "speed", "Animation speed", "mdi:speedometer"),
            Level(hub, "eye_level", "Eye brightness", "mdi:eye"),
        ]
    )


class Setting(Datapoint, NumberEntity):
    _attr_native_step = 1

    def __init__(self, hub, key, name, icon, mode):
        super().__init__(hub, key, name, icon)
        self._attr_native_min_value = self.field.low
        self._attr_native_max_value = self.field.high
        self._attr_mode = mode

    @property
    def native_value(self):
        return self.value

    async def async_set_native_value(self, value):
        if not float(value).is_integer():
            raise ValueError("Expected a whole number")
        await self.set_value(int(value))


class Level(StudioControl, NumberEntity):
    _attr_native_min_value = 1
    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_native_unit_of_measurement = "%"
    _attr_mode = NumberMode.SLIDER

    @property
    def native_value(self):
        rows = self.records
        if rows:
            if self.role == "eye_level":
                return rows[3]["brightness"]
            if rows[1]["speed"] == rows[2]["speed"]:
                return rows[1]["speed"]
        return None

    async def async_set_native_value(self, value):
        await self.tune(round(value))
