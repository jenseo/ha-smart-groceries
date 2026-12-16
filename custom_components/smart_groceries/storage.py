"""What has been learned about each store, kept between restarts."""

from typing import TYPE_CHECKING, TypedDict

from homeassistant.helpers.storage import Store
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN

if TYPE_CHECKING:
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


async def async_load_knowledge(hass: HomeAssistant) -> Knowledge:
    """Load what has been learned so far."""
    store: Store[Knowledge] = Store(hass, STORAGE_VERSION, DOMAIN)
    return await store.async_load() or Knowledge(stores={})
