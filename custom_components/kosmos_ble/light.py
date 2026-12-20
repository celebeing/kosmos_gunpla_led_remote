"""Power and brightness for the complete kit."""

import logging
import time
from dataclasses import replace

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_EFFECT,
    ATTR_RGB_COLOR,
    ColorMode,
    LightEntity,
    LightEntityFeature,
)
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later

from .datapoints import PRESETS, encode_diy, encode_palette
from .editor import validate
from .entity import Control
from .playback import DEFAULT_STARTUP_SECONDS
from .studio import EYES, ROW, current_scene, scene_from

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([StrikeFreedom(entry.runtime_data)])


class StrikeFreedom(Control, LightEntity):
    _attr_has_entity_name = True
    _attr_name = None
    _unrecorded_attributes = frozenset(
        {
            "kosmos_designs",
            "kosmos_studio",
            "kosmos_last",
            "kosmos_scene",
            "kosmos_palette",
            "kosmos_cycle",
        }
    )

    def __init__(self, hub):
        super().__init__(hub, "light", hub.profile.types)
        self.mapping = hub.profile
        self._attr_color_mode = (
            ColorMode.BRIGHTNESS if self.mapping.brightness else ColorMode.ONOFF
        )
        self._attr_supported_color_modes = {self._attr_color_mode}
        self.native = hub.credentials_available is True
        if self.native:
            self._attr_color_mode = ColorMode.RGB
            self._attr_supported_color_modes = {ColorMode.RGB}
            hub.lamp = self
        self._previous_power = None
        self.effects = PRESETS if self.native else self.mapping.effects
        if self.effects:
            self._attr_supported_features = LightEntityFeature.EFFECT

    @callback
    def _handle_coordinator_update(self):
        hub = self.coordinator
        previous = self._previous_power
        self._previous_power = self.is_on if self.available else None
        # A first snapshot after BLE login is not a physical power transition.
        if (
            self.native
            and previous is False
            and self._previous_power is True
            and 1 not in hub.assumed
            and not hub.lock.locked()
            and hub.memory.last.field
            and hub.memory.pending is None
        ):
            self._schedule_restore()
        super()._handle_coordinator_update()

    @property
    def assumed_state(self):
        if not self.native:
            return super().assumed_state
        hub = self.coordinator
        return (
            self.is_on is None or 1 in hub.assumed or (self.is_on and 3 in hub.assumed)
        )

    @property
    def effect_list(self):
        if self.native:
            return list(
                dict.fromkeys(
                    [
                        *self.coordinator.memory.studio.data["favorites"],
                        *PRESETS,
                        *self.coordinator.library.designs,
                    ]
                )
            )
        return list(self.effects) or None

    @property
    def extra_state_attributes(self):
        attrs = super().extra_state_attributes
        if self.native:
            attrs["kosmos_designs"] = self.coordinator.library.designs
            last = self.coordinator.memory.last
            hub = self.coordinator
            studio = hub.memory.studio
            attrs.update(
                kosmos_studio=studio.data,
                kosmos_position=studio.player.position,
                kosmos_error=studio.player.error,
                kosmos_until=hub.memory.start_until,
                kosmos_active=last.field
                if last.field and hub.values.get(last.field) == last.adjusted()
                else None,
                kosmos_paused=hub.values.get(107, last.paused),
                kosmos_auto=hub.values.get(110, False),
                kosmos_mode=hub.values.get(2),
                kosmos_music=hub.values.get(102),
                kosmos_sensitivity=hub.values.get(108, last.sensitivity),
            )
            if last.field == 105 and current_scene(hub) is None:
                attrs["kosmos_active"] = None
            if last.field in (103, 105):
                attrs["kosmos_last"] = {
                    "field": last.field,
                    "source": last.source,
                    "name": last.name,
                }
            if last.master is not None:
                attrs["kosmos_master"] = last.master
            if (
                self.is_on
                and last.field
                and hub.values.get(last.field) == last.adjusted()
            ):
                if last.field == 105:
                    attrs["kosmos_playback"] = "Custom animation"
                elif last.field == 103:
                    attrs["kosmos_playback"] = "Wing zones"
            if self.effect:
                attrs["kosmos_effect_assumed"] = (
                    104 if 104 in hub.values else last.field
                ) in hub.assumed
            if last.field == 106 and hub.values.get(106) == last.adjusted():
                signatures = {}
                for name, design in hub.library.designs.items():
                    if "records" in design:
                        signatures.setdefault(encode_diy(design)[1:], []).append(name)
                raw = bytes.fromhex(last.source)
                slots = []
                for i in range(0, len(raw), 37):
                    matches = signatures.get(raw[i + 1 : i + 37], [])
                    slots.append(matches[0] if len(matches) == 1 else None)
                attrs["kosmos_cycle"] = slots
            attrs["kosmos_starting"] = self.coordinator.memory.pending is not None
            for key, label in ((103, "palette"), (105, "scene")):
                if raw := self.coordinator.values.get(key):
                    if key == last.field and raw == last.adjusted():
                        raw = last.source
                    attrs["kosmos_" + label] = raw
        return attrs

    @property
    def is_on(self):
        return self.coordinator.values.get(self.mapping.power)

    @property
    def brightness(self):
        if self.native:
            last = self.coordinator.memory.last
            if last.field in (105, 106):
                return last.master or 255
            if last.master is not None and 3 not in self.coordinator.values:
                return last.master
        return self.mapping.decode_brightness(
            self.coordinator.values.get(self.mapping.brightness)
        )

    @property
    def effect(self):
        hub = self.coordinator
        if self.native:
            if (
                not self.is_on
                or hub.memory.pending is not None
                or hub.values.get(110)
                or hub.values.get(2) == "music"
            ):
                return None
            last = hub.memory.last
            if (
                last.name in hub.library.designs
                and 104 not in hub.values
                and hub.values.get(last.field) == last.adjusted()
            ):
                return last.name
        value = hub.values.get(104 if self.native else self.mapping.scene)
        return next(
            (name for name, code in self.effects.items() if code == value), None
        )

    @property
    def rgb_color(self):
        if not self.native:
            return None
        scene = current_scene(self.coordinator)
        if scene:
            right, left = scene["records"][1:3]
            if (
                right["single"]
                and left["single"]
                and right["mode"] == left["mode"] == 0
                and right["rgb"] == left["rgb"]
            ):
                return tuple(bytes.fromhex(right["rgb"]))
        return None

    def selection(self, name):
        hub = self.coordinator
        if name in hub.library.designs:
            return self._design(hub.library.designs[name], name)
        if name in PRESETS:
            return hub.memory.last.choose(104, PRESETS[name])
        raise HomeAssistantError("Unknown KOSMOS effect")

    def solid(self, color):
        hub = self.coordinator
        last = hub.memory.last
        scene = scene_from(last.source if last.field == 105 else hub.values.get(105))
        if not scene:
            scene = {"id": 0, "records": [ROW.copy() for _ in range(4)]}
            if eyes := hub.memory.studio.data["eyes"]:
                scene["records"][3] = eyes
        for row in scene["records"][1:3]:
            row.update(
                single=1, mode=0, mode2=0, brightness=100, rgb=bytes(color).hex()
            )
        return self._design(scene)

    async def async_kosmos_studio(self, action, name=None, value=None):
        self._library()
        hub = self.coordinator
        studio = hub.memory.studio
        async with hub.lock:
            if action == "restore":
                if hub.memory.last.field not in (103, 105):
                    raise HomeAssistantError("No previous design")
                await self._play(hub.memory.last)
            elif action == "stop":
                studio.player.stop()
                hub.async_update_listeners()
            elif action == "start":
                if name:
                    await studio.edit(hub, "select_playlist", name, None)
                studio.player.stop()
                await studio.player.step(self)
            elif action == "music":
                if not isinstance(value, dict):
                    raise HomeAssistantError("Choose a music pattern")
                pattern, sensitivity = value.get("pattern"), value.get("sensitivity")
                if not (
                    type(pattern) is int
                    and 1 <= pattern <= 6
                    and type(sensitivity) is int
                    and 1 <= sensitivity <= 100
                ):
                    raise HomeAssistantError("Invalid music settings")
                await self._play(
                    replace(
                        hub.memory.last.choose(102, pattern), sensitivity=sensitivity
                    )
                )
            elif action == "tune":
                scene = current_scene(hub)
                if not scene or not self.is_on or hub.memory.pending:
                    raise HomeAssistantError("Play a custom animation first")
                if (
                    not isinstance(value, dict)
                    or not value
                    or value.keys() - {"speed", "eyes", "eye_level"}
                ):
                    raise HomeAssistantError("Invalid animation settings")
                for key, n in value.items():
                    if type(n) is not int or not (
                        0 <= n < len(EYES) if key == "eyes" else 1 <= n <= 100
                    ):
                        raise HomeAssistantError("Invalid control level")
                    if key == "speed":
                        for row in scene["records"][1:3]:
                            row["speed"] = n
                    else:
                        scene["records"][3].update(
                            single=1, **{"mode" if key == "eyes" else "brightness": n}
                        )
                state = replace(self._design(scene), paused=hub.memory.last.paused)
                await self._write_locked({105: state.adjusted()})
                if hub.values.get(105) != state.adjusted():
                    raise HomeAssistantError(
                        "Controller did not accept the requested adjustment"
                    )
                await self._remember(state)
            else:
                await studio.edit(hub, action, name, value)

    async def async_turn_on(self, **kwargs):
        color = kwargs.get(ATTR_RGB_COLOR)
        effect = kwargs.get(ATTR_EFFECT)
        level = kwargs.get(ATTR_BRIGHTNESS)
        if not self.native:
            await self._write(self.mapping.encode(True, level, effect))
            return
        if level == 0:
            await self.async_turn_off()
            return
        hub = self.coordinator
        async with hub.lock:
            state = hub.memory.last
            if color is not None:
                if effect is not None:
                    raise HomeAssistantError("Choose a color or an effect")
                state = self.solid(color)
            elif effect is not None:
                state = self.selection(effect)
            if level is not None:
                if type(level) is not int or not 1 <= level <= 255:
                    raise HomeAssistantError("Invalid master brightness")
                state = replace(state, master=level)
            if effect is not None or color is not None:
                await self._play(state)
            elif hub.memory.pending is not None:
                await self._remember(state)
            elif self.is_on is not True:
                if not state.field:
                    await self._play(state)
                    return
                await self._write_locked({1: True})
                if self.is_on is True:
                    await self._remember(state)
                    self._schedule_restore()
                    hub.async_update_listeners()
            elif level is not None:
                if (state.field == 105 and current_scene(hub) is not None) or (
                    state.field == 106
                    and hub.values.get(106) == hub.memory.last.adjusted()
                ):
                    await self._write_locked({state.field: state.adjusted()})
                else:
                    await self._write_locked({3: self.mapping.encode(True, level)[3]})
                await self._remember(state)

    def _schedule_restore(self):
        hub = self.coordinator
        hub.memory.cancel()
        delay = hub.config_entry.options.get("startup_seconds", DEFAULT_STARTUP_SECONDS)
        session = hub.transport.session

        async def restore(_now):
            async with hub.lock:
                if hub.memory.pending is not cancel:
                    return
                hub.memory.pending = None
                hub.memory.start_until = None
                try:
                    if (
                        self.available
                        and self.is_on
                        and hub.transport.session is session
                    ):
                        await self._play(hub.memory.last)
                except HomeAssistantError as exc:
                    _LOGGER.warning("Unable to resume KOSMOS playback: %s", exc)
                finally:
                    hub.async_update_listeners()

        cancel = async_call_later(hub.hass, delay, restore)
        hub.memory.pending = cancel
        hub.memory.start_until = time.time() + delay

    async def _remember(self, state):
        memory = self.coordinator.memory
        if state.field == 105:
            await memory.studio.update(eyes=scene_from(state.source)["records"][3])
        await memory.remember(state)
        self.coordinator.async_update_listeners()

    async def _play(self, state, *, playlist=False):
        """Under the hub lock, power up before restoring one complete selection."""
        hub = self.coordinator
        key = state.field
        if key == 104 and hub.types.get(104, "DT_VALUE") != "DT_VALUE":
            raise HomeAssistantError("Unavailable KOSMOS preset")
        hub.memory.cancel(playlist=playlist)
        prefs = hub.memory.studio.data
        if key == 105 and prefs["keep_eyes"] and prefs["eyes"]:
            scene = scene_from(state.source)
            scene["records"][3] = prefs["eyes"]
            state = replace(state, source=encode_diy(scene).hex())
        if self.is_on is not True:
            # Keep ordinary power-only requests as a single transaction.
            await self._write_locked(
                self.mapping.encode(True, None if key else state.master)
            )
            if self.is_on is not True:
                return
        if hub.values.get(110):
            await self._write_locked({110: False})
        if hub.values.get(107):
            await self._write_locked({107: False})
        if hub.values.get(2) == "music" and key not in (102, 105):
            await self._write_locked({2: "scene"})
        stamp = hub.timestamps.get(104)
        if key == 105:
            await self._write_locked({105: state.adjusted()})
            if self.is_on is not True:
                return
            await self._write_locked({2: "scene"})
        elif key == 106:
            await self._write_locked({106: state.adjusted()})
            if self.is_on is not True:
                return
            await self._write_locked({110: True})
        elif key:
            changes = {key: state.source}
            if key == 102:
                changes[2] = "music"
                if state.sensitivity is not None:
                    changes[108] = state.sensitivity
            if state.master is not None:
                changes[3] = self.mapping.encode(True, state.master)[3]
            await self._write_locked(changes)
        if state.paused:
            await self._write_locked({107: True})
        if key and key != 104 and hub.timestamps.get(104) == stamp:
            hub.values.pop(104, None)
            hub.assumed.discard(104)
        if key and hub.values.get(key) != state.adjusted():
            raise HomeAssistantError("Controller did not accept the requested playback")
        await self._remember(state)

    async def async_turn_off(self, **kwargs):
        async with self.coordinator.lock:
            if self.native:
                self.coordinator.memory.cancel()
            await self._write_locked(self.mapping.encode(False))

    def _library(self):
        if not self.native:
            raise HomeAssistantError("The editor requires a native KOSMOS session")
        return self.coordinator.library

    async def _edit_library(self, name, design):
        async with self.coordinator.lock:
            studio = self.coordinator.memory.studio
            if design is None and any(
                item["name"] == name
                for spec in studio.data["playlists"].values()
                for item in spec["items"]
            ):
                raise HomeAssistantError("Remove this design from playlists first")
            await self._library().change(name, design)
            if design is None and name in studio.data["favorites"]:
                await studio.update(
                    favorites=[n for n in studio.data["favorites"] if n != name]
                )
            last = self.coordinator.memory.last
            if last.name == name:
                await self._remember(replace(last, name=None))
            else:
                self.coordinator.async_update_listeners()

    async def async_kosmos_save(self, name, design):
        await self._edit_library(name, design)

    async def async_kosmos_delete(self, name):
        await self._edit_library(name, None)

    def _design(self, design, name=None):
        validate(design)
        last = self.coordinator.memory.last
        if "palette" in design:
            return last.choose(103, encode_palette(design["palette"]).hex(), name)
        return last.choose(105, encode_diy(design).hex(), name)

    async def async_kosmos_apply(self, design):
        self._library()
        async with self.coordinator.lock:
            await self._play(self._design(design))

    async def async_kosmos_cycle(self, names):
        async with self.coordinator.lock:
            designs = self._library().designs
            if any(
                name not in designs or "records" not in designs[name] for name in names
            ):
                raise HomeAssistantError("Choose saved animations for the cycle")
            payload = bytearray()
            for index, name in enumerate(names, 1):
                validate(designs[name])
                payload.extend(encode_diy(dict(designs[name], id=index)))
            await self._play(self.coordinator.memory.last.choose(106, payload.hex()))
