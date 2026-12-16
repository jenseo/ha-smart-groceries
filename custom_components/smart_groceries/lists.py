"""What stores mean for a list: which one is current, and the order of the items."""

from typing import TYPE_CHECKING, Any

from homeassistant.components.todo import (
    TodoItem,
    TodoItemStatus,
    TodoListEntity,
    TodoListEntityFeature,
)
from homeassistant.components.todo.const import DATA_COMPONENT
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from .alphabet import alphabetical_key
from .const import CONF_SECTIONS, DOMAIN, SUBENTRY_STORE
from .links import linked_product, section_of
from .products import product_key
from .storage import DATA_KNOWLEDGE, async_remember_current_store

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigSubentry
    from homeassistant.core import HomeAssistant


async def async_sort_for(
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
        key = product_of(hass, item.summary)
        section = position.get(section_of(corrections, links, key), len(position))
        return section, alphabetical_key(key, hass.config.language)

    current = list(entity.todo_items)
    left_to_buy = sorted(filter(is_left_to_buy, current), key=sort_key)
    next_to_buy = iter(left_to_buy)
    wanted = [next(next_to_buy) if is_left_to_buy(item) else item for item in current]
    await _async_reorder(entity, current, wanted)
    await async_remember_current_store(hass, list_id(entity), store.subentry_id)


def product_of(hass: HomeAssistant, text: str | None) -> str:
    """Return the product key of an item, which is the same for linked spellings."""
    return linked_product(hass.data[DATA_KNOWLEDGE]["links"], product_key(text or ""))


def find_similar(
    hass: HomeAssistant, entity: TodoListEntity, text: str
) -> list[TodoItem]:
    """Find what is left to buy of the same product, whatever the amount."""
    product = product_of(hass, text)
    return [
        item
        for item in filter(is_left_to_buy, entity.todo_items)
        if product_of(hass, item.summary) == product
    ]


def is_left_to_buy(item: TodoItem) -> bool:
    """Return whether an item is not checked off."""
    return item.status == TodoItemStatus.NEEDS_ACTION


def get_stores(hass: HomeAssistant) -> list[ConfigSubentry]:
    """Return all stores."""
    return [
        store
        for entry in hass.config_entries.async_loaded_entries(DOMAIN)
        for store in entry.get_subentries_of_type(SUBENTRY_STORE)
    ]


def list_id(entity: TodoListEntity) -> str:
    """Return an id that stays the same when the list is renamed, if it has one."""
    return entity.registry_entry.id if entity.registry_entry else entity.entity_id


def get_current_store(
    hass: HomeAssistant, entity: TodoListEntity
) -> ConfigSubentry | None:
    """Return the store a list was last sorted for, or the only one there is."""
    stores = get_stores(hass)
    if len(stores) == 1:
        return stores[0]
    current = hass.data[DATA_KNOWLEDGE]["current_stores"].get(list_id(entity))
    return next((store for store in stores if store.subentry_id == current), None)


def find_current_store(hass: HomeAssistant, entity: TodoListEntity) -> ConfigSubentry:
    """Find the current store of a list, or explain why there is none."""
    if store := get_current_store(hass, entity):
        return store
    stores = get_stores(hass)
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


def find_list(hass: HomeAssistant, entity_id: str) -> TodoListEntity:
    """Find a to-do list that is available right now."""
    entity = hass.data[DATA_COMPONENT].get_entity(entity_id)
    if entity is None or not entity.available or entity.todo_items is None:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="list_not_available",
            translation_placeholders={"list": entity_id},
        )
    return entity


def can_be_sorted(entity: TodoListEntity) -> bool:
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
        if is_left_to_buy(item):
            index = uids.index(item.uid)
            if previous != (uids[index - 1] if index else None):
                await entity.async_move_todo_item(item.uid, previous)
                uids.remove(item.uid)
                uids.insert(uids.index(previous) + 1 if previous else 0, item.uid)
        previous = item.uid
