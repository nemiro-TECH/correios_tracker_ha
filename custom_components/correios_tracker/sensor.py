"""Sensor de status do pacote."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import CorreiosConfigEntry
from .const import (
    ATTR_DELIVERED,
    ATTR_DESCRIPTION,
    ATTR_EVENTS,
    ATTR_LAST_UPDATE,
    ATTR_LOCATION,
    ATTR_SCAN_INTERVAL,
    ATTR_TRACKING_CODE,
)
from .entity import CorreiosEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CorreiosConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities(
        CorreiosStatusSensor(c) for c in entry.runtime_data.coordinators.values()
    )


class CorreiosStatusSensor(CorreiosEntity, SensorEntity):
    """Estado atual da entrega, com histórico nos atributos."""

    _attr_name = "Status"
    _attr_icon = "mdi:package-variant"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "status")

    @property
    def native_value(self) -> str | None:
        if not self.coordinator.data:
            return None
        # O estado de uma entidade é limitado a 255 caracteres
        return str(self.coordinator.data.get("status") or "")[:255] or None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data or {}
        return {
            ATTR_TRACKING_CODE: self.coordinator.tracking_code,
            ATTR_DESCRIPTION: self.coordinator.description,
            ATTR_SCAN_INTERVAL: self.coordinator.scan_interval,
            ATTR_DELIVERED: data.get("is_delivered", False),
            ATTR_LAST_UPDATE: data.get("last_update"),
            ATTR_LOCATION: data.get("location"),
            ATTR_EVENTS: data.get("events", []),
        }
