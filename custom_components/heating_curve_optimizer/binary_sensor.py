"""Binary sensor platform for Heating Curve Optimizer."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import HeatingCurveCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up binary sensor entity for Heating Curve Optimizer."""
    coordinator: HeatingCurveCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([HeatingCurveFaultBinarySensor(coordinator, entry)])


class HeatingCurveFaultBinarySensor(
    CoordinatorEntity[HeatingCurveCoordinator], BinarySensorEntity
):
    """Indicates a suspected blocked/closed heating loop."""

    _attr_name = "Heating Curve Fault Detected"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_has_entity_name = False

    def __init__(
        self,
        coordinator: HeatingCurveCoordinator,
        entry: ConfigEntry,
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_fault_detected"

    @property
    def is_on(self) -> bool | None:
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.fault_detected

    @property
    def extra_state_attributes(self) -> dict | None:
        if self.coordinator.data is None:
            return None
        return {"fault_rooms": self.coordinator.data.fault_rooms}
