"""The Heating Curve Optimizer integration."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import CARD_URL, DOMAIN, PLATFORMS
from .coordinator import HeatingCurveCoordinator


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Register static frontend card asset once."""
    card_path = Path(__file__).parent.parent.parent / "www" / "heating-curve-card.js"
    if not card_path.exists():
        # Also support packaged copy inside integration folder if installed via HACS.
        card_path = Path(__file__).parent / "www" / "heating-curve-card.js"

    if card_path.exists() and hasattr(hass, "http"):
        await hass.http.async_register_static_paths(
            [StaticPathConfig(CARD_URL, str(card_path), cache_headers=False)]
        )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Heating Curve Optimizer from a config entry."""
    coordinator = HeatingCurveCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok


async def _async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload config entry when options change."""
    await hass.config_entries.async_reload(entry.entry_id)
