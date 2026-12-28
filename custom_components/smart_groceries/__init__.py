"""Sort an existing to-do list in the order you walk through a store."""

from typing import TYPE_CHECKING

from homeassistant.helpers import config_validation as cv

from .card_connection import async_setup_card_connection
from .card_files import async_setup_card_files
from .common_products import async_load_common_products
from .const import DOMAIN
from .following import async_follow_shopping_lists
from .services import async_setup_services
from .storage import (
    DATA_KNOWLEDGE,
    async_copy_to_new_stores,
    async_forget_everything,
    async_forget_removed,
    async_load_knowledge,
    async_use_built_in_sections,
)

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.typing import ConfigType

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, _config: ConfigType) -> bool:
    """Set up what all lists share."""
    hass.data[DATA_KNOWLEDGE] = await async_load_knowledge(hass)
    await async_load_common_products(hass)
    async_setup_services(hass)
    async_setup_card_connection(hass)
    await async_setup_card_files(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Smart Groceries."""
    await async_use_built_in_sections(hass, entry)
    # Stores can also be added and removed while Smart Groceries is disabled.
    await _async_stores_changed(hass, entry)
    entry.async_on_unload(entry.add_update_listener(_async_stores_changed))
    async_follow_shopping_lists(hass, entry)
    return True


async def _async_stores_changed(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Copy what is known to stores started from another, and forget what is gone."""
    await async_copy_to_new_stores(hass, entry)
    await async_forget_removed(hass, entry)


async def async_unload_entry(_hass: HomeAssistant, _entry: ConfigEntry) -> bool:
    """Unload Smart Groceries."""
    return True


async def async_remove_entry(hass: HomeAssistant, _entry: ConfigEntry) -> None:
    """Forget what was learned, since the stores are removed too."""
    await async_forget_everything(hass)
