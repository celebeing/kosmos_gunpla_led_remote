import json
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.components import bluetooth
from homeassistant.core import callback

from .profile import DOMAIN, NAME, Profile, matches
from .transport import find_entry
from .playback import DEFAULT_STARTUP_SECONDS


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_bluetooth(self, discovery_info):
        if not matches(discovery_info):
            return self.async_abort(reason="not_supported")
        self.address = discovery_info.address.upper()
        await self.async_set_unique_id(self.address)
        self._abort_if_unique_id_configured()
        self.context["title_placeholders"] = {"name": NAME}
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title=NAME, data={"address": self.address})
        return self.async_show_form(step_id="confirm", data_schema=vol.Schema({}),
                                    description_placeholders={"address": self.address})

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            self.address = user_input["address"].upper()
            await self.async_set_unique_id(self.address)
            self._abort_if_unique_id_configured()
            return await self.async_step_confirm()
        choices = [info.address for info in bluetooth.async_discovered_service_info(self.hass, True)
                   if matches(info)]
        if not choices:
            return self.async_abort(reason="no_devices_found")
        return self.async_show_form(step_id="user", data_schema=vol.Schema({
            vol.Required("address"): vol.In(choices)}))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return Options()


class Options(config_entries.OptionsFlow):
    async def async_step_native(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(step_id="native", data_schema=vol.Schema({
            vol.Required("startup_seconds", default=self.config_entry.options.get(
                "startup_seconds", DEFAULT_STARTUP_SECONDS)): vol.All(vol.Coerce(int), vol.Range(min=0, max=120)),
            vol.Required("sidebar", default=self.config_entry.options.get("sidebar", True)): bool,
        }))

    async def async_step_init(self, user_input=None):
        old = self.config_entry.options
        if self.config_entry.runtime_data.credentials_available:
            return await self.async_step_native(user_input)
        errors = {}
        if user_input is not None:
            if not user_input["use_transport"]:
                return self.async_create_entry(data={})
            key = find_entry(self.hass, self.config_entry.data["address"])
            if key is None:
                errors["base"] = "no_transport"
            else:
                data = {"transport_entry": key}
                try:
                    if raw := user_input.get("profile", "").strip():
                        profile = json.loads(raw)
                        Profile(**profile)
                        data["profile"] = profile
                except (TypeError, ValueError):
                    errors["base"] = "invalid_profile"
                else:
                    return self.async_create_entry(data=data)
        return self.async_show_form(step_id="init", errors=errors, data_schema=vol.Schema({
            vol.Required("use_transport", default=bool(old.get("transport_entry"))): bool,
            vol.Optional("profile", default=json.dumps(old["profile"]) if old.get("profile") else ""): str,
        }))
