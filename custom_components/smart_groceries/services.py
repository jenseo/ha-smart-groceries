"""Actions."""

import asyncio
import logging
from collections import defaultdict
from typing import TYPE_CHECKING

import probatio
from homeassistant.components.todo import DOMAIN as TODO_DOMAIN
from homeassistant.components.todo.const import ATTR_ITEM, TodoServices
from homeassistant.const import CONF_ENTITY_ID, CONF_ID, CONF_NAME
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.util.hass_dict import HassKey

from .const import (
    ATTR_PRODUCT,
    ATTR_SECTION,
    ATTR_SPELLING,
    ATTR_STORE,
    CONF_SECTIONS,
    DOMAIN,
)
from .links import is_circular
from .lists import (
    async_sort_for,
    can_be_sorted,
    find_current_store,
    find_list,
    find_similar,
    get_current_store,
    get_stores,
    list_id,
)
from .products import amount_key, product_key
from .sections import SECTION_OTHER, async_name_of_other, async_names_of_other
from .storage import (
    DATA_KNOWLEDGE,
    async_forget_link,
    async_remember_correction,
    async_remember_link,
)

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigSubentry

DATA_ADD_LOCKS: HassKey[defaultdict[str, asyncio.Lock]] = HassKey(f"{DOMAIN}_add_locks")
"""By list, so that two of the same thing cannot be added at the same time."""

_LOGGER = logging.getLogger(__name__)

NOT_EMPTY = probatio.All(cv.string, str.strip, probatio.Length(min=1))

SERVICE_ADD_ITEM = "add_item"
ADD_ITEM_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_ENTITY_ID): cv.entity_domain(TODO_DOMAIN),
        probatio.Required(ATTR_ITEM): NOT_EMPTY,
    }
)

SERVICE_SORT = "sort"
SORT_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_ENTITY_ID): cv.entity_domain(TODO_DOMAIN),
        probatio.Optional(ATTR_STORE): cv.string,
    }
)

SERVICE_CORRECT_SECTION = "correct_section"
CORRECT_SECTION_SCHEMA = probatio.Schema(
    {
        probatio.Required(ATTR_PRODUCT): NOT_EMPTY,
        probatio.Required(ATTR_SECTION): cv.string,
        probatio.Required(ATTR_STORE): cv.string,
    }
)

SERVICE_LINK_SPELLING = "link_spelling"
LINK_SPELLING_SCHEMA = probatio.Schema(
    {
        probatio.Required(ATTR_SPELLING): NOT_EMPTY,
        probatio.Required(ATTR_PRODUCT): NOT_EMPTY,
    }
)

SERVICE_UNLINK_SPELLING = "unlink_spelling"
UNLINK_SPELLING_SCHEMA = probatio.Schema({probatio.Required(ATTR_SPELLING): NOT_EMPTY})


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the actions."""
    hass.data[DATA_ADD_LOCKS] = defaultdict(asyncio.Lock)
    hass.services.async_register(
        DOMAIN,
        SERVICE_ADD_ITEM,
        _async_add_item,
        ADD_ITEM_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(DOMAIN, SERVICE_SORT, _async_sort, SORT_SCHEMA)
    hass.services.async_register(
        DOMAIN,
        SERVICE_CORRECT_SECTION,
        _async_correct_section,
        CORRECT_SECTION_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN, SERVICE_LINK_SPELLING, _async_link_spelling, LINK_SPELLING_SCHEMA
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_UNLINK_SPELLING,
        _async_unlink_spelling,
        UNLINK_SPELLING_SCHEMA,
    )


async def _async_add_item(call: ServiceCall) -> ServiceResponse:
    """Add an item to a list, unless the same thing is left to buy already."""
    hass = call.hass
    entity = find_list(hass, call.data[CONF_ENTITY_ID])
    text = call.data[ATTR_ITEM]
    async with hass.data[DATA_ADD_LOCKS][list_id(entity)]:
        similar = find_similar(hass, entity, text)
        amount = amount_key(text)
        is_new = all(amount_key(item.summary or "") != amount for item in similar)
        if is_new:
            # The action checks what the list supports and what the user may change.
            await hass.services.async_call(
                TODO_DOMAIN,
                TodoServices.ADD_ITEM,
                {CONF_ENTITY_ID: entity.entity_id, ATTR_ITEM: text},
                blocking=True,
                context=call.context,
            )
            store = get_current_store(hass, entity)
            if store and can_be_sorted(entity):
                try:
                    await async_sort_for(hass, entity, store)
                except HomeAssistantError as error:
                    # The item was added, so the answer has to say so.
                    _LOGGER.warning(
                        "%s could not be sorted: %s", entity.entity_id, error
                    )
    return {
        "added": is_new,
        "similar": [{"uid": item.uid, "summary": item.summary} for item in similar],
    }


async def _async_sort(call: ServiceCall) -> None:
    """Sort a list in the order you walk through a store."""
    hass = call.hass
    entity = find_list(hass, call.data[CONF_ENTITY_ID])
    if not can_be_sorted(entity):
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="list_cannot_be_sorted",
            translation_placeholders={"list": entity.entity_id},
        )
    if name := call.data.get(ATTR_STORE):
        store = _find_store(hass, name)
    else:
        store = find_current_store(hass, entity)
    await async_sort_for(hass, entity, store)


async def _async_correct_section(call: ServiceCall) -> None:
    """Remember which section a product belongs to in a store."""
    hass = call.hass
    store = _find_store(hass, call.data[ATTR_STORE])
    name = call.data[ATTR_SECTION]
    section_id = _find_section_id(store, name)
    if section_id is None and name in await async_names_of_other(hass):
        section_id = SECTION_OTHER
    if section_id is None:
        sections = [section[CONF_NAME] for section in store.data[CONF_SECTIONS]]
        other = await async_name_of_other(hass, hass.config.language)
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="section_not_found",
            translation_placeholders={
                "store": store.title,
                "section": name,
                "sections": ", ".join([*sections, other]),
            },
        )
    product = product_key(call.data[ATTR_PRODUCT])
    await async_remember_correction(hass, store.subentry_id, product, section_id)


async def _async_link_spelling(call: ServiceCall) -> None:
    """Remember that a spelling means a product, in all stores."""
    hass = call.hass
    spelling = product_key(call.data[ATTR_SPELLING])
    product = product_key(call.data[ATTR_PRODUCT])
    if is_circular(hass.data[DATA_KNOWLEDGE]["links"], spelling, product):
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="already_same_product",
            translation_placeholders={
                "spelling": call.data[ATTR_SPELLING],
                "product": call.data[ATTR_PRODUCT],
            },
        )
    await async_remember_link(hass, spelling, product)


async def _async_unlink_spelling(call: ServiceCall) -> None:
    """Make a spelling a product of its own again."""
    hass = call.hass
    spelling = product_key(call.data[ATTR_SPELLING])
    if spelling not in hass.data[DATA_KNOWLEDGE]["links"]:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="not_linked",
            translation_placeholders={"spelling": call.data[ATTR_SPELLING]},
        )
    await async_forget_link(hass, spelling)


def _find_store(hass: HomeAssistant, name: str) -> ConfigSubentry:
    """Find a store by name."""
    for store in get_stores(hass):
        if store.title == name:
            return store
    raise ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key="store_not_found",
        translation_placeholders={"store": name},
    )


def _find_section_id(store: ConfigSubentry, name: str) -> str | None:
    """Return the id of a section in a store by name, if there is one."""
    for section in store.data[CONF_SECTIONS]:
        if section[CONF_NAME] == name:
            return section[CONF_ID]
    return None
