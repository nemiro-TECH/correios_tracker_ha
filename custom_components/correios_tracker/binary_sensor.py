"""Sensor binário que indica se o pacote foi entregue."""
from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import CorreiosConfigEntry
from .const import ATTR_TRACKING_CODE
from .entity import CorreiosEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CorreiosConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities(
        CorreiosDeliveredSensor(c) for c in entry.runtime_data.coordinators.values()
    )


class CorreiosDeliveredSensor(CorreiosEntity, BinarySensorEntity):
    """Ligado quando o pacote foi entregue."""

    _attr_name = "Entregue"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "delivered")

    @property
    def is_on(self) -> bool | None:
        if not self.coordinator.data:
            return None
        return bool(self.coordinator.data.get("is_delivered"))

    @property
    def icon(self) -> str:
        return "mdi:package-variant-closed-check" if self.is_on else "mdi:truck-delivery"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {ATTR_TRACKING_CODE: self.coordinator.tracking_code}
