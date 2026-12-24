"""Diagnostics for the EHEIM Digital integration."""

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .coordinator import EheimDigitalConfigEntry

TO_REDACT = {"emailAddr", "usrName", "api_usrName", "api_password"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: EheimDigitalConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    # Only dictionaries are redacted, so convert the device objects first.
    devices = {
        address: device.as_dict() for address, device in entry.runtime_data.data.items()
    }
    return async_redact_data({"entry": entry.as_dict(), "data": devices}, TO_REDACT)
