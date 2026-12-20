"""Validated panel operations and per-controller scene storage."""

import asyncio

import voluptuous as vol
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import service
from homeassistant.helpers.storage import Store

from .datapoints import PRESETS, encode_diy, encode_palette
from .profile import DOMAIN

NAME = vol.All(str, vol.Strip, vol.Length(min=1, max=48))
SCHEMAS = {
    "studio": {
        vol.Required("action"): vol.In(
            [
                "favorite",
                "keep_eyes",
                "save_playlist",
                "delete_playlist",
                "select_playlist",
                "start",
                "stop",
                "music",
                "tune",
                "restore",
            ]
        ),
        vol.Optional("name"): NAME,
        vol.Optional("value"): vol.Any(dict, bool),
    },
    "apply": {vol.Required("design"): dict},
    "save": {vol.Required("name"): NAME, vol.Required("design"): dict},
    "delete": {vol.Required("name"): NAME},
    "cycle": {
        vol.Required("names"): vol.All([NAME], vol.Length(min=1, max=3), vol.Unique())
    },
}


def register(hass):
    for action, schema in SCHEMAS.items():
        service.async_register_platform_entity_service(
            hass,
            DOMAIN,
            action,
            entity_domain="light",
            schema=schema,
            func=f"async_kosmos_{action}",
        )


def validate(design):
    """Accept the two known layouts, with no arbitrary DP access."""
    try:
        if set(design) == {"palette"}:
            encode_palette(design["palette"])
            return
        encode_diy(design)
        for index, row in enumerate(design["records"]):
            if (
                row["single"] > 1
                or row["direction"] > 1
                or not 1 <= row["brightness"] <= 100
                or not 1 <= row["speed"] <= 100
                or row["mode"] > (5 if index == 3 else 35)
                or row["mode2"] > 31
            ):
                raise ValueError
    except (ValueError, TypeError) as exc:
        raise HomeAssistantError("Invalid KOSMOS palette or channel settings") from exc


class Library:
    def __init__(self, hass, entry_id):
        self.store = Store(hass, 1, f"{DOMAIN}.{entry_id}")
        self.lock = asyncio.Lock()
        self.designs = {}

    async def load(self):
        self.designs = await self.store.async_load() or {}

    async def change(self, name, design):
        async with self.lock:
            updated = self.designs.copy()
            if design is None:
                if name not in updated:
                    raise HomeAssistantError("Unknown saved design")
                del updated[name]
            else:
                if name in PRESETS:
                    raise HomeAssistantError(
                        "Choose a name other than a factory effect"
                    )
                validate(design)
                updated[name] = design
                if len(updated) > 32:
                    raise HomeAssistantError("Library full (32 designs)")
            await self.store.async_save(updated)
            self.designs = updated
