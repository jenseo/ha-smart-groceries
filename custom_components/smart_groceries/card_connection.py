"""What the card is told about a list, and what it can ask for."""

from typing import TYPE_CHECKING, Any

import probatio
from homeassistant.components import websocket_api
from homeassistant.components.todo import DOMAIN as TODO_DOMAIN
from homeassistant.components.todo import TodoItemStatus, TodoListEntity
from homeassistant.config_entries import SIGNAL_CONFIG_ENTRY_CHANGED
from homeassistant.const import CONF_ENTITY_ID, CONF_ID, CONF_NAME, CONF_TYPE
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_track_state_change_event

from .const import ATTR_STORE, CONF_SECTIONS, DOMAIN
from .lists import (
    async_sort_for,
    can_be_sorted,
    find_list,
    get_current_store,
    get_list,
    get_stores,
    in_store_order,
    is_in_store_order,
    list_id,
    section_of_item,
)
from .sections import SECTION_OTHER, async_section_names
from .storage import SIGNAL_KNOWLEDGE_CHANGED, async_remember_current_store

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.config_entries import (
        ConfigEntry,
        ConfigEntryChange,
        ConfigSubentry,
    )


@callback
def async_setup_card_connection(hass: HomeAssistant) -> None:
    """Register what the card can ask for."""
    websocket_api.async_register_command(hass, _async_subscribe)
    websocket_api.async_register_command(hass, _async_use_store)


@websocket_api.websocket_command(
    {
        probatio.Required(CONF_TYPE): f"{DOMAIN}/list/subscribe",
        probatio.Required(CONF_ENTITY_ID): cv.entity_domain(TODO_DOMAIN),
    }
)
@websocket_api.async_response
async def _async_subscribe(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Tell the card about a list."""
    name_of_other = (await async_section_names(hass))[SECTION_OTHER]

    @callback
    def send(view: dict[str, Any]) -> None:
        """Tell the card what to show."""
        connection.send_event(msg[CONF_ID], view)

    connection.send_result(msg[CONF_ID])
    shown_list = _ShownList(hass, msg[CONF_ENTITY_ID], name_of_other, send)
    connection.subscriptions[msg[CONF_ID]] = shown_list.async_start()


@websocket_api.websocket_command(
    {
        probatio.Required(CONF_TYPE): f"{DOMAIN}/list/use_store",
        probatio.Required(CONF_ENTITY_ID): cv.entity_domain(TODO_DOMAIN),
        probatio.Required(ATTR_STORE): cv.string,
    }
)
@websocket_api.async_response
async def _async_use_store(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Make a store the current one of a list, and sort the list if possible."""
    entity = find_list(hass, msg[CONF_ENTITY_ID])
    store = next(
        (store for store in get_stores(hass) if store.subentry_id == msg[ATTR_STORE]),
        None,
    )
    if store is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="store_removed"
        )
    if can_be_sorted(entity):
        await async_sort_for(hass, entity, store)
    else:
        await async_remember_current_store(hass, list_id(entity), store.subentry_id)
    connection.send_result(msg[CONF_ID])


class _ShownList:
    """A list that is shown in a card, which is told when it should look different."""

    def __init__(
        self,
        hass: HomeAssistant,
        entity_id: str,
        name_of_other: str,
        send: Callable[[dict[str, Any]], None],
    ) -> None:
        """Remember what to show, and how to tell the card."""
        self._hass = hass
        self._entity_id = entity_id
        self._name_of_other = name_of_other
        self._send = send
        self._entity: TodoListEntity | None = None
        self._stop_following_items: CALLBACK_TYPE | None = None
        self._last_sent: dict[str, Any] | None = None

    @callback
    def async_start(self) -> CALLBACK_TYPE:
        """Show the list and follow all that matters for it, until stopped."""
        stop_following = [
            async_track_state_change_event(
                self._hass, self._entity_id, self._async_changed
            ),
            async_dispatcher_connect(
                self._hass, SIGNAL_KNOWLEDGE_CHANGED, self._async_changed
            ),
            async_dispatcher_connect(
                self._hass, SIGNAL_CONFIG_ENTRY_CHANGED, self._async_entry_changed
            ),
        ]
        self._async_changed()

        @callback
        def stop() -> None:
            """Stop following everything."""
            for stop_one in stop_following:
                stop_one()
            if self._stop_following_items:
                self._stop_following_items()

        return stop

    @callback
    def _async_entry_changed(
        self, _change: ConfigEntryChange, entry: ConfigEntry
    ) -> None:
        """Follow the stores, which can be added, changed and removed."""
        if entry.domain == DOMAIN:
            self._async_changed()

    @callback
    def _async_changed(self, *_: Any) -> None:
        """Tell the card, unless it would look the same."""
        self._async_follow_items()
        view = _view(self._hass, self._entity, self._name_of_other)
        if view != self._last_sent:
            self._last_sent = view
            self._send(view)

    @callback
    def _async_follow_items(self) -> None:
        """Follow the items, also after the list has been reloaded."""
        entity = get_list(self._hass, self._entity_id)
        if entity is not self._entity:
            if self._stop_following_items:
                self._stop_following_items()
            self._entity = entity
            self._stop_following_items = (
                entity.async_subscribe_updates(self._async_changed) if entity else None
            )


def _view(
    hass: HomeAssistant, entity: TodoListEntity | None, name_of_other: str
) -> dict[str, Any]:
    """Return everything the card shows, with the items in the order to show them."""
    stores = get_stores(hass)
    store = (entity and get_current_store(hass, entity)) or next(iter(stores), None)
    items = entity.todo_items if entity else None
    if items and store:
        items = in_store_order(hass, store, items)
    return {
        "stores": [_store_view(store, name_of_other) for store in stores],
        "store": store.subentry_id if store else None,
        "needs_sorting": bool(
            entity
            and store
            and can_be_sorted(entity)
            and not is_in_store_order(hass, store, entity)
        ),
        # None when the list is not available, which is not the same as empty.
        "items": items
        and [
            {
                "uid": item.uid,
                "summary": item.summary,
                "completed": item.status == TodoItemStatus.COMPLETED,
                "section": section_of_item(hass, store, item) if store else None,
            }
            for item in items
        ],
    }


def _store_view(store: ConfigSubentry, name_of_other: str) -> dict[str, Any]:
    """Return a store with all its sections, including "Other"."""
    return {
        "id": store.subentry_id,
        "name": store.title,
        "sections": [
            *store.data[CONF_SECTIONS],
            {CONF_ID: SECTION_OTHER, CONF_NAME: name_of_other},
        ],
    }
