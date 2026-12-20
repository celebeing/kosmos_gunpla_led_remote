"""Common state and command handling for K-SF controls."""

import asyncio

from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .datapoints import BY_ID

TYPES = {0: "DT_RAW", 1: "DT_BOOL", 2: "DT_VALUE", 4: "DT_ENUM"}


class Control(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, hub, role, fields):
        super().__init__(hub)
        self._attr_device_info = hub.device_info
        self._attr_unique_id = f"{hub.address}_{role}"
        self.fields = fields
        self.role = role

    @property
    def available(self):
        hub = self.coordinator
        if not hub.transport.is_connected:
            return False
        for key, expected in self.fields.items():
            actual = hub.types.get(key)
            if actual is None and hub.credentials_available is True:
                continue
            if actual != expected:
                return False
        return True

    @property
    def assumed_state(self):
        hub = self.coordinator
        return any(key in hub.assumed or key not in hub.values for key in self.fields)

    @property
    def extra_state_attributes(self):
        if (
            not self.coordinator.credentials_available
            or not self.coordinator.config_entry.options.get("sidebar", True)
        ):
            return {}
        return {
            "kosmos_group": self.coordinator.config_entry.entry_id,
            "kosmos_role": self.role,
        }

    async def _write(self, changes):
        hub = self.coordinator
        async with hub.lock:
            await self._write_locked(changes)

    async def _write_locked(self, changes):
        hub = self.coordinator
        if not self.available:
            raise HomeAssistantError(
                "KOSMOS disconnected or incompatible datapoint type"
            )
        try:
            async with asyncio.timeout(30):
                if hub.credentials_available is True:
                    await hub.transport.set_multiple_values(changes)
                    return
                before = hub.timestamps.copy()
                await hub.transport.set_multiple_values(changes)
                await self._wait_for_report(changes, before)
        except TimeoutError as exc:
            raise HomeAssistantError("KOSMOS timeout. No retry sent.") from exc
        except (ValueError, ConnectionError) as exc:
            raise HomeAssistantError("KOSMOS write failed") from exc

    async def _wait_for_report(self, changes, before):
        hub = self.coordinator
        confirmed = asyncio.Event()

        def check():
            if all(
                hub.timestamps.get(k) != before.get(k) and hub.values.get(k) == v
                for k, v in changes.items()
            ):
                confirmed.set()

        unsubscribe = hub.async_add_listener(check)
        try:
            check()
            if not confirmed.is_set():
                await hub.transport.update()
            await confirmed.wait()
        finally:
            unsubscribe()


class Datapoint(Control):
    def __init__(self, hub, key, name, icon):
        field = BY_ID[key]
        super().__init__(hub, field.alias, {key: TYPES[field.kind]})
        if key != 107:
            self._attr_entity_registry_enabled_default = False
            self._attr_entity_category = EntityCategory.CONFIG
        self.field = field
        self._attr_name = name
        self._attr_icon = icon

    @property
    def value(self):
        return self.coordinator.values.get(self.field.id)

    async def set_value(self, value):
        self.field.encode(value)
        hub = self.coordinator
        key = self.field.id
        async with hub.lock:
            await self._write_locked({key: value})
            if hub.credentials_available is True and hub.values.get(key) == value:
                if key in (2, 102, 104, 110):
                    hub.memory.cancel()
                await hub.memory.remember(hub.memory.last.control(key, value))
                if key == 107:
                    hub.memory.studio.player.pause(hub.lamp, value)
                hub.async_update_listeners()


class StudioControl(Control):
    """Home Assistant control backed by the same scene as the sidebar."""

    def __init__(self, hub, role, name, icon):
        super().__init__(hub, role, {})
        self._attr_name = name
        self._attr_icon = icon

    @property
    def records(self):
        from .studio import current_scene

        scene = current_scene(self.coordinator)
        return scene["records"] if scene else None

    @property
    def available(self):
        hub = self.coordinator
        if self.role in ("speed", "eyes", "eye_level"):
            return bool(
                super().available
                and hub.values.get(1)
                and not hub.memory.pending
                and self.records
            )
        return super().available

    @property
    def assumed_state(self):
        return (
            self.role in ("speed", "eyes", "eye_level")
            and 105 in self.coordinator.assumed
        )

    async def tune(self, value):
        await self.coordinator.lamp.async_kosmos_studio(
            "tune", value={self.role: value}
        )
