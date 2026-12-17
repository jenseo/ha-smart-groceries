"""Sort an existing to-do list in the order you walk through a store."""

from typing import TYPE_CHECKING

from homeassistant.helpers import config_validation as cv

from .card_connection import async_setup_card_connection
from .card_files import async_setup_card_files
from .const import DOMAIN
from .duplicates import async_follow_shopping_lists
from .services import async_setup_services
from .storage import (
    DATA_KNOWLEDGE,
    async_forget_everything,
    async_forget_removed,
    async_load_knowledge,
)

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.typing import ConfigType

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, _config: ConfigType) -> bool:
    """Set up what all lists share."""
    hass.data[DATA_KNOWLEDGE] = await async_load_knowledge(hass)
    async_setup_services(hass)
    async_setup_card_connection(hass)
    await async_setup_card_files(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Smart Groceries."""
    # Stores can also be removed while Smart Groceries is disabled.
    await async_forget_removed(hass, entry)
    entry.async_on_unload(entry.add_update_listener(async_forget_removed))
    async_follow_shopping_lists(hass, entry)
    return True


async def async_unload_entry(_hass: HomeAssistant, _entry: ConfigEntry) -> bool:
    """Unload Smart Groceries."""
    return True


async def async_remove_entry(hass: HomeAssistant, _entry: ConfigEntry) -> None:
    """Forget what was learned, since the stores are removed too."""
    await async_forget_everything(hass)
