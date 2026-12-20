"""KOSMOS BLE via the HA Bluetooth manager."""
import asyncio
from homeassistant.components import bluetooth
from homeassistant.const import Platform
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection
import logging

from . import editor
from .playback import Memory
from .profile import DOMAIN, NAME, Profile, validate_services

_LOGGER = logging.getLogger(__name__)


async def async_setup(hass, config):
    editor.register(hass)
    return True


async def async_remove_entry(hass, entry):
    await editor.Library(hass, entry.entry_id).store.async_remove()
    memory = Memory(hass, entry.entry_id)
    await memory.store.async_remove()
    await memory.studio.store.async_remove()


class Hub(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        super().__init__(hass, _LOGGER, name=DOMAIN, config_entry=entry)
        self.address = entry.data["address"]
        self.device_info = DeviceInfo(
            identifiers={(DOMAIN, self.address)},
            connections={(CONNECTION_BLUETOOTH, self.address)},
            manufacturer="KOSMOS", model="Strike Freedom", name=NAME)
        self.lock = asyncio.Lock()
        self.gatt = None
        self.profile = Profile(**entry.options["profile"]) if entry.options.get("profile") else None
        self.library = editor.Library(hass, entry.entry_id)
        self.memory = Memory(hass, entry.entry_id)
        self.assumed = set()
        self.credentials_available = False
        self.values = {}
        self.types = {}
        self.timestamps = {}
        self.transport = None
        self.data = bluetooth.async_last_service_info(hass, self.address, True)

    @callback
    def advertisement(self, info, change):
        self.async_set_updated_data(info)

    def report(self, points):
        for point in points:
            if point.timestamp == self.timestamps.get(point.id) and not point.changed_by_device:
                continue
            self.timestamps[point.id] = point.timestamp
            self.types[point.id] = point.type.name
            self.values[point.id] = point.value
        self.async_update_listeners()

    async def probe(self):
        async with self.lock:
            if self.transport is not None:
                await self.transport.update()
                return
            device = bluetooth.async_ble_device_from_address(self.hass, self.address, True)
            if device is None:
                raise HomeAssistantError("No connectable KOSMOS advertisement")
            try:
                async with asyncio.timeout(45):
                    client = await establish_connection(
                        BleakClientWithServiceCache, device, NAME, max_attempts=2,
                        use_services_cache=False)
                    try:
                        self.gatt = validate_services(client.services)
                    finally:
                        await client.disconnect()
            except Exception as exc:
                self.gatt = False
                raise HomeAssistantError(f"KOSMOS GATT: {type(exc).__name__}") from exc
            finally:
                self.async_update_listeners()
            if not self.gatt:
                raise HomeAssistantError("Unexpected KOSMOS service layout")


async def async_setup_entry(hass, entry):
    hub = entry.runtime_data = Hub(hass, entry)
    entry.async_on_unload(bluetooth.async_register_callback(
        hass, hub.advertisement, bluetooth.BluetoothCallbackMatcher(address=hub.address, connectable=True),
        bluetooth.BluetoothScanningMode.PASSIVE))
    from .native import Native, load_credentials
    path = hass.config.path(DOMAIN, hub.address.replace(":", "").lower() + ".json")
    credentials = await hass.async_add_executor_job(load_credentials, path, hub.address)
    hub.credentials_available = credentials is not None
    if credentials:
        await hub.library.load()
        await hub.memory.load()
        entry.async_on_unload(hub.memory.cancel)
        hub.profile = Profile(power=1, brightness=3, low=10, high=1000)
        hub.transport = Native(hub, credentials)
        hub.task = entry.async_create_background_task(hass, hub.transport.run(), "KOSMOS BLE")
    elif entry.options.get("transport_entry"):
        from .transport import attach
        attach(hass, entry, hub)
    entry.async_on_unload(entry.add_update_listener(_reload))
    await hass.config_entries.async_forward_entry_setups(entry, platforms(hub))
    if hub.credentials_available and entry.options.get("sidebar", True):
        from . import panel
        try:
            await panel.register(hass, entry)
        except Exception:
            _LOGGER.exception("Cannot register KOSMOS sidebar panel")
    return True


def platforms(hub):
    result = [Platform.SENSOR, Platform.BUTTON]
    if hub.profile and hub.transport:
        result.append(Platform.LIGHT)
    if hub.credentials_available:
        result.extend((Platform.NUMBER, Platform.SELECT, Platform.SWITCH))
    return result


async def _reload(hass, entry):
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, platforms(entry.runtime_data))
