"""Config flow e options flow do Correios Tracker."""
from __future__ import annotations

from typing import Any

import aiohttp
import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from . import get_packages
from .const import (
    CONF_API_KEY,
    CONF_DESCRIPTION,
    CONF_PACKAGES,
    CONF_SCAN_INTERVAL,
    CONF_TRACKING_CODE,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
    MAX_UPDATE_INTERVAL,
    MIN_UPDATE_INTERVAL,
    TRACKING_REGEX,
)
from .coordinator import InvalidApiKey, async_track

INTERVAL_VALIDATOR = vol.All(
    vol.Coerce(int), vol.Range(min=MIN_UPDATE_INTERVAL, max=MAX_UPDATE_INTERVAL)
)


class CorreiosTrackerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Configuração inicial: pede apenas a chave de API."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        errors: dict[str, str] = {}
        if user_input is not None:
            api_key = user_input[CONF_API_KEY].strip()
            try:
                await async_track(self.hass, api_key, "AA000000000BR")
            except InvalidApiKey:
                errors["base"] = "invalid_api_key"
            except (aiohttp.ClientError, TimeoutError, ValueError):
                errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(
                    title="Correios Tracker",
                    data={CONF_API_KEY: api_key},
                    options={CONF_PACKAGES: []},
                )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_API_KEY): str}),
            errors=errors,
            description_placeholders={"url": "https://labs.wonca.com.br"},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return CorreiosTrackerOptionsFlow()


class CorreiosTrackerOptionsFlow(OptionsFlow):
    """Adicionar, editar e remover pacotes."""

    def __init__(self) -> None:
        self._packages: list[dict[str, Any]] = []
        self._edit_code: str | None = None

    def _package_choices(self) -> dict[str, str]:
        return {
            p[CONF_TRACKING_CODE]: f"{p.get(CONF_DESCRIPTION) or p[CONF_TRACKING_CODE]} "
            f"({p[CONF_TRACKING_CODE]})"
            for p in self._packages
        }

    def _save(self) -> ConfigFlowResult:
        return self.async_create_entry(
            data={**self.config_entry.options, CONF_PACKAGES: self._packages}
        )

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        self._packages = get_packages(self.config_entry)
        menu = ["add"]
        if self._packages:
            menu += ["edit", "remove"]
        return self.async_show_menu(
            step_id="init",
            menu_options=menu,
            description_placeholders={"count": str(len(self._packages))},
        )

    async def async_step_add(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            code = user_input[CONF_TRACKING_CODE].strip().upper()
            if not TRACKING_REGEX.match(code):
                errors[CONF_TRACKING_CODE] = "invalid_format"
            elif any(p[CONF_TRACKING_CODE] == code for p in self._packages):
                errors[CONF_TRACKING_CODE] = "already_exists"
            else:
                self._packages.append(
                    {
                        CONF_TRACKING_CODE: code,
                        CONF_DESCRIPTION: (user_input.get(CONF_DESCRIPTION) or "").strip()
                        or code,
                        CONF_SCAN_INTERVAL: user_input[CONF_SCAN_INTERVAL],
                    }
                )
                return self._save()

        return self.async_show_form(
            step_id="add",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_TRACKING_CODE): str,
                    vol.Optional(CONF_DESCRIPTION, default=""): str,
                    vol.Optional(
                        CONF_SCAN_INTERVAL, default=DEFAULT_UPDATE_INTERVAL
                    ): INTERVAL_VALIDATOR,
                }
            ),
            errors=errors,
        )

    async def async_step_edit(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if not self._packages:
            return self.async_abort(reason="no_packages")
        if user_input is not None:
            self._edit_code = user_input["edit_code"]
            return await self.async_step_edit_form()

        return self.async_show_form(
            step_id="edit",
            data_schema=vol.Schema({vol.Required("edit_code"): self._selector()}),
        )

    async def async_step_edit_form(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        pkg = next(p for p in self._packages if p[CONF_TRACKING_CODE] == self._edit_code)

        if user_input is not None:
            pkg[CONF_DESCRIPTION] = (
                user_input.get(CONF_DESCRIPTION) or ""
            ).strip() or pkg[CONF_TRACKING_CODE]
            pkg[CONF_SCAN_INTERVAL] = user_input[CONF_SCAN_INTERVAL]
            return self._save()

        return self.async_show_form(
            step_id="edit_form",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_DESCRIPTION, default=pkg.get(CONF_DESCRIPTION, "")
                    ): str,
                    vol.Optional(
                        CONF_SCAN_INTERVAL,
                        default=pkg.get(CONF_SCAN_INTERVAL, DEFAULT_UPDATE_INTERVAL),
                    ): INTERVAL_VALIDATOR,
                }
            ),
            description_placeholders={"code": pkg[CONF_TRACKING_CODE]},
        )

    async def async_step_remove(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if not self._packages:
            return self.async_abort(reason="no_packages")
        if user_input is not None:
            code = user_input["remove_code"]
            self._packages = [p for p in self._packages if p[CONF_TRACKING_CODE] != code]
            return self._save()

        return self.async_show_form(
            step_id="remove",
            data_schema=vol.Schema({vol.Required("remove_code"): self._selector()}),
        )

    def _selector(self) -> SelectSelector:
        return SelectSelector(
            SelectSelectorConfig(
                options=[
                    {"value": code, "label": label}
                    for code, label in self._package_choices().items()
                ],
                mode=SelectSelectorMode.DROPDOWN,
            )
        )
