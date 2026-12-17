"""Unit tests for the pure-Python heating curve analyzer."""

from datetime import datetime, timedelta, timezone
import importlib.util
from pathlib import Path
import sys
import types
import unittest

PKG_DIR = (
    Path(__file__).resolve().parent.parent
    / "custom_components"
    / "heating_curve_optimizer"
)

# Load const and analyzer without requiring homeassistant installed.
pkg = types.ModuleType("heating_curve_optimizer")
pkg.__path__ = [str(PKG_DIR)]
sys.modules["heating_curve_optimizer"] = pkg

for mod_name in ("const", "analyzer"):
    spec = importlib.util.spec_from_file_location(
        f"heating_curve_optimizer.{mod_name}", PKG_DIR / f"{mod_name}.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules[f"heating_curve_optimizer.{mod_name}"] = mod
    spec.loader.exec_module(mod)

from heating_curve_optimizer.analyzer import (  # noqa: E402
    AnalyzerConfig,
    RoomInput,
    evaluate_heating_curve,
)
from heating_curve_optimizer.const import (  # noqa: E402
    STATUS_COULD_GO_LOWER,
    STATUS_CURVE_TOO_LOW,
    STATUS_EXTERNAL_HEAT,
    STATUS_FAULT,
    STATUS_OPTIMAL,
    STATUS_WINDOW_RECOVERY,
)


class TestHeatingCurveAnalyzer(unittest.TestCase):
    """Verify heating curve evaluation states and fault detection."""

    def setUp(self) -> None:
        self.now = datetime(2026, 12, 17, 20, 0, tzinfo=timezone.utc)
        self.cfg = AnalyzerConfig()

    def test_could_go_lower_mild_weather_recommends_offset(self) -> None:
        rooms = [
            RoomInput("Bathroom", 21.1, 21.0, 19.0),
            RoomInput("Living", 21.1, 21.0, 9.0),
        ]
        res = evaluate_heating_curve(rooms, 6.0, 34.0, 25.0, self.cfg, self.now)
        self.assertEqual(res.status, STATUS_COULD_GO_LOWER)
        self.assertEqual(res.max_valve, 19.0)
        self.assertIn("offset", res.recommendation.lower())
        self.assertEqual(res.suggested_adjustment, -0.5)
        self.assertEqual(res.delta_t, 9.0)

    def test_could_go_lower_cold_weather_recommends_slope(self) -> None:
        rooms = [RoomInput("Living", 21.0, 21.0, 22.0)]
        res = evaluate_heating_curve(rooms, -2.0, None, None, self.cfg, self.now)
        self.assertEqual(res.status, STATUS_COULD_GO_LOWER)
        self.assertIn("slope", res.recommendation.lower())
        self.assertEqual(res.suggested_adjustment, -0.1)

    def test_optimal_when_valve_in_middle_range(self) -> None:
        rooms = [
            RoomInput("Bathroom", 21.0, 21.0, 55.0),
            RoomInput("Living", 21.1, 21.0, 20.0),
        ]
        res = evaluate_heating_curve(rooms, 2.0, 36.0, 29.0, self.cfg, self.now)
        self.assertEqual(res.status, STATUS_OPTIMAL)
        self.assertFalse(res.fault_detected)

    def test_curve_too_low_and_fault_after_6h(self) -> None:
        rooms_early = [
            RoomInput(
                "Bathroom",
                19.8,
                21.0,
                95.0,
                high_valve_since=self.now - timedelta(hours=2),
            )
        ]
        res_early = evaluate_heating_curve(
            rooms_early, 1.0, 35.0, 28.0, self.cfg, self.now
        )
        self.assertEqual(res_early.status, STATUS_CURVE_TOO_LOW)
        self.assertFalse(res_early.fault_detected)

        rooms_fault = [
            RoomInput(
                "Bathroom",
                19.8,
                21.0,
                95.0,
                high_valve_since=self.now - timedelta(hours=7),
            )
        ]
        res_fault = evaluate_heating_curve(
            rooms_fault, 1.0, 35.0, 28.0, self.cfg, self.now
        )
        self.assertEqual(res_fault.status, STATUS_FAULT)
        self.assertTrue(res_fault.fault_detected)
        self.assertEqual(res_fault.fault_rooms, ["Bathroom"])

    def test_external_heat_and_window_recovery(self) -> None:
        rooms = [
            RoomInput("Living", 23.5, 21.0, 0.0),
            RoomInput("Bedroom", 17.0, 18.0, 90.0, window_open=True),
        ]
        res = evaluate_heating_curve(rooms, 5.0, None, None, self.cfg, self.now)
        self.assertEqual(res.status, STATUS_WINDOW_RECOVERY)
        self.assertEqual(res.rooms[0].status, STATUS_EXTERNAL_HEAT)


if __name__ == "__main__":
    unittest.main()
