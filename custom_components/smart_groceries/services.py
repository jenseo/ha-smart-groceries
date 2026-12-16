"""Actions."""

import asyncio
import logging
from collections import defaultdict
from typing import TYPE_CHECKING, Any

import probatio
from homeassistant.components.todo import DOMAIN as TODO_DOMAIN
from homeassistant.components.todo import (
    TodoItem,
    TodoItemStatus,
    TodoListEntity,
    TodoListEntityFeature,
)
from homeassistant.components.todo.const import (
    ATTR_ITEM,
    DATA_COMPONENT,
    TodoServices,
)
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

from .alphabet import alphabetical_key
from .const import (
    ATTR_PRODUCT,
    ATTR_SECTION,
    ATTR_SPELLING,
    ATTR_STORE,
    CONF_SECTIONS,
    DOMAIN,
    SUBENTRY_STORE,
)
from .links import is_circular, linked_product, section_of
from .products import amount_key, product_key
from .sections import SECTION_OTHER, async_section_names
from .storage import (
    DATA_KNOWLEDGE,
    async_forget_link,
    async_remember_correction,
    async_remember_current_store,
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
    entity = _find_list(hass, call.data[CONF_ENTITY_ID])
    text = call.data[ATTR_ITEM]
    async with hass.data[DATA_ADD_LOCKS][_list_id(entity)]:
        similar = _find_similar(hass, entity, text)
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
            store = _get_current_store(hass, entity)
            if store and _can_be_sorted(entity):
                try:
                    await _async_sort_for(hass, entity, store)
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
    entity = _find_list(hass, call.data[CONF_ENTITY_ID])
    if not _can_be_sorted(entity):
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="list_cannot_be_sorted",
            translation_placeholders={"list": entity.entity_id},
        )
    if name := call.data.get(ATTR_STORE):
        store = _find_store(hass, name)
    else:
        store = _find_current_store(hass, entity)
    await _async_sort_for(hass, entity, store)


async def _async_correct_section(call: ServiceCall) -> None:
    """Remember which section a product belongs to in a store."""
    hass = call.hass
    name_of_other = (await async_section_names(hass))[SECTION_OTHER]
    store = _find_store(hass, call.data[ATTR_STORE])
    section_id = _find_section(store, call.data[ATTR_SECTION], name_of_other)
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


async def _async_sort_for(
    hass: HomeAssistant, entity: TodoListEntity, store: ConfigSubentry
) -> None:
    """Sort a list for a store, which becomes its current store."""
    position = {
        section["id"]: index for index, section in enumerate(store.data[CONF_SECTIONS])
    }
    knowledge = hass.data[DATA_KNOWLEDGE]
    links = knowledge["links"]
    store_knowledge = knowledge["stores"].get(store.subentry_id)
    corrections = store_knowledge["corrections"] if store_knowledge else {}

    def sort_key(item: TodoItem) -> tuple[int, Any]:
        """Sort by section, with unknown items last, and then by product."""
        key = _product_of(hass, item.summary)
        section = position.get(section_of(corrections, links, key), len(position))
        return section, alphabetical_key(key, hass.config.language)

    current = list(entity.todo_items)
    left_to_buy = sorted(filter(_is_left_to_buy, current), key=sort_key)
    next_to_buy = iter(left_to_buy)
    wanted = [next(next_to_buy) if _is_left_to_buy(item) else item for item in current]
    await _async_reorder(entity, current, wanted)
    await async_remember_current_store(hass, _list_id(entity), store.subentry_id)


def _product_of(hass: HomeAssistant, text: str | None) -> str:
    """Return the product key of an item, which is the same for linked spellings."""
    return linked_product(hass.data[DATA_KNOWLEDGE]["links"], product_key(text or ""))


def _find_similar(
    hass: HomeAssistant, entity: TodoListEntity, text: str
) -> list[TodoItem]:
    """Find what is left to buy of the same product, whatever the amount."""
    product = _product_of(hass, text)
    return [
        item
        for item in filter(_is_left_to_buy, entity.todo_items)
        if _product_of(hass, item.summary) == product
    ]


def _is_left_to_buy(item: TodoItem) -> bool:
    """Return whether an item is not checked off."""
    return item.status == TodoItemStatus.NEEDS_ACTION


def _get_stores(hass: HomeAssistant) -> list[ConfigSubentry]:
    """Return all stores."""
    return [
        store
        for entry in hass.config_entries.async_loaded_entries(DOMAIN)
        for store in entry.get_subentries_of_type(SUBENTRY_STORE)
    ]


def _list_id(entity: TodoListEntity) -> str:
    """Return an id that stays the same when the list is renamed, if it has one."""
    return entity.registry_entry.id if entity.registry_entry else entity.entity_id


def _get_current_store(
    hass: HomeAssistant, entity: TodoListEntity
) -> ConfigSubentry | None:
    """Return the store a list was last sorted for, or the only one there is."""
    stores = _get_stores(hass)
    if len(stores) == 1:
        return stores[0]
    current = hass.data[DATA_KNOWLEDGE]["current_stores"].get(_list_id(entity))
    return next((store for store in stores if store.subentry_id == current), None)


def _find_current_store(hass: HomeAssistant, entity: TodoListEntity) -> ConfigSubentry:
    """Find the current store of a list, or explain why there is none."""
    if store := _get_current_store(hass, entity):
        return store
    stores = _get_stores(hass)
    if not stores:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="no_stores"
        )
    raise ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key="no_current_store",
        translation_placeholders={
            "list": entity.entity_id,
            "stores": ", ".join(store.title for store in stores),
        },
    )


def _find_store(hass: HomeAssistant, name: str) -> ConfigSubentry:
    """Find a store by name."""
    for store in _get_stores(hass):
        if store.title == name:
            return store
    raise ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key="store_not_found",
        translation_placeholders={"store": name},
    )


def _find_section(store: ConfigSubentry, name: str, name_of_other: str) -> str:
    """Find the id of a section in a store by name."""
    for section in store.data[CONF_SECTIONS]:
        if section[CONF_NAME] == name:
            return section[CONF_ID]
    if name == name_of_other:
        return SECTION_OTHER
    names = [section[CONF_NAME] for section in store.data[CONF_SECTIONS]]
    raise ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key="section_not_found",
        translation_placeholders={
            "store": store.title,
            "section": name,
            "sections": ", ".join([*names, name_of_other]),
        },
    )


def _find_list(hass: HomeAssistant, entity_id: str) -> TodoListEntity:
    """Find a to-do list that is available right now."""
    entity = hass.data[DATA_COMPONENT].get_entity(entity_id)
    if entity is None or not entity.available or entity.todo_items is None:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="list_not_available",
            translation_placeholders={"list": entity_id},
        )
    return entity


def _can_be_sorted(entity: TodoListEntity) -> bool:
    """Return whether the order of the items can be changed."""
    features = entity.supported_features or 0
    return bool(features & TodoListEntityFeature.MOVE_TODO_ITEM)


async def _async_reorder(
    entity: TodoListEntity, current: list[TodoItem], wanted: list[TodoItem]
) -> None:
    """
    Move items from the current order to the wanted order.

    Checked-off items have the same place in both, and are never moved. Items that
    already come after the right item are left alone.
    """
    uids = [item.uid for item in current]
    previous = None
    for item in wanted:
        if _is_left_to_buy(item):
            index = uids.index(item.uid)
            if previous != (uids[index - 1] if index else None):
                await entity.async_move_todo_item(item.uid, previous)
                uids.remove(item.uid)
                uids.insert(uids.index(previous) + 1 if previous else 0, item.uid)
        previous = item.uid
