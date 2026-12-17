"""Constants for the Heating Curve Optimizer integration."""

DOMAIN = "heating_curve_optimizer"
PLATFORMS = ["sensor", "binary_sensor"]

CONF_OUTSIDE_TEMP = "outside_temp_entity"
CONF_SUPPLY_TEMP = "supply_temp_entity"
CONF_RETURN_TEMP = "return_temp_entity"
CONF_SLOPE_ENTITY = "slope_entity"
CONF_OFFSET_ENTITY = "offset_entity"
CONF_ROOMS = "rooms"

CONF_ROOM_NAME = "name"
CONF_CLIMATE_ENTITY = "climate_entity"
CONF_VALVE_ENTITY = "valve_entity"
CONF_WINDOW_ENTITY = "window_entity"

CONF_LOW_VALVE_THRESHOLD = "low_valve_threshold"
CONF_HIGH_VALVE_THRESHOLD = "high_valve_threshold"
CONF_TEMP_TOLERANCE = "temp_tolerance"
CONF_EXTERNAL_HEAT_DELTA = "external_heat_delta"
CONF_MILD_OUTSIDE_TEMP = "mild_outside_temp"
CONF_FAULT_HOURS = "fault_hours"

DEFAULT_LOW_VALVE_THRESHOLD = 35.0
DEFAULT_HIGH_VALVE_THRESHOLD = 85.0
DEFAULT_TEMP_TOLERANCE = 0.3
DEFAULT_EXTERNAL_HEAT_DELTA = 0.5
DEFAULT_MILD_OUTSIDE_TEMP = 4.0
DEFAULT_FAULT_HOURS = 6

STATUS_COULD_GO_LOWER = "Could go lower"
STATUS_OPTIMAL = "Optimal"
STATUS_NEAR_LIMIT = "Near limit"
STATUS_CURVE_TOO_LOW = "Curve too low"
STATUS_EXTERNAL_HEAT = "External heat"
STATUS_WARMING_UP = "Warming up"
STATUS_WINDOW_RECOVERY = "Window recovery"
STATUS_FAULT = "Fault suspected"

CARD_URL = "/heating_curve_optimizer/heating-curve-card.js"
