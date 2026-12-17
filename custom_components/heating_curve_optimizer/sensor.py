"""Sensor platform for Heating Curve Optimizer."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .analyzer import CurveAnalysis
from .const import DOMAIN
from .coordinator import HeatingCurveCoordinator


@dataclass(frozen=True, kw_only=True)
class HeatingCurveSensorDescription(SensorEntityDescription):
    """Describes a Heating Curve Optimizer sensor."""

    value_fn: Callable[[CurveAnalysis], Any]
    attrs_fn: Callable[[CurveAnalysis], dict[str, Any]] | None = None


SENSORS: tuple[HeatingCurveSensorDescription, ...] = (
    HeatingCurveSensorDescription(
        key="status",
        name="Heating Curve Status",
        icon="mdi:chart-bell-curve-cumulative",
        value_fn=lambda d: d.status,
        attrs_fn=lambda d: d.as_dict(),
    ),
    HeatingCurveSensorDescription(
        key="recommendation",
        name="Heating Curve Recommendation",
        icon="mdi:lightbulb-on-outline",
        value_fn=lambda d: d.recommendation[:255],
        attrs_fn=lambda d: {
            "full_recommendation": d.recommendation,
            "suggested_adjustment": d.suggested_adjustment,
            "flow_check": d.flow_check,
        },
    ),
    HeatingCurveSensorDescription(
        key="max_valve",
        name="Heating Curve Max Valve",
        icon="mdi:valve",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.max_valve,
        attrs_fn=lambda d: {"avg_valve": d.avg_valve},
    ),
    HeatingCurveSensorDescription(
        key="delta_t",
        name="Heating Curve Delta T",
        icon="mdi:thermometer-lines",
        device_class=SensorDeviceClass.TEMPERATURE_DELTA,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.delta_t,
        attrs_fn=lambda d: {
            "supply_temp": d.supply_temp,
            "return_temp": d.return_temp,
            "flow_check": d.flow_check,
        },
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up sensor entities for Heating Curve Optimizer."""
    coordinator: HeatingCurveCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        HeatingCurveSensor(coordinator, entry, desc) for desc in SENSORS
    )


class HeatingCurveSensor(
    CoordinatorEntity[HeatingCurveCoordinator], SensorEntity
):
    """Representation of a Heating Curve Optimizer sensor."""

    entity_description: HeatingCurveSensorDescription
    _attr_has_entity_name = False

    def __init__(
        self,
        coordinator: HeatingCurveCoordinator,
        entry: ConfigEntry,
        description: HeatingCurveSensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"

    @property
    def native_value(self) -> Any:
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.coordinator.data is None or self.entity_description.attrs_fn is None:
            return None
        return self.entity_description.attrs_fn(self.coordinator.data)
