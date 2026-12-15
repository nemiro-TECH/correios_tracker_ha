"""Entidade base do Correios Tracker."""
from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, VERSION
from .coordinator import CorreiosDataCoordinator


class CorreiosEntity(CoordinatorEntity[CorreiosDataCoordinator]):
    """Agrupa as entidades de um pacote num único dispositivo."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: CorreiosDataCoordinator, key: str) -> None:
        super().__init__(coordinator)
        code = coordinator.tracking_code
        self._attr_unique_id = f"correios_{code}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, code)},
            name=f"{coordinator.description} ({code})",
            manufacturer="Correios / Total Express",
            model="Pacote rastreado",
            sw_version=VERSION,
            entry_type=DeviceEntryType.SERVICE,
        )
