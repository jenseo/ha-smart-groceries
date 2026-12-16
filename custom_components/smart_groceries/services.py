"""Actions."""

from typing import TYPE_CHECKING

import probatio
from homeassistant.components.todo import DOMAIN as TODO_DOMAIN
from homeassistant.components.todo import (
    TodoItem,
    TodoItemStatus,
    TodoListEntity,
    TodoListEntityFeature,
)
from homeassistant.components.todo.const import DATA_COMPONENT
from homeassistant.const import CONF_ENTITY_ID
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv

from .const import ATTR_STORE, CONF_SECTIONS, DOMAIN, SUBENTRY_STORE
from .storage import DATA_KNOWLEDGE

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigSubentry

SERVICE_SORT = "sort"
SORT_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_ENTITY_ID): cv.entity_domain(TODO_DOMAIN),
        probatio.Required(ATTR_STORE): cv.string,
    }
)


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the actions."""
    hass.services.async_register(DOMAIN, SERVICE_SORT, _async_sort, SORT_SCHEMA)


async def _async_sort(call: ServiceCall) -> None:
    """Sort a list in the order you walk through a store."""
    hass = call.hass
    entity_id = call.data[CONF_ENTITY_ID]
    store = _find_store(hass, entity_id, call.data[ATTR_STORE])
    entity = _find_list(hass, entity_id)

    position = {
        section["id"]: index for index, section in enumerate(store.data[CONF_SECTIONS])
    }
    knowledge = hass.data[DATA_KNOWLEDGE]["stores"].get(store.subentry_id)
    corrections = knowledge["corrections"] if knowledge else {}

    def section_position(item: TodoItem) -> int:
        """Return where in the store an item is. Unknown items come last."""
        return position.get(corrections.get(item.summary), len(position))

    left_to_buy = [
        item for item in entity.todo_items if item.status == TodoItemStatus.NEEDS_ACTION
    ]
    await _async_reorder(entity, left_to_buy, sorted(left_to_buy, key=section_position))


def _find_store(hass: HomeAssistant, entity_id: str, name: str) -> ConfigSubentry:
    """Find a store by name among the stores of a list."""
    entries = [
        entry
        for entry in hass.config_entries.async_loaded_entries(DOMAIN)
        if entry.data[CONF_ENTITY_ID] == entity_id
    ]
    if not entries:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="list_not_set_up",
            translation_placeholders={"list": entity_id},
        )
    for entry in entries:
        for store in entry.get_subentries_of_type(SUBENTRY_STORE):
            if store.title == name:
                return store
    raise ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key="store_not_found",
        translation_placeholders={"list": entity_id, "store": name},
    )


def _find_list(hass: HomeAssistant, entity_id: str) -> TodoListEntity:
    """Find a to-do list that can be sorted right now."""
    entity = hass.data[DATA_COMPONENT].get_entity(entity_id)
    if entity is None or not entity.available or entity.todo_items is None:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="list_not_available",
            translation_placeholders={"list": entity_id},
        )
    if not (entity.supported_features or 0) & TodoListEntityFeature.MOVE_TODO_ITEM:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="list_cannot_be_sorted",
            translation_placeholders={"list": entity_id},
        )
    return entity


async def _async_reorder(
    entity: TodoListEntity, current: list[TodoItem], wanted: list[TodoItem]
) -> None:
    """
    Move items from the current order to the wanted order.

    Items that are already in place are left alone.
    """
    uids = [item.uid for item in current]
    previous = None
    for index, item in enumerate(wanted):
        if uids[index] != item.uid:
            await entity.async_move_todo_item(item.uid, previous)
            uids.remove(item.uid)
            uids.insert(index, item.uid)
        previous = item.uid
