"""Pure-Python heating curve analysis and fault-detection logic."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from .const import (
    DEFAULT_EXTERNAL_HEAT_DELTA,
    DEFAULT_FAULT_HOURS,
    DEFAULT_HIGH_VALVE_THRESHOLD,
    DEFAULT_LOW_VALVE_THRESHOLD,
    DEFAULT_MILD_OUTSIDE_TEMP,
    DEFAULT_TEMP_TOLERANCE,
    STATUS_COULD_GO_LOWER,
    STATUS_CURVE_TOO_LOW,
    STATUS_EXTERNAL_HEAT,
    STATUS_FAULT,
    STATUS_NEAR_LIMIT,
    STATUS_OPTIMAL,
    STATUS_WARMING_UP,
    STATUS_WINDOW_RECOVERY,
)


@dataclass
class RoomInput:
    """Normalized state snapshot for a single heated room."""

    name: str
    current_temp: float | None
    target_temp: float | None
    valve_pct: float | None
    window_open: bool = False
    window_recently_closed: bool = False
    high_valve_since: datetime | None = None


@dataclass
class AnalyzerConfig:
    """Thresholds controlling heating curve evaluation."""

    low_valve_threshold: float = DEFAULT_LOW_VALVE_THRESHOLD
    high_valve_threshold: float = DEFAULT_HIGH_VALVE_THRESHOLD
    temp_tolerance: float = DEFAULT_TEMP_TOLERANCE
    external_heat_delta: float = DEFAULT_EXTERNAL_HEAT_DELTA
    mild_outside_temp: float = DEFAULT_MILD_OUTSIDE_TEMP
    fault_hours: int = DEFAULT_FAULT_HOURS


@dataclass
class RoomEvaluation:
    """Evaluation result for a single room."""

    name: str
    current_temp: float | None
    target_temp: float | None
    delta_temp: float | None
    valve_pct: float | None
    status: str
    fault_suspected: bool = False


@dataclass
class CurveAnalysis:
    """Overall heating curve analysis result."""

    status: str
    recommendation: str
    max_valve: float | None
    avg_valve: float | None
    outside_temp: float | None
    supply_temp: float | None
    return_temp: float | None
    delta_t: float | None
    flow_check: str | None
    fault_detected: bool
    fault_rooms: list[str] = field(default_factory=list)
    suggested_adjustment: float = 0.0
    rooms: list[RoomEvaluation] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        """Serialize analysis for Home Assistant entity attributes."""
        return {
            "status": self.status,
            "recommendation": self.recommendation,
            "max_valve": self.max_valve,
            "avg_valve": self.avg_valve,
            "outside_temp": self.outside_temp,
            "supply_temp": self.supply_temp,
            "return_temp": self.return_temp,
            "delta_t": self.delta_t,
            "flow_check": self.flow_check,
            "fault_detected": self.fault_detected,
            "fault_rooms": self.fault_rooms,
            "suggested_adjustment": self.suggested_adjustment,
            "rooms": [
                {
                    "name": r.name,
                    "current_temp": r.current_temp,
                    "target_temp": r.target_temp,
                    "delta_temp": r.delta_temp,
                    "valve_pct": r.valve_pct,
                    "status": r.status,
                    "fault_suspected": r.fault_suspected,
                }
                for r in self.rooms
            ],
        }


def evaluate_room(
    room: RoomInput,
    cfg: AnalyzerConfig,
    now: datetime,
) -> RoomEvaluation:
    """Evaluate a single room's thermal & valve state."""
    if room.current_temp is None or room.target_temp is None or room.valve_pct is None:
        return RoomEvaluation(
            name=room.name,
            current_temp=room.current_temp,
            target_temp=room.target_temp,
            delta_temp=None,
            valve_pct=room.valve_pct,
            status="Unavailable",
        )

    delta = round(room.current_temp - room.target_temp, 2)
    valve = round(room.valve_pct, 1)

    if room.window_open or room.window_recently_closed:
        return RoomEvaluation(
            name=room.name,
            current_temp=room.current_temp,
            target_temp=room.target_temp,
            delta_temp=delta,
            valve_pct=valve,
            status=STATUS_WINDOW_RECOVERY,
        )

    # External heat: room is clearly above target while valve is essentially closed.
    if delta >= cfg.external_heat_delta and valve <= 5.0:
        return RoomEvaluation(
            name=room.name,
            current_temp=room.current_temp,
            target_temp=room.target_temp,
            delta_temp=delta,
            valve_pct=valve,
            status=STATUS_EXTERNAL_HEAT,
        )

    # Room is below target.
    if delta < -cfg.temp_tolerance:
        if valve >= cfg.high_valve_threshold:
            fault = (
                room.high_valve_since is not None
                and (now - room.high_valve_since) >= timedelta(hours=cfg.fault_hours)
            )
            return RoomEvaluation(
                name=room.name,
                current_temp=room.current_temp,
                target_temp=room.target_temp,
                delta_temp=delta,
                valve_pct=valve,
                status=STATUS_FAULT if fault else STATUS_CURVE_TOO_LOW,
                fault_suspected=fault,
            )
        return RoomEvaluation(
            name=room.name,
            current_temp=room.current_temp,
            target_temp=room.target_temp,
            delta_temp=delta,
            valve_pct=valve,
            status=STATUS_WARMING_UP,
        )

    # Room is on target (within tolerance or slightly above).
    if valve >= cfg.high_valve_threshold:
        return RoomEvaluation(
            name=room.name,
            current_temp=room.current_temp,
            target_temp=room.target_temp,
            delta_temp=delta,
            valve_pct=valve,
            status=STATUS_NEAR_LIMIT,
        )

    if valve <= cfg.low_valve_threshold:
        return RoomEvaluation(
            name=room.name,
            current_temp=room.current_temp,
            target_temp=room.target_temp,
            delta_temp=delta,
            valve_pct=valve,
            status=STATUS_COULD_GO_LOWER,
        )

    return RoomEvaluation(
        name=room.name,
        current_temp=room.current_temp,
        target_temp=room.target_temp,
        delta_temp=delta,
        valve_pct=valve,
        status=STATUS_OPTIMAL,
    )


def evaluate_heating_curve(
    rooms: list[RoomInput],
    outside_temp: float | None,
    supply_temp: float | None,
    return_temp: float | None,
    cfg: AnalyzerConfig,
    now: datetime,
) -> CurveAnalysis:
    """Aggregate room evaluations into an overall heating curve status & recommendation."""
    evals = [evaluate_room(r, cfg, now) for r in rooms]
    valid_valves = [e.valve_pct for e in evals if e.valve_pct is not None]
    max_valve = round(max(valid_valves), 1) if valid_valves else None
    avg_valve = round(sum(valid_valves) / len(valid_valves), 1) if valid_valves else None

    delta_t: float | None = None
    flow_check: str | None = None
    if supply_temp is not None and return_temp is not None:
        delta_t = round(supply_temp - return_temp, 2)
        if max_valve is not None and max_valve < 25.0:
            flow_check = f"Valves mostly closed (max {max_valve:.0f}%) — check ΔT when valves open."
        elif delta_t < 3.0:
            flow_check = f"ΔT very low ({delta_t:.1f}°C) — pump may be running too fast or short-circuiting."
        elif delta_t > 12.0:
            flow_check = f"ΔT high ({delta_t:.1f}°C) — check pump flow / strainer / air."
        else:
            flow_check = f"Flow healthy (ΔT {delta_t:.1f}°C)."

    fault_rooms = [e.name for e in evals if e.fault_suspected]
    fault_detected = len(fault_rooms) > 0

    statuses = {e.status for e in evals if e.status != "Unavailable"}
    is_mild = outside_temp is None or outside_temp > cfg.mild_outside_temp
    lever = "offset" if is_mild else "slope"

    suggested_adjustment = 0.0
    if fault_detected:
        overall = STATUS_FAULT
        recommendation = (
            f"Check {', '.join(fault_rooms)}: valve ≥ {cfg.high_valve_threshold:.0f}% "
            f"for ≥ {cfg.fault_hours}h while below target (closed valve, air, or blocked loop?)."
        )
    elif STATUS_CURVE_TOO_LOW in statuses:
        overall = STATUS_CURVE_TOO_LOW
        suggested_adjustment = 0.5 if is_mild else 0.1
        recommendation = (
            f"At least one room is below target with high valve opening. "
            f"Increase heating curve {lever} (+{suggested_adjustment:g}) and wait 24–48h."
        )
    elif STATUS_WINDOW_RECOVERY in statuses and statuses <= {
        STATUS_WINDOW_RECOVERY,
        STATUS_OPTIMAL,
        STATUS_COULD_GO_LOWER,
        STATUS_EXTERNAL_HEAT,
    }:
        overall = STATUS_WINDOW_RECOVERY
        recommendation = "Window ventilation recovery in progress — hold curve changes."
    elif STATUS_WARMING_UP in statuses and statuses <= {
        STATUS_WARMING_UP,
        STATUS_OPTIMAL,
        STATUS_COULD_GO_LOWER,
        STATUS_EXTERNAL_HEAT,
    }:
        overall = STATUS_WARMING_UP
        recommendation = "Rooms are warming up toward target — hold curve changes."
    elif statuses and statuses <= {STATUS_EXTERNAL_HEAT}:
        overall = STATUS_EXTERNAL_HEAT
        recommendation = "External heat (sun/stove) keeping rooms warm — no curve change needed."
    elif STATUS_NEAR_LIMIT in statuses:
        overall = STATUS_NEAR_LIMIT
        recommendation = "At least one valve is near limit while holding target — keep current curve."
    elif STATUS_OPTIMAL in statuses:
        overall = STATUS_OPTIMAL
        recommendation = "Heating curve is well balanced (valves in optimal range)."
    elif STATUS_COULD_GO_LOWER in statuses or (
        STATUS_EXTERNAL_HEAT in statuses and STATUS_COULD_GO_LOWER in statuses
    ):
        overall = STATUS_COULD_GO_LOWER
        suggested_adjustment = -0.5 if is_mild else -0.1
        recommendation = (
            f"All rooms on target with low valve opening (max {max_valve:.0f}%). "
            f"Lower {lever} ({suggested_adjustment:+g}) and wait 24–48h."
        )
    else:
        overall = STATUS_OPTIMAL if statuses else "Unavailable"
        recommendation = "Waiting for valid room sensor data."

    # Handle mixed External heat + Could go lower cleanly
    if (
        not fault_detected
        and STATUS_CURVE_TOO_LOW not in statuses
        and STATUS_NEAR_LIMIT not in statuses
        and STATUS_WARMING_UP not in statuses
        and STATUS_WINDOW_RECOVERY not in statuses
        and STATUS_OPTIMAL not in statuses
        and STATUS_COULD_GO_LOWER in statuses
    ):
        overall = STATUS_COULD_GO_LOWER
        suggested_adjustment = -0.5 if is_mild else -0.1
        recommendation = (
            f"All active rooms on target with low valve opening (max {max_valve:.0f}%). "
            f"Lower {lever} ({suggested_adjustment:+g}) and wait 24–48h."
        )

    return CurveAnalysis(
        status=overall,
        recommendation=recommendation,
        max_valve=max_valve,
        avg_valve=avg_valve,
        outside_temp=outside_temp,
        supply_temp=supply_temp,
        return_temp=return_temp,
        delta_t=delta_t,
        flow_check=flow_check,
        fault_detected=fault_detected,
        fault_rooms=fault_rooms,
        suggested_adjustment=suggested_adjustment,
        rooms=evals,
    )
