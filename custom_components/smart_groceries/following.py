"""
Lists used for shopping are followed, to tidy up after what bypasses Smart Groceries.

Duplicates are removed when nothing is lost, and new items are moved to their place.
"""

import logging
from typing import TYPE_CHECKING, Any

from homeassistant.components.todo import TodoItemStatus
from homeassistant.core import CALLBACK_TYPE, Event, HassJob, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN
from .duplicates import duplicates
from .lists import (
    SIGNAL_LIST_SORTED,
    async_move_to_place,
    can_delete,
    change_lock,
    entity_id_of,
    get_list,
    list_id,
)
from .storage import DATA_KNOWLEDGE, SIGNAL_KNOWLEDGE_CHANGED

if TYPE_CHECKING:
    from collections.abc import Iterable
    from datetime import datetime

    from homeassistant.components.todo import TodoItem, TodoListEntity
    from homeassistant.config_entries import ConfigEntry

DATA_FOLLOWED: HassKey[dict[str, _FollowedList]] = HassKey(f"{DOMAIN}_followed")
"""The lists used for shopping that are followed, by list id."""

SECONDS_BEFORE_MOVING = 5
"""
How long to wait for more changes before moving new items.

Several items are often added in a row, and the list should not change under someone who
is still typing.
"""

_LOGGER = logging.getLogger(__name__)


@callback
def async_follow_shopping_lists(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Tidy up lists used for shopping when they change, until unloaded."""
    followed = hass.data[DATA_FOLLOWED] = {}

    @callback
    def follow_new() -> None:
        """Follow lists that were just used for shopping."""
        for shopping_list in hass.data[DATA_KNOWLEDGE]["shopping_lists"]:
            if shopping_list not in followed:
                followed[shopping_list] = _FollowedList(
                    hass, entity_id_of(hass, shopping_list)
                )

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
        await shopping_list.async_tidy_up()


def _statuses(items: Iterable[TodoItem]) -> dict[str, TodoItemStatus]:
    """Return the status of each item by uid."""
    return {item.uid: item.status for item in items if item.uid and item.status}


class _FollowedList:
    """A list used for shopping, which is tidied up whenever it changes."""

    def __init__(self, hass: HomeAssistant, entity_id: str) -> None:
        """Start following the list, also after it has been reloaded."""
        self._hass = hass
        self.entity_id = entity_id
        self._entity: TodoListEntity | None = None
        self._stop_following_items: CALLBACK_TYPE | None = None
        self._known: dict[str, TodoItemStatus] = {}
        """The status of each item when last looked at, to tell which are new."""
        self._new: set[str] = set()
        """The items left to buy that are not moved to their place yet, by uid."""
        self._stop_waiting_to_move: CALLBACK_TYPE | None = None
        self._waiting = False
        self._stop_following_state = async_track_state_change_event(
            hass, entity_id, self._async_changed
        )
        self._stop_following_sorting = async_dispatcher_connect(
            hass, SIGNAL_LIST_SORTED, self._async_sorted
        )
        self._async_changed()

    @callback
    def stop(self) -> None:
        """Stop following the list."""
        self._stop_following_state()
        self._stop_following_sorting()
        self._forget_new()
        # What already waits for its turn then does nothing.
        self._entity = None
        if self._stop_following_items:
            self._stop_following_items()

    @callback
    def _async_changed(self, *_: Any) -> None:
        """Tidy up soon, once for changes that come together."""
        entity = get_list(self._hass, self.entity_id)
        if entity is None:
            # It can be back as it was, and then it is still known what is new.
            return
        if entity is not self._entity:
            if self._stop_following_items:
                self._stop_following_items()
            self._entity = entity
            # Right away, so that what is added from now on is known to be new.
            self._known = _statuses(entity.todo_items or ())
            self._forget_new()
            self._stop_following_items = entity.async_subscribe_updates(
                self._async_changed
            )
        if not self._waiting:
            self._waiting = True
            # Not while the list is still telling about the change.
            self._hass.async_create_task(self._async_soon(entity), eager_start=False)

    async def _async_soon(self, entity: TodoListEntity) -> None:
        """Tidy up once nothing else changes the items."""
        async with change_lock(self._hass, entity):
            await self.async_tidy_up()

    async def async_tidy_up(self) -> None:
        """Remove duplicates now, and move what is new among the rest soon."""
        self._waiting = False
        entity = self._entity
        if entity is None or not self._is_available(entity):
            return
        items = list(entity.todo_items)
        removed = (
            duplicates(self._hass, items, self._known) if can_delete(entity) else []
        )
        removed_uids = {item.uid for item in removed if item.uid}
        self._remember(
            _statuses(item for item in items if item.uid not in removed_uids)
        )
        if removed_uids:
            try:
                await entity.async_delete_todo_items(list(removed_uids))
            except HomeAssistantError as error:
                _LOGGER.warning(
                    "Duplicates on %s could not be removed: %s", self.entity_id, error
                )

    @callback
    def _remember(self, items: dict[str, TodoItemStatus]) -> None:
        """Remember the status of each item, and move those that are new soon."""
        known, self._known = self._known, items
        # The order does not count, so moves are not taken for changes. A move that
        # failed is then not tried over and over.
        if items == known:
            return
        new = {
            uid
            for uid, status in items.items()
            if status == TodoItemStatus.NEEDS_ACTION
            and (uid in self._new or known.get(uid) != status)
        }
        # Wait again from the start, once for changes that come close together.
        self._forget_new()
        self._new = new
        if new:
            self._stop_waiting_to_move = async_call_later(
                self._hass,
                SECONDS_BEFORE_MOVING,
                HassJob(self._async_move_new, cancel_on_shutdown=True),
            )

    @callback
    def _async_sorted(self, entity_id: str, uids: set[str | None]) -> None:
        """Remember that items are in their place, so they are not moved again."""
        if entity_id == self.entity_id:
            self._new -= uids

    def _is_available(self, entity: TodoListEntity) -> bool:
        """Return whether the list is there now, and has not been reloaded since."""
        return entity is self._entity is get_list(self._hass, self.entity_id)

    @callback
    def _forget_new(self) -> None:
        """Leave the items where they are."""
        self._new = set()
        if self._stop_waiting_to_move:
            self._stop_waiting_to_move()
            self._stop_waiting_to_move = None

    async def _async_move_new(self, _now: datetime) -> None:
        """Move new items to their place for the current store, if there is one."""
        self._stop_waiting_to_move = None
        entity = self._entity
        if entity is None or not self._is_available(entity):
            return
        async with change_lock(self._hass, entity):
            # Something can have changed while waiting for the lock.
            await self.async_tidy_up()
            if not self._is_available(entity) or not self._new:
                return
            try:
                await async_move_to_place(self._hass, entity, self._new)
            except HomeAssistantError as error:
                # They are still new, so they are moved after the next change.
                _LOGGER.warning(
                    "New items on %s could not be moved: %s", self.entity_id, error
                )
                return
            self._new = set()
