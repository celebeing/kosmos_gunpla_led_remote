"""One optional sidebar page shared by native KOSMOS entries."""
import asyncio
import json
import logging
from pathlib import Path

from .profile import DOMAIN

_LOGGER = logging.getLogger(__name__)
PATH = "kosmos-ble"
URL = "/kosmos_ble/panel.js"


def _version():
    return json.loads(Path(__file__).with_name("manifest.json").read_text())["version"]


async def register(hass, entry):
    if "frontend" not in hass.config.components:
        return
    from homeassistant.components import frontend, panel_custom
    from homeassistant.components.http import StaticPathConfig

    state = hass.data.setdefault(DOMAIN + "_panel", {
        "lock": asyncio.Lock(), "entries": set(), "static": False,
    })
    async with state["lock"]:
        if not state["entries"]:
            if frontend.async_panel_exists(hass, PATH):
                _LOGGER.warning("Sidebar path %s is already taken", PATH)
                return
            # HA can reconnect without a page reload. Both the module map
            # and the custom element registry survive inside the old tab.
            version = await hass.async_add_executor_job(_version)
            tag = "kosmos-ble-panel-" + version.replace(".", "-")
            if not state["static"]:
                await hass.http.async_register_static_paths([
                    StaticPathConfig(URL, str(Path(__file__).with_name("panel.js")), False),
                    StaticPathConfig("/kosmos_ble/previews.json",
                                     str(Path(__file__).with_name("previews.json")), False),
                ])
                state["static"] = True
            await panel_custom.async_register_panel(
                hass, frontend_url_path=PATH, webcomponent_name=tag,
                sidebar_title="KOSMOS", sidebar_icon="mdi:lightbulb-group",
                module_url=f"{URL}?v={version}", embed_iframe=False, trust_external=False,
            )
        state["entries"].add(entry.entry_id)

    def remove():
        state["entries"].discard(entry.entry_id)
        if not state["entries"]:
            frontend.async_remove_panel(hass, PATH)

    entry.async_on_unload(remove)
