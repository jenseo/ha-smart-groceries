"""
One product once on each list used for shopping, with checked-off items as history.

Duplicates that bypass Smart Groceries are removed when nothing is lost. Items are the
same product only if their product keys are, or by a link, never by what the AI said.
"""

import logging
from collections import defaultdict
from typing import TYPE_CHECKING, Any

from homeassistant.components.todo import TodoItemStatus
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN
from .lists import (
    can_delete,
    change_lock,
    get_list,
    is_left_to_buy,
    list_id,
    note_of,
    product_of,
)
from .products import amount_key
from .storage import DATA_KNOWLEDGE, SIGNAL_KNOWLEDGE_CHANGED

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.components.todo import TodoItem, TodoListEntity
    from homeassistant.config_entries import ConfigEntry

DATA_FOLLOWED: HassKey[dict[str, _FollowedList]] = HassKey(f"{DOMAIN}_followed")
"""The shopping lists whose duplicates are removed, by list id."""

_LOGGER = logging.getLogger(__name__)


def duplicates(
    items: list[TodoItem],
    product_of: Callable[[str], str],
    known: dict[str, TodoItemStatus] | None,
) -> list[TodoItem]:
    """
    Return the items to remove, since another item says the same.

    Known is the status of each item after duplicates were last removed, or None if
    they have not been since the list was loaded. Of
    items left to buy with the same amount and note, the one that was there first stays.
    Of checked-off items, the one checked off last stays. A checked-off item goes if its
    product is left to buy. Items left to buy with different amounts or notes all stay.
    """
    known = known or {}
    position = {item.uid: index for index, item in enumerate(items)}

    def was_there_first(item: TodoItem) -> tuple[bool, int]:
        """Return what puts the item that was left to buy first lowest."""
        return known.get(item.uid) != TodoItemStatus.NEEDS_ACTION, position[item.uid]

    def checked_off_last(item: TodoItem) -> tuple[bool, float, int]:
        """
        Return what puts the item checked off last highest.

        That is one checked off since the last cleanup, or else by the time the list
        gives, or else by the place in the list.
        """
        return (
            bool(known) and known.get(item.uid) != TodoItemStatus.COMPLETED,
            item.completed.timestamp() if item.completed else 0,
            position[item.uid],
        )

    removed: list[TodoItem] = []
    for same_product in _grouped(items, lambda item: product_of(item.summary or "")):
        left_to_buy = [item for item in same_product if is_left_to_buy(item)]
        if not left_to_buy:
            kept = max(same_product, key=checked_off_last)
            removed += (item for item in same_product if item is not kept)
            continue
        removed += (item for item in same_product if not is_left_to_buy(item))
        for same_thing in _grouped(
            left_to_buy, lambda item: (amount_key(item.summary or ""), note_of(item))
        ):
            kept = min(same_thing, key=was_there_first)
            removed += (item for item in same_thing if item is not kept)
    return removed


def _grouped(
    items: list[TodoItem], key: Callable[[TodoItem], Any]
) -> list[list[TodoItem]]:
    """Return the items in groups with the same key."""
    groups: defaultdict[Any, list[TodoItem]] = defaultdict(list)
    for item in items:
        groups[key(item)].append(item)
    return list(groups.values())


@callback
def async_follow_shopping_lists(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remove duplicates from shopping lists when they change, until unloaded."""
    followed = hass.data[DATA_FOLLOWED] = {}

    @callback
    def follow_new() -> None:
        """Follow lists that were just used for shopping."""
        registry = er.async_get(hass)
        for shopping_list in hass.data[DATA_KNOWLEDGE]["shopping_lists"]:
            if shopping_list not in followed:
                registry_entry = registry.entities.get_entry(shopping_list)
                entity_id = (
                    registry_entry.entity_id if registry_entry else shopping_list
                )
                followed[shopping_list] = _FollowedList(hass, entity_id)

    @callback
    def follow_renamed(event: Event[er.EventEntityRegistryUpdatedData]) -> None:
        """Follow a list by its new entity id."""
        old_entity_id = event.data.get("old_entity_id")
        if event.data["action"] != "update" or old_entity_id is None:
            return
        for shopping_list, followed_list in list(followed.items()):
            if followed_list.entity_id == old_entity_id:
                followed.pop(shopping_list).stop()
                follow_new()

    @callback
    def stop() -> None:
        """Stop following all lists."""
        for shopping_list in followed.values():
            shopping_list.stop()
        followed.clear()

    entry.async_on_unload(
        async_dispatcher_connect(hass, SIGNAL_KNOWLEDGE_CHANGED, follow_new)
    )
    entry.async_on_unload(
        hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, follow_renamed)
    )
    entry.async_on_unload(stop)
    follow_new()


async def async_remove_duplicates(hass: HomeAssistant, entity: TodoListEntity) -> None:
    """
    Remove duplicates from a list now, if it is used for shopping.

    Only while holding its change lock, as when an item is added.
    """
    if shopping_list := hass.data.get(DATA_FOLLOWED, {}).get(list_id(entity)):
        await shopping_list.async_remove_duplicates()


class _FollowedList:
    """A shopping list whose duplicates are removed whenever it changes."""

    def __init__(self, hass: HomeAssistant, entity_id: str) -> None:
        """Start following the list, also after it has been reloaded."""
        self._hass = hass
        self.entity_id = entity_id
        self._entity: TodoListEntity | None = None
        self._stop_following_items: CALLBACK_TYPE | None = None
        self._known: dict[str, TodoItemStatus] | None = None
        self._waiting = False
        self._stop_following_state = async_track_state_change_event(
            hass, entity_id, self._async_changed
        )
        self._async_changed()

    @callback
    def stop(self) -> None:
        """Stop following the list."""
        self._stop_following_state()
        if self._stop_following_items:
            self._stop_following_items()

    @callback
    def _async_changed(self, *_: Any) -> None:
        """Remove duplicates soon, once for changes that come together."""
        entity = get_list(self._hass, self.entity_id)
        if entity is not self._entity:
            if self._stop_following_items:
                self._stop_following_items()
            self._entity = entity
            self._known = None
            self._stop_following_items = (
                entity.async_subscribe_updates(self._async_changed) if entity else None
            )
        if entity and not self._waiting:
            self._waiting = True
            # Not while the list is still telling about the change.
            self._hass.async_create_task(self._async_soon(entity), eager_start=False)

    async def _async_soon(self, entity: TodoListEntity) -> None:
        """Remove duplicates once nothing else changes the items."""
        async with change_lock(self._hass, entity):
            await self.async_remove_duplicates()

    async def async_remove_duplicates(self) -> None:
        """Remove what says the same as another item, and remember the rest."""
        self._waiting = False
        entity = self._entity
        if entity is None or entity.todo_items is None:
            return
        items = list(entity.todo_items)
        removed = (
            duplicates(items, lambda text: product_of(self._hass, text), self._known)
            if can_delete(entity)
            else []
        )
        removed_uids = [item.uid for item in removed if item.uid]
        self._known = {
            item.uid: item.status
            for item in items
            if item.uid and item.uid not in removed_uids
        }
        if removed_uids:
            try:
                await entity.async_delete_todo_items(removed_uids)
            except HomeAssistantError as error:
                _LOGGER.warning(
                    "Duplicates on %s could not be removed: %s", self.entity_id, error
                )
