"""Per-controller studio preferences and HA-owned playlist timers."""

import asyncio
import logging
import random
import time

import voluptuous as vol
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.storage import Store

from .datapoints import PRESETS, unpack_panel
from .profile import DOMAIN

_LOGGER = logging.getLogger(__name__)
EYES = ("Steady", "Breathing", "Eye Startup", "Shooting", "Nozzle 1", "Nozzle 2")
TITLE = vol.All(str, vol.Strip, vol.Length(min=1, max=48))
LIST = vol.Schema(
    {
        vol.Required("items"): vol.All(
            [
                {
                    vol.Required("name"): TITLE,
                    vol.Required("seconds"): vol.All(int, vol.Range(min=1, max=86400)),
                }
            ],
            vol.Length(min=1),
        ),
        vol.Required("repeat"): bool,
        vol.Required("shuffle"): bool,
    }
)
ROW = {
    "single": 0,
    "mode": 0,
    "direction": 0,
    "speed": 50,
    "brightness": 100,
    "rgb": "ff0000",
    "mode2": 0,
}


def scene_from(raw):
    if isinstance(raw, str) and len(raw) == 74:
        return unpack_panel(105, bytes.fromhex(raw))
    return None


def current_scene(hub):
    last = hub.memory.last
    if (
        last.field != 105
        or hub.values.get(104) is not None
        or hub.values.get(2) == "music"
    ):
        return None
    if hub.values.get(105) != last.adjusted():
        return None
    return scene_from(last.source)


class Studio:
    def __init__(self, hass, entry_id):
        self.store = Store(hass, 1, f"{DOMAIN}.studio.{entry_id}")
        self.data = {
            "favorites": [],
            "playlists": {},
            "selected": None,
            "keep_eyes": False,
            "eyes": None,
        }
        self.player = Player()

    async def load(self):
        self.data.update(await self.store.async_load() or {})

    async def update(self, **fields):
        data = {**self.data, **fields}
        if data != self.data:
            await self.store.async_save(data)
            self.data = data

    async def edit(self, hub, action, name, value):
        names = set(PRESETS) | set(hub.library.designs)
        lists = self.data["playlists"].copy()
        if action == "favorite" and name in names and type(value) is bool:
            favorites = [n for n in self.data["favorites"] if n != name]
            await self.update(favorites=favorites + ([name] if value else []))
        elif action == "keep_eyes" and type(value) is bool:
            scene = current_scene(hub)
            eyes = scene["records"][3] if scene else self.data["eyes"]
            await self.update(keep_eyes=value, eyes=eyes)
        elif action == "save_playlist" and name:
            try:
                playlist = LIST(value)
            except vol.Invalid as exc:
                raise HomeAssistantError("Invalid playlist or duration") from exc
            if any(row["name"] not in names for row in playlist["items"]):
                raise HomeAssistantError("Choose existing designs or presets")
            lists[name] = playlist
            await self.update(playlists=lists, selected=name)
            self.player.stop()
        elif action == "delete_playlist" and name in lists:
            del lists[name]
            selected = self.data["selected"]
            if selected == name:
                self.player.stop()
                selected = next(iter(lists), None)
            await self.update(playlists=lists, selected=selected)
        elif action == "select_playlist" and name in lists:
            if self.data["selected"] != name:
                self.player.stop()
                await self.update(selected=name)
        else:
            raise HomeAssistantError("Unknown studio selection")
        hub.async_update_listeners()


class Player:
    """Only one pending transition. Late callbacks cannot restart a stopped list."""

    def __init__(self):
        self.stop()

    def stop(self):
        if cancel := getattr(self, "cancel", None):
            cancel()
        self.cancel = None
        self.order = []
        self.position = None
        self.remaining = None
        self.deadline = None
        self.error = None

    @property
    def running(self):
        return self.position is not None

    def pause(self, lamp, paused):
        if not self.running:
            return
        if paused and self.cancel:
            self.remaining = max(0, self.deadline - time.monotonic())
            self.cancel()
            self.cancel = None
        elif not paused and self.remaining is not None:
            self.schedule(lamp, self.remaining)

    def schedule(self, lamp, seconds):
        hub = lamp.coordinator
        self.deadline = time.monotonic() + seconds
        self.remaining = None

        async def advance(_now):
            async with hub.lock:
                if self.cancel is not cancel:
                    return
                self.cancel = None
                if lamp.available and lamp.is_on:
                    try:
                        await self.step(lamp)
                    except (HomeAssistantError, ValueError) as exc:
                        _LOGGER.warning("Playlist stopped (%s)", type(exc).__name__)
                else:
                    self.stop()
                hub.async_update_listeners()

        cancel = async_call_later(hub.hass, seconds, advance)
        self.cancel = cancel

    async def step(self, lamp):
        hub = lamp.coordinator
        prefs = hub.memory.studio.data
        spec = prefs["playlists"].get(prefs["selected"])
        if not spec:
            raise HomeAssistantError("Select a playlist first")
        if not self.order:
            if self.running and not spec["repeat"]:
                self.stop()
                return
            self.order = list(reversed(range(len(spec["items"]))))
            if spec["shuffle"]:
                random.shuffle(self.order)
                if len(self.order) > 1 and self.order[-1] == self.position:
                    self.order[-1], self.order[0] = self.order[0], self.order[-1]
        self.position = self.order.pop()
        item = spec["items"][self.position]
        try:
            await lamp._play(lamp.selection(item["name"]), playlist=True)
            if self.running and lamp.available and lamp.is_on:
                self.schedule(lamp, item["seconds"])
            else:
                self.stop()
        except (Exception, asyncio.CancelledError):
            self.stop()
            self.error = "Playback interrupted"
            raise
        finally:
            hub.async_update_listeners()
