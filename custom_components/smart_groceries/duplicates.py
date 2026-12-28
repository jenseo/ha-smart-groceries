"""
One product once on a list, with checked-off items as history.

Items are the same product only if their product keys are, or by a link, never by what
the AI said.
"""

from collections import defaultdict
from typing import TYPE_CHECKING, Any

from homeassistant.components.todo import TodoItemStatus

from .lists import is_left_to_buy, kind_of, note_of, product_of

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.components.todo import TodoItem
    from homeassistant.core import HomeAssistant


def duplicates(
    hass: HomeAssistant,
    items: list[TodoItem],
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
    for same_product in _grouped(items, lambda item: product_of(hass, item.summary)):
        left_to_buy = [item for item in same_product if is_left_to_buy(item)]
        if not left_to_buy:
            kept = max(same_product, key=checked_off_last)
            removed += (item for item in same_product if item is not kept)
            continue
        removed += (item for item in same_product if not is_left_to_buy(item))
        for same_kind in _grouped(
            left_to_buy, lambda item: kind_of(hass, item.summary, note_of(item))
        ):
            kept = min(same_kind, key=was_there_first)
            removed += (item for item in same_kind if item is not kept)
    return removed


def _grouped(
    items: list[TodoItem], key: Callable[[TodoItem], Any]
) -> list[list[TodoItem]]:
    """Return the items in groups with the same key."""
    groups: defaultdict[Any, list[TodoItem]] = defaultdict(list)
    for item in items:
        groups[key(item)].append(item)
    return list(groups.values())
