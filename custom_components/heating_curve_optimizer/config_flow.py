"""Config flow for Heating Curve Optimizer."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_CLIMATE_ENTITY,
    CONF_EXTERNAL_HEAT_DELTA,
    CONF_FAULT_HOURS,
    CONF_HIGH_VALVE_THRESHOLD,
    CONF_LOW_VALVE_THRESHOLD,
    CONF_MILD_OUTSIDE_TEMP,
    CONF_OUTSIDE_TEMP,
    CONF_RETURN_TEMP,
    CONF_ROOM_NAME,
    CONF_ROOMS,
    CONF_SUPPLY_TEMP,
    CONF_TEMP_TOLERANCE,
    CONF_VALVE_ENTITY,
    CONF_WINDOW_ENTITY,
    DEFAULT_EXTERNAL_HEAT_DELTA,
    DEFAULT_FAULT_HOURS,
    DEFAULT_HIGH_VALVE_THRESHOLD,
    DEFAULT_LOW_VALVE_THRESHOLD,
    DEFAULT_MILD_OUTSIDE_TEMP,
    DEFAULT_TEMP_TOLERANCE,
    DOMAIN,
)


class HeatingCurveConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Heating Curve Optimizer."""

    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._rooms: list[dict[str, Any]] = []

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.FlowResult:
        """Configure global temperature sensors."""
        if user_input is not None:
            self._data.update(user_input)
            return await self.async_step_add_room()

        schema = vol.Schema(
            {
                vol.Required(CONF_OUTSIDE_TEMP): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain=["sensor"])
                ),
                vol.Optional(CONF_SUPPLY_TEMP): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain=["sensor"])
                ),
                vol.Optional(CONF_RETURN_TEMP): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain=["sensor"])
                ),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    async def async_step_add_room(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.FlowResult:
        """Add one or more heated rooms (climate + valve + optional window)."""
        if user_input is not None:
            add_another = user_input.pop("add_another", False)
            self._rooms.append(user_input)
            if add_another:
                return await self.async_step_add_room()

            self._data[CONF_ROOMS] = self._rooms
            return self.async_create_entry(
                title="Heating Curve Optimizer",
                data=self._data,
            )

        schema = vol.Schema(
            {
                vol.Required(CONF_ROOM_NAME): selector.TextSelector(),
                vol.Required(CONF_CLIMATE_ENTITY): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain=["climate"])
                ),
                vol.Required(CONF_VALVE_ENTITY): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain=["number", "sensor"])
                ),
                vol.Optional(CONF_WINDOW_ENTITY): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain=["binary_sensor"])
                ),
                vol.Optional("add_another", default=True): selector.BooleanSelector(),
            }
        )
        return self.async_show_form(
            step_id="add_room",
            data_schema=schema,
            description_placeholders={"count": str(len(self._rooms))},
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> HeatingCurveOptionsFlow:
        return HeatingCurveOptionsFlow(config_entry)


class HeatingCurveOptionsFlow(config_entries.OptionsFlow):
    """Handle threshold options for Heating Curve Optimizer."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.FlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current = {**self._config_entry.data, **self._config_entry.options}
        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_LOW_VALVE_THRESHOLD,
                    default=current.get(
                        CONF_LOW_VALVE_THRESHOLD, DEFAULT_LOW_VALVE_THRESHOLD
                    ),
                ): vol.Coerce(float),
                vol.Optional(
                    CONF_HIGH_VALVE_THRESHOLD,
                    default=current.get(
                        CONF_HIGH_VALVE_THRESHOLD, DEFAULT_HIGH_VALVE_THRESHOLD
                    ),
                ): vol.Coerce(float),
                vol.Optional(
                    CONF_TEMP_TOLERANCE,
                    default=current.get(CONF_TEMP_TOLERANCE, DEFAULT_TEMP_TOLERANCE),
                ): vol.Coerce(float),
                vol.Optional(
                    CONF_EXTERNAL_HEAT_DELTA,
                    default=current.get(
                        CONF_EXTERNAL_HEAT_DELTA, DEFAULT_EXTERNAL_HEAT_DELTA
                    ),
                ): vol.Coerce(float),
                vol.Optional(
                    CONF_MILD_OUTSIDE_TEMP,
                    default=current.get(
                        CONF_MILD_OUTSIDE_TEMP, DEFAULT_MILD_OUTSIDE_TEMP
                    ),
                ): vol.Coerce(float),
                vol.Optional(
                    CONF_FAULT_HOURS,
                    default=current.get(CONF_FAULT_HOURS, DEFAULT_FAULT_HOURS),
                ): vol.Coerce(int),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
