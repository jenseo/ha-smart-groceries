"""What has been learned about each store, kept between restarts."""

from typing import TYPE_CHECKING, TypedDict

from homeassistant.helpers.singleton import singleton
from homeassistant.helpers.storage import Store
from homeassistant.util.hass_dict import HassKey

from .const import CONF_SECTIONS, DOMAIN, SUBENTRY_STORE

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

STORAGE_VERSION = 1


class StoreKnowledge(TypedDict):
    """What is known about one store."""

    corrections: dict[str, str]
    """Product to section id. Ids, so that sections can be renamed."""


class Knowledge(TypedDict):
    """Everything that has been learned."""

    stores: dict[str, StoreKnowledge]
    """By subentry id, so that stores can be renamed."""


DATA_KNOWLEDGE: HassKey[Knowledge] = HassKey(DOMAIN)


@singleton(f"{DOMAIN}_storage")
def _storage(hass: HomeAssistant) -> Store[Knowledge]:
    """Return the file, shared so that two changes are never written at once."""
    return Store(hass, STORAGE_VERSION, DOMAIN)


async def async_load_knowledge(hass: HomeAssistant) -> Knowledge:
    """Load what has been learned so far."""
    return await _storage(hass).async_load() or Knowledge(stores={})


async def async_forget_removed(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Forget corrections for stores and sections that no longer exist."""
    section_ids = {
        store.subentry_id: {section["id"] for section in store.data[CONF_SECTIONS]}
        for store in entry.get_subentries_of_type(SUBENTRY_STORE)
    }
    knowledge = hass.data[DATA_KNOWLEDGE]
    remaining = {
        store_id: StoreKnowledge(
            corrections={
                product: section_id
                for product, section_id in store["corrections"].items()
                if section_id in section_ids[store_id]
            }
        )
        for store_id, store in knowledge["stores"].items()
        if store_id in section_ids
    }
    if remaining != knowledge["stores"]:
        knowledge["stores"] = remaining
        await _storage(hass).async_save(knowledge)


async def async_forget_everything(hass: HomeAssistant) -> None:
    """Forget all corrections, also on disk."""
    # Not loaded if the integration was disabled when Home Assistant started.
    if DATA_KNOWLEDGE in hass.data:
        hass.data[DATA_KNOWLEDGE]["stores"] = {}
    await _storage(hass).async_remove()
