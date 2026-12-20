"""Use an authorized Local Tuya BLE session. Do not copy its credentials."""
from homeassistant.exceptions import ConfigEntryNotReady


def find_entry(hass, address):
    for entry in hass.config_entries.async_entries("tuya_ble"):
        if entry.data.get("address", "").upper() == address:
            return entry.entry_id
    return None


def attach(hass, entry, hub):
    key = entry.options["transport_entry"]
    if find_entry(hass, hub.address) != key:
        raise ConfigEntryNotReady("Missing Local Tuya BLE entry for this address")
    data = hass.data.get("tuya_ble", {}).get(key)
    device = getattr(data, "device", None)
    if not device or not hasattr(device, "set_multiple_values"):
        raise ConfigEntryNotReady("Local Tuya BLE session is not ready")
    hub.transport = device
    entry.async_on_unload(device.register_callback(hub.report))
    entry.async_on_unload(device.register_disconnected_callback(hub.async_update_listeners))
    entry.async_on_unload(device.register_connected_callback(hub.async_update_listeners))
    current = [dp for n in range(1, 256) if (dp := device.datapoints[n]) is not None]
    if current:
        hub.report(current)
