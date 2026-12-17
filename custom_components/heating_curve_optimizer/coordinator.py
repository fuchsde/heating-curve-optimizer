"""DataUpdateCoordinator for Heating Curve Optimizer."""

from __future__ import annotations

from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .analyzer import AnalyzerConfig, CurveAnalysis, RoomInput, evaluate_heating_curve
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

_LOGGER = logging.getLogger(__name__)
SCAN_INTERVAL = timedelta(minutes=2)
WINDOW_RECOVERY_COOLDOWN = timedelta(minutes=30)


def _to_float(val: Any) -> float | None:
    """Safely convert a Home Assistant state value to float."""
    if val is None or val in ("unknown", "unavailable", ""):
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


class HeatingCurveCoordinator(DataUpdateCoordinator[CurveAnalysis]):
    """Coordinator that periodically evaluates all configured heating zones."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=SCAN_INTERVAL,
        )
        self.entry = entry
        self._high_valve_since: dict[str, datetime] = {}
        self._window_closed_at: dict[str, datetime] = {}
        self._prev_window_open: dict[str, bool] = {}

    def _get_config(self) -> dict[str, Any]:
        return {**self.entry.data, **self.entry.options}

    def _read_float_state(self, entity_id: str | None) -> float | None:
        if not entity_id:
            return None
        state = self.hass.states.get(entity_id)
        if state is None:
            return None
        return _to_float(state.state)

    async def _async_update_data(self) -> CurveAnalysis:
        cfg_data = self._get_config()
        now = dt_util.utcnow()

        analyzer_cfg = AnalyzerConfig(
            low_valve_threshold=float(
                cfg_data.get(CONF_LOW_VALVE_THRESHOLD, DEFAULT_LOW_VALVE_THRESHOLD)
            ),
            high_valve_threshold=float(
                cfg_data.get(CONF_HIGH_VALVE_THRESHOLD, DEFAULT_HIGH_VALVE_THRESHOLD)
            ),
            temp_tolerance=float(cfg_data.get(CONF_TEMP_TOLERANCE, DEFAULT_TEMP_TOLERANCE)),
            external_heat_delta=float(
                cfg_data.get(CONF_EXTERNAL_HEAT_DELTA, DEFAULT_EXTERNAL_HEAT_DELTA)
            ),
            mild_outside_temp=float(
                cfg_data.get(CONF_MILD_OUTSIDE_TEMP, DEFAULT_MILD_OUTSIDE_TEMP)
            ),
            fault_hours=int(cfg_data.get(CONF_FAULT_HOURS, DEFAULT_FAULT_HOURS)),
        )

        room_inputs: list[RoomInput] = []
        for room_cfg in cfg_data.get(CONF_ROOMS, []):
            name = room_cfg[CONF_ROOM_NAME]
            climate_state = self.hass.states.get(room_cfg[CONF_CLIMATE_ENTITY])
            current_temp = (
                _to_float(climate_state.attributes.get("current_temperature"))
                if climate_state
                else None
            )
            target_temp = (
                _to_float(climate_state.attributes.get("temperature"))
                if climate_state
                else None
            )
            valve_pct = self._read_float_state(room_cfg[CONF_VALVE_ENTITY])

            window_open = False
            window_entity = room_cfg.get(CONF_WINDOW_ENTITY)
            if window_entity:
                w_state = self.hass.states.get(window_entity)
                window_open = w_state is not None and w_state.state == "on"

            was_open = self._prev_window_open.get(name, False)
            if was_open and not window_open:
                self._window_closed_at[name] = now
            self._prev_window_open[name] = window_open

            closed_at = self._window_closed_at.get(name)
            window_recently_closed = (
                closed_at is not None and (now - closed_at) < WINDOW_RECOVERY_COOLDOWN
            )

            # Track continuous high-valve while below target for fault detection.
            is_struggling = (
                current_temp is not None
                and target_temp is not None
                and valve_pct is not None
                and (current_temp - target_temp) < -analyzer_cfg.temp_tolerance
                and valve_pct >= analyzer_cfg.high_valve_threshold
                and not window_open
                and not window_recently_closed
            )
            if is_struggling:
                self._high_valve_since.setdefault(name, now)
            else:
                self._high_valve_since.pop(name, None)

            room_inputs.append(
                RoomInput(
                    name=name,
                    current_temp=current_temp,
                    target_temp=target_temp,
                    valve_pct=valve_pct,
                    window_open=window_open,
                    window_recently_closed=window_recently_closed,
                    high_valve_since=self._high_valve_since.get(name),
                )
            )

        outside_temp = self._read_float_state(cfg_data.get(CONF_OUTSIDE_TEMP))
        supply_temp = self._read_float_state(cfg_data.get(CONF_SUPPLY_TEMP))
        return_temp = self._read_float_state(cfg_data.get(CONF_RETURN_TEMP))

        return evaluate_heating_curve(
            rooms=room_inputs,
            outside_temp=outside_temp,
            supply_temp=supply_temp,
            return_temp=return_temp,
            cfg=analyzer_cfg,
            now=now,
        )
