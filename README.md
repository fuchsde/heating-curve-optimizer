# Heating Curve Optimizer (HACS)

A Home Assistant custom integration and Lovelace box-plot card that evaluates your heating curve using **room thermostats + valve openings** (e.g., Homematic IP `HmIP-FALMOT-C12` or smart TRVs), **outside temperature**, and optional **supply/return pipe sensors**.

## Features

- **Heating Curve Status & Actionable Advice** (`sensor.heating_curve_status`, `sensor.heating_curve_recommendation`):
  - `Could go lower` — All rooms on target with low valve openings (`≤ 35%`); recommends lowering **Offset** in mild weather (`> 4 °C`) or **Slope** in cold weather (`≤ 4 °C`).
  - `Optimal` / `Near limit` — Valves operating in the sweet spot.
  - `Curve too low` — Room(s) below target with high valve opening (`≥ 85%`).
  - `External heat` — Room above target with valve closed (`≤ 5%`, e.g., sun or wood stove).
  - `Window recovery` / `Warming up` — Prevents false curve recommendations during ventilation or setpoint changes.
- **Fault / Blocked-Loop Detection** (`binary_sensor.heating_curve_fault_detected`):
  - Flags `Fault suspected` if a room stays below target with valve `≥ 85%` for `≥ 6 hours` (e.g., closed radiator/towel valve, air in loop, or stuck actuator).
- **Pump ΔT Flow Check** (`sensor.heating_curve_delta_t`):
  - Optional supply − return `ΔT` health check when pipe sensors are configured.
- **0.5 °C Binned Box-Plot Card** (`custom:heating-curve-card`):
  - Bundled at `/heating_curve_optimizer/heating-curve-card.js`.
  - Plots `0.5 °C` outside-temperature box-and-whisker bins (Min–Max, Q25–Q75, Median), linear trend, live `Now` dot, and an optional live calculated heating curve (`slope` / `offset`).

---

## Installation (HACS)

1. Push this folder to a public GitHub repository (e.g. `https://github.com/<your-user>/heating-curve-optimizer`).
2. In Home Assistant: **HACS → Integrations → ⋮ (top right) → Custom repositories**.
3. Add your repository URL with category **Integration** and install **Heating Curve Optimizer**.
4. Restart Home Assistant.
5. Go to **Settings → Devices & Services → Add Integration → Heating Curve Optimizer** and follow the room-by-room wizard.

### Adding the Box-Plot Card

1. Go to **Settings → Dashboards → ⋮ → Resources → Add Resource**:
   - **URL:** `/heating_curve_optimizer/heating-curve-card.js`
   - **Resource type:** `JavaScript Module`
2. Add a card to any dashboard:

```yaml
type: custom:heating-curve-card
title: Floor Heating Supply vs Outside Temp
x_entity: sensor.heater_outside_temperature
y_entity: sensor.floor_heating_supply_temperature
slope_entity: input_number.heating_curve_slope   # optional
offset_entity: input_number.heating_curve_offset # optional
base_temp: 21
reverse_x: true
default_range: 14d
```
