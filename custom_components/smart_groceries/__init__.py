"""Sort an existing to-do list in the order you walk through a store."""

from typing import TYPE_CHECKING

from homeassistant.helpers import config_validation as cv

from .const import DOMAIN
from .services import async_setup_services
from .storage import DATA_KNOWLEDGE, async_load_knowledge

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.typing import ConfigType

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, _config: ConfigType) -> bool:
    """Set up what all lists share."""
    hass.data[DATA_KNOWLEDGE] = await async_load_knowledge(hass)
    async_setup_services(hass)
    return True


async def async_setup_entry(_hass: HomeAssistant, _entry: ConfigEntry) -> bool:
    """Set up Smart Groceries."""
    return True


async def async_unload_entry(_hass: HomeAssistant, _entry: ConfigEntry) -> bool:
    """Unload Smart Groceries."""
    return True
