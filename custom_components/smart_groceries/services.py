"""Actions."""

from typing import TYPE_CHECKING

import probatio
from homeassistant.components.todo import DOMAIN as TODO_DOMAIN
from homeassistant.components.todo import TodoItem, TodoListEntity
from homeassistant.components.todo.const import DATA_COMPONENT
from homeassistant.const import CONF_ENTITY_ID
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.helpers import config_validation as cv

from .const import ATTR_STORE, CONF_SECTIONS, DOMAIN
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
    entity = hass.data[DATA_COMPONENT].get_entity(entity_id)

    position = {
        section["id"]: index for index, section in enumerate(store.data[CONF_SECTIONS])
    }
    corrections = hass.data[DATA_KNOWLEDGE]["stores"][store.subentry_id]["corrections"]

    def section_position(item: TodoItem) -> int:
        """Return where in the store an item is. Unknown items come last."""
        if (section := corrections.get(item.summary)) is None:
            return len(position)
        return position[section]

    ordered = sorted(entity.todo_items, key=section_position)
    await _async_reorder(entity, [item.uid for item in ordered])


def _find_store(hass: HomeAssistant, entity_id: str, name: str) -> ConfigSubentry:
    """Find a store by name among the stores of a list."""
    return next(
        store
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.data[CONF_ENTITY_ID] == entity_id
        for store in entry.subentries.values()
        if store.title == name
    )


async def _async_reorder(entity: TodoListEntity, uids: list[str]) -> None:
    """Move items so that they come in the given order."""
    previous = None
    for uid in uids:
        await entity.async_move_todo_item(uid, previous)
        previous = uid
