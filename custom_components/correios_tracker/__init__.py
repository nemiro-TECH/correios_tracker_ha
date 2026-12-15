"""Correios Tracker — integração (backend) + cartão Lovelace (frontend)."""
from __future__ import annotations

import asyncio
import copy
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import voluptuous as vol
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.typing import ConfigType

from .const import (
    CARD_FILENAME,
    CARD_URL,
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
    VERSION,
)
from .coordinator import CorreiosDataCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR]

# Configuração apenas via UI
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

SERVICE_ADD_PACKAGE = "add_package"
SERVICE_REMOVE_PACKAGE = "remove_package"

ADD_PACKAGE_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_TRACKING_CODE): cv.string,
        vol.Optional(CONF_DESCRIPTION, default=""): cv.string,
        vol.Optional(CONF_SCAN_INTERVAL, default=DEFAULT_UPDATE_INTERVAL): vol.All(
            vol.Coerce(int), vol.Range(min=MIN_UPDATE_INTERVAL, max=MAX_UPDATE_INTERVAL)
        ),
    }
)
REMOVE_PACKAGE_SCHEMA = vol.Schema({vol.Required(CONF_TRACKING_CODE): cv.string})


@dataclass
class CorreiosRuntimeData:
    """Dados de execução guardados em entry.runtime_data."""

    coordinators: dict[str, CorreiosDataCoordinator]


type CorreiosConfigEntry = ConfigEntry[CorreiosRuntimeData]


def get_packages(entry: ConfigEntry) -> list[dict[str, Any]]:
    """Cópia profunda da lista de pacotes (options, com fallback para data)."""
    packages = entry.options.get(CONF_PACKAGES, entry.data.get(CONF_PACKAGES, []))
    return copy.deepcopy(list(packages))


def _get_entry(hass: HomeAssistant) -> ConfigEntry:
    entries = hass.config_entries.async_entries(DOMAIN)
    if not entries:
        raise ServiceValidationError("O Correios Tracker não está configurado.")
    return entries[0]


async def _async_register_frontend(hass: HomeAssistant) -> None:
    """Serve o cartão Lovelace e carrega-o automaticamente em todos os painéis."""
    card_path = Path(__file__).parent / "frontend" / CARD_FILENAME
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, str(card_path), cache_headers=False)]
    )
    # ?v= força o navegador a buscar a versão nova após uma atualização
    add_extra_js_url(hass, f"{CARD_URL}?v={VERSION}")


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Registra o cartão e os serviços uma única vez (sobrevivem a reloads)."""
    await _async_register_frontend(hass)

    async def handle_add_package(call: ServiceCall) -> None:
        entry = _get_entry(hass)
        code = call.data[CONF_TRACKING_CODE].upper().strip()
        if not TRACKING_REGEX.match(code):
            raise ServiceValidationError(
                f"Código inválido: {code}. Formatos aceitos: AA123456789BR ou TX..."
            )

        description = call.data.get(CONF_DESCRIPTION, "").strip() or code
        interval = call.data[CONF_SCAN_INTERVAL]

        packages = get_packages(entry)
        existing = next((p for p in packages if p[CONF_TRACKING_CODE] == code), None)
        if existing:
            existing[CONF_DESCRIPTION] = description
            existing[CONF_SCAN_INTERVAL] = interval
        else:
            packages.append(
                {
                    CONF_TRACKING_CODE: code,
                    CONF_DESCRIPTION: description,
                    CONF_SCAN_INTERVAL: interval,
                }
            )

        # A alteração das options dispara o reload (update_listener)
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_PACKAGES: packages}
        )
        _LOGGER.info("Pacote %s %s", code, "atualizado" if existing else "adicionado")

    async def handle_remove_package(call: ServiceCall) -> None:
        entry = _get_entry(hass)
        code = call.data[CONF_TRACKING_CODE].upper().strip()
        packages = get_packages(entry)
        remaining = [p for p in packages if p[CONF_TRACKING_CODE] != code]
        if len(remaining) == len(packages):
            raise ServiceValidationError(f"O pacote {code} não está sendo monitorado.")

        # O reload remove o dispositivo e as entidades órfãs
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_PACKAGES: remaining}
        )
        _LOGGER.info("Pacote %s removido", code)

    hass.services.async_register(
        DOMAIN, SERVICE_ADD_PACKAGE, handle_add_package, schema=ADD_PACKAGE_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_REMOVE_PACKAGE, handle_remove_package, schema=REMOVE_PACKAGE_SCHEMA
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: CorreiosConfigEntry) -> bool:
    """Cria um coordinator por pacote e carrega as plataformas."""
    api_key = entry.data[CONF_API_KEY]

    coordinators: dict[str, CorreiosDataCoordinator] = {}
    for pkg in get_packages(entry):
        code = pkg[CONF_TRACKING_CODE].upper().strip()
        coordinators[code] = CorreiosDataCoordinator(
            hass,
            entry,
            tracking_code=code,
            description=pkg.get(CONF_DESCRIPTION) or code,
            api_key=api_key,
            scan_interval=pkg.get(CONF_SCAN_INTERVAL, DEFAULT_UPDATE_INTERVAL),
        )

    # Atualização inicial em paralelo. Uma falha num pacote (ou na API) não
    # impede o carregamento da integração: a entidade fica indisponível e o
    # coordinator tenta novamente no próximo intervalo.
    await asyncio.gather(*(c.async_refresh() for c in coordinators.values()))

    entry.runtime_data = CorreiosRuntimeData(coordinators=coordinators)

    _async_remove_stale_devices(hass, entry, set(coordinators))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


def _async_remove_stale_devices(
    hass: HomeAssistant, entry: ConfigEntry, active_codes: set[str]
) -> None:
    """Remove dispositivos (e suas entidades) de pacotes que já não existem."""
    device_registry = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(device_registry, entry.entry_id):
        codes = {ident[1] for ident in device.identifiers if ident[0] == DOMAIN}
        if codes and not codes & active_codes:
            device_registry.async_update_device(
                device.id, remove_config_entry_id=entry.entry_id
            )


async def async_unload_entry(hass: HomeAssistant, entry: CorreiosConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Recarrega a integração quando a lista de pacotes muda."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: ConfigEntry, device: dr.DeviceEntry
) -> bool:
    """Permite excluir um pacote pela página do dispositivo."""
    codes = {ident[1] for ident in device.identifiers if ident[0] == DOMAIN}
    packages = get_packages(entry)
    remaining = [p for p in packages if p[CONF_TRACKING_CODE] not in codes]
    if len(remaining) != len(packages):
        hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_PACKAGES: remaining}
        )
    return True
