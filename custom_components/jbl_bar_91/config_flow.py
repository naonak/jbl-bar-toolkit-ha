"""Config flow: the bar's IP address (and remote port)."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .announce import (
    CONF_RESTORE,
    CONF_RESTORE_AFTER,
    CONF_SKIP_ON_TV,
    CONF_VOLUME,
    DEFAULT_RESTORE,
    DEFAULT_RESTORE_AFTER,
    DEFAULT_SKIP_ON_TV,
    DEFAULT_VOLUME,
    RESTORE_AFTER_MAX,
    VOLUME_MAX,
)
from .api import JblBarClient, JblBarError, JblBarForbidden, normalize_host
from .const import DOMAIN, SUPPORTED_MODEL


class JblBarOptionsFlow(OptionsFlow):
    """Announcements: what every sound played on the bar does by default."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        options = self.config_entry.options
        schema = vol.Schema({
            vol.Required(CONF_VOLUME, default=options.get(CONF_VOLUME, DEFAULT_VOLUME)): selector.NumberSelector(
                selector.NumberSelectorConfig(min=0, max=VOLUME_MAX, step=1, mode=selector.NumberSelectorMode.SLIDER)
            ),
            vol.Required(CONF_RESTORE, default=options.get(CONF_RESTORE, DEFAULT_RESTORE)): selector.BooleanSelector(),
            vol.Required(CONF_RESTORE_AFTER, default=options.get(CONF_RESTORE_AFTER, DEFAULT_RESTORE_AFTER)): selector.NumberSelector(
                selector.NumberSelectorConfig(min=0, max=RESTORE_AFTER_MAX, step=1, unit_of_measurement="s", mode=selector.NumberSelectorMode.BOX)
            ),
            vol.Required(CONF_SKIP_ON_TV, default=options.get(CONF_SKIP_ON_TV, DEFAULT_SKIP_ON_TV)): selector.BooleanSelector(),
        })
        return self.async_show_form(step_id="init", data_schema=schema)


class JblBarConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> JblBarOptionsFlow:
        return JblBarOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {}
        if user_input is not None:
            host = normalize_host(user_input[CONF_HOST])
            await self.async_set_unique_id(host)
            self._abort_if_unique_id_configured()
            client = JblBarClient(async_get_clientsession(self.hass), host)
            try:
                state = await client.get_state()
                model = await client.get_model()
            except JblBarForbidden:
                errors["base"] = "forbidden"
            except JblBarError:
                errors["base"] = "cannot_connect"
            else:
                if "power" not in state or "csrf" not in state:
                    errors["base"] = "not_remote"
                elif model not in (None, SUPPORTED_MODEL):
                    # Same toolkit server, another bar: its state and actions differ.
                    errors["base"] = "unsupported_model"
                    placeholders["model"] = model
                else:
                    return self.async_create_entry(title="JBL Bar 9.1", data={CONF_HOST: host})
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_HOST, default=(user_input or {}).get(CONF_HOST, "")): str}),
            errors=errors,
            description_placeholders=placeholders,
        )
