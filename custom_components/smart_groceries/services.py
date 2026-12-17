"""Actions."""

import asyncio
from collections import defaultdict
from typing import TYPE_CHECKING

import probatio
from homeassistant.components.todo import DOMAIN as TODO_DOMAIN
from homeassistant.components.todo import TodoItemStatus
from homeassistant.components.todo.const import (
    ATTR_ITEM,
    ATTR_RENAME,
    ATTR_STATUS,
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
from homeassistant.exceptions import ServiceValidationError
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
from .duplicates import async_remove_duplicates
from .links import is_circular
from .lists import (
    async_sort_after_change,
    async_sort_for,
    can_be_sorted,
    find_current_store,
    find_list,
    find_similar,
    get_current_store,
    get_stores,
    is_left_to_buy,
    list_id,
    product_of,
)
from .products import amount_key, product_key
from .sections import SECTION_OTHER, async_name_of_other, async_names_of_other
from .storage import (
    DATA_KNOWLEDGE,
    async_forget_link,
    async_remember_correction,
    async_remember_link,
    async_remember_shopping_list,
)
from .suggestions import async_suggest_sections

if TYPE_CHECKING:
    from homeassistant.components.todo import TodoItem, TodoListEntity
    from homeassistant.config_entries import ConfigSubentry
    from homeassistant.core import Context

DATA_ADD_LOCKS: HassKey[defaultdict[str, asyncio.Lock]] = HassKey(f"{DOMAIN}_add_locks")
"""By list, so that two of the same thing cannot be added at the same time."""

ADDED = "added"
REPLACED = "replaced"
ALREADY_THERE = "already_there"
"""The same product with the same amount, which is not added again."""
SIMILAR = "similar"
"""The same product with another amount, which the user is asked about first."""

NOT_EMPTY = probatio.All(cv.string, str.strip, probatio.Length(min=1))

SERVICE_ADD_ITEM = "add_item"
ADD_ITEM_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_ENTITY_ID): cv.entity_domain(TODO_DOMAIN),
        probatio.Required(ATTR_ITEM): NOT_EMPTY,
    }
)

SERVICE_SORT = "sort"
LIST_AND_STORE_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_ENTITY_ID): cv.entity_domain(TODO_DOMAIN),
        probatio.Optional(ATTR_STORE): cv.string,
    }
)

SERVICE_SUGGEST_SECTIONS = "suggest_sections"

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
    hass.services.async_register(
        DOMAIN, SERVICE_SORT, _async_sort, LIST_AND_STORE_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_SUGGEST_SECTIONS, _async_suggest_sections, LIST_AND_STORE_SCHEMA
    )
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
    result, similar = await async_add_item(
        hass,
        entity,
        call.data[ATTR_ITEM],
        get_current_store(hass, entity),
        call.context,
        add_too=True,
    )
    return {"added": result == ADDED, "similar": similar_view(similar)}


async def async_add_item(  # noqa: PLR0913
    hass: HomeAssistant,
    entity: TodoListEntity,
    text: str,
    store: ConfigSubentry | None,
    context: Context,
    *,
    add_too: bool,
    replace: str | None = None,
) -> tuple[str, list[TodoItem]]:
    """
    Add an item and sort for a store, unless the same thing is left to buy already.

    The same product with another amount is only added if asked to, or replaces one
    of those items. A checked-off item of the product is unchecked instead of adding
    another. Returns what was done, and what was left to buy of the product.
    """
    async with hass.data[DATA_ADD_LOCKS][list_id(entity)]:
        similar = find_similar(hass, entity, text)
        amount = amount_key(text)
        if any(amount_key(item.summary or "") == amount for item in similar):
            # Such as a checked-off item of it that the user unchecked.
            await _async_remove_duplicates(hass, entity)
            return ALREADY_THERE, similar
        # An item that is gone or checked off since the user chose it is not replaced.
        replaced = next((item for item in similar if item.uid == replace), None)
        if similar and not replaced and not add_too:
            await _async_remove_duplicates(hass, entity)
            return SIMILAR, similar
        # The actions check what the list supports and what the user may change.
        if replaced:
            service = TodoServices.UPDATE_ITEM
            data = {ATTR_ITEM: replaced.uid, ATTR_RENAME: text}
        elif checked_off := _find_checked_off(hass, entity, text):
            service = TodoServices.UPDATE_ITEM
            data = {
                ATTR_ITEM: checked_off.uid,
                ATTR_RENAME: text,
                ATTR_STATUS: TodoItemStatus.NEEDS_ACTION,
            }
        else:
            service, data = TodoServices.ADD_ITEM, {ATTR_ITEM: text}
        await hass.services.async_call(
            TODO_DOMAIN,
            service,
            {CONF_ENTITY_ID: entity.entity_id, **data},
            blocking=True,
            context=context,
        )
        await _async_remove_duplicates(hass, entity)
        await async_sort_after_change(hass, entity, store)
    return (REPLACED if replaced else ADDED), similar


async def _async_remove_duplicates(hass: HomeAssistant, entity: TodoListEntity) -> None:
    """
    Remove duplicates now, and from then on whenever the list changes.

    Only after the change, so that a checked-off item it reuses is still there.
    """
    await async_remember_shopping_list(hass, list_id(entity))
    await async_remove_duplicates(hass, entity)


def _find_checked_off(
    hass: HomeAssistant, entity: TodoListEntity, text: str
) -> TodoItem | None:
    """Find a checked-off item of the same product, whatever the amount."""
    product = product_of(hass, text)
    return next(
        (
            item
            for item in entity.todo_items or ()
            if not is_left_to_buy(item) and product_of(hass, item.summary) == product
        ),
        None,
    )


def similar_view(similar: list[TodoItem]) -> list[dict[str, str | None]]:
    """Return what is left to buy of a product, as answers tell it."""
    return [{"uid": item.uid, "summary": item.summary} for item in similar]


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
    await async_sort_for(hass, entity, _chosen_store(call, entity))


async def _async_suggest_sections(call: ServiceCall) -> None:
    """Ask the AI about products a store does not know, and sort the list."""
    hass = call.hass
    entity = find_list(hass, call.data[CONF_ENTITY_ID])
    store = _chosen_store(call, entity)
    await async_suggest_sections(hass, entity, store, call.context)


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
    if not await async_forget_link(hass, product_key(call.data[ATTR_SPELLING])):
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="not_linked",
            translation_placeholders={"spelling": call.data[ATTR_SPELLING]},
        )


def _chosen_store(call: ServiceCall, entity: TodoListEntity) -> ConfigSubentry:
    """Return the store named in an action, or the current store of the list."""
    if name := call.data.get(ATTR_STORE):
        return _find_store(call.hass, name)
    return find_current_store(call.hass, entity)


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
