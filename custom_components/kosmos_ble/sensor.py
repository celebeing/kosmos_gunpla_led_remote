from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import SIGNAL_STRENGTH_DECIBELS_MILLIWATT, EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity


async def async_setup_entry(hass, entry, async_add_entities):
    hub = entry.runtime_data
    async_add_entities(
        [Signal(hub)] + ([Link(hub)] if hub.credentials_available else [])
    )


class Signal(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = SIGNAL_STRENGTH_DECIBELS_MILLIWATT
    _attr_name = "Last signal"

    def __init__(self, hub):
        super().__init__(hub)
        self._attr_device_info = hub.device_info
        self._attr_unique_id = f"{hub.address}_rssi"

    @property
    def native_value(self):
        info = self.coordinator.data
        return info.rssi if info else None

    @property
    def extra_state_attributes(self):
        hub = self.coordinator
        return {
            "source": hub.data.source if hub.data else None,
            "last_gatt_check": hub.gatt,
            "reported_types": dict(hub.types),
        }


class Link(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _attr_name = "BLE connection"
    _attr_icon = "mdi:bluetooth"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, hub):
        super().__init__(hub)
        self._attr_device_info = hub.device_info
        self._attr_unique_id = f"{hub.address}_connection"

    @property
    def native_value(self):
        return (
            "connected" if self.coordinator.transport.is_connected else "reconnecting"
        )

    @property
    def extra_state_attributes(self):
        hub = self.coordinator
        if not hub.config_entry.options.get("sidebar", True):
            return {}
        return {
            "kosmos_group": hub.config_entry.entry_id,
            "kosmos_role": "connection",
            "kosmos_light": getattr(getattr(hub, "lamp", None), "entity_id", None),
        }
