"""What stores mean for a list: which one is current, and the order of the items."""

import asyncio
import logging
from bisect import bisect_left
from collections import defaultdict
from typing import TYPE_CHECKING, Any

from homeassistant.components.todo import (
    TodoItem,
    TodoItemStatus,
    TodoListEntity,
    TodoListEntityFeature,
)
from homeassistant.components.todo.const import DATA_COMPONENT
from homeassistant.const import CONF_ID, CONF_NAME
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.util.hass_dict import HassKey
from homeassistant.util.signal_type import SignalType

from .alphabet import alphabetical_key
from .common_products import common_products
from .const import CONF_LANGUAGE, CONF_SECTIONS, DOMAIN, SUBENTRY_STORE
from .links import all_spellings, first_known, linked_product
from .products import amount_key, product_key
from .sections import BUILT_IN_SECTIONS, SECTION_NOT_IN_STORE, SECTION_OTHER
from .storage import (
    DATA_KNOWLEDGE,
    async_remember_current_store,
    async_remember_shopping_list,
)

if TYPE_CHECKING:
    from collections.abc import Iterable

    from homeassistant.config_entries import ConfigSubentry
    from homeassistant.core import HomeAssistant

DATA_SORT_LOCKS: HassKey[defaultdict[str, asyncio.Lock]] = HassKey(
    f"{DOMAIN}_sort_locks"
)
"""By list, so that sorting it twice at the same time does not mix the orders."""

DATA_CHANGE_LOCKS: HassKey[defaultdict[str, asyncio.Lock]] = HassKey(
    f"{DOMAIN}_change_locks"
)
"""
By list, so that an item is not added twice at once, and duplicates are not removed
or new items moved while an item is added.
"""

SIGNAL_LIST_SORTED: SignalType[str, set[str | None]] = SignalType(
    f"{DOMAIN}_list_sorted"
)
"""With the entity id, and the uids of the items that are now in order."""

_LOGGER = logging.getLogger(__name__)


async def async_sort_after_change(
    hass: HomeAssistant, entity: TodoListEntity, store: ConfigSubentry | None
) -> None:
    """
    Sort a list if possible, after something else that has already been done.

    Only logs if it fails, so that the answer can tell that the rest was done.
    """
    if store and can_be_sorted(entity):
        try:
            await async_sort_for(hass, entity, store)
        except HomeAssistantError as error:
            _log_not_sorted(entity, error)


def _log_not_sorted(entity: TodoListEntity, error: HomeAssistantError) -> None:
    """Log that a list is left as it is, when nobody is told otherwise."""
    _LOGGER.warning("%s could not be sorted: %s", entity.entity_id, error)


async def async_sort_lists_with(hass: HomeAssistant, store_id: str) -> None:
    """
    Sort the lists that have a store as their current one, after its order changed.

    Only lists used for shopping. Those that cannot be sorted now are left as they are.
    """
    for shopping_list in list(hass.data[DATA_KNOWLEDGE]["shopping_lists"]):
        entity = get_list(hass, entity_id_of(hass, shopping_list))
        if entity is None or not can_be_sorted(entity):
            continue
        async with _sort_lock(hass, entity):
            # Read while nothing else sorts the list, which can be for another store.
            store = get_current_store(hass, entity)
            if store and store.subentry_id == store_id:
                try:
                    await _async_sort(hass, entity, store)
                except HomeAssistantError as error:
                    _log_not_sorted(entity, error)


async def async_sort_for(
    hass: HomeAssistant, entity: TodoListEntity, store: ConfigSubentry
) -> None:
    """Sort a list for a store, which becomes its current store."""
    async with _sort_lock(hass, entity):
        await _async_sort(hass, entity, store)


async def _async_sort(
    hass: HomeAssistant, entity: TodoListEntity, store: ConfigSubentry
) -> None:
    """Sort a list as a whole, only while holding its sort lock."""
    current = list(entity.todo_items)
    next_to_buy = iter(in_store_order(hass, store, filter(is_left_to_buy, current)))
    wanted = [next(next_to_buy) if is_left_to_buy(item) else item for item in current]
    checked_off = {item.uid for item in current if not is_left_to_buy(item)}
    await _async_reorder(entity, current, wanted, checked_off)
    async_dispatcher_send(
        hass, SIGNAL_LIST_SORTED, entity.entity_id, {item.uid for item in current}
    )
    await async_remember_current_store(hass, list_id(entity), store.subentry_id)
    await async_remember_shopping_list(hass, list_id(entity))


async def async_move_to_place(
    hass: HomeAssistant, entity: TodoListEntity, new: set[str]
) -> None:
    """
    Move only the new items, by uid, each to right after the one before it in the store.

    That is the current store. Without one, or if the list cannot be reordered, nothing
    is moved. A sorted list stays sorted, and an order made by hand is kept. Checked-off
    items between two items do not matter, since moving past them would change nothing.
    """
    async with _sort_lock(hass, entity):
        store = get_current_store(hass, entity)
        if store is None or not can_be_sorted(entity):
            return
        current = list(filter(is_left_to_buy, entity.todo_items or ()))
        others = [item for item in current if item.uid not in new]
        # The new items that come right after each of the others, or first in the list.
        following: defaultdict[str | None, list[TodoItem]] = defaultdict(list)
        previous = None
        for item in in_store_order(hass, store, current):
            if item.uid in new:
                following[previous].append(item)
            else:
                previous = item.uid
        wanted = following[None] + [
            item for other in others for item in (other, *following[other.uid])
        ]
        await _async_reorder(entity, current, wanted, {item.uid for item in others})


def in_store_order(
    hass: HomeAssistant, store: ConfigSubentry, items: Iterable[TodoItem]
) -> list[TodoItem]:
    """Return items by section, with unknown ones last, and then by product."""
    position = {
        section[CONF_ID]: index
        for index, section in enumerate(store.data[CONF_SECTIONS])
    }
    for section_id in BUILT_IN_SECTIONS:
        position[section_id] = len(position)

    language = language_of(hass, store)

    def sort_key(item: TodoItem) -> tuple[int, Any]:
        """Return the place of the section, and then that of the product in it."""
        return (
            position[section_of_item(hass, store, item)],
            alphabetical_key(product_of(hass, item.summary), language),
        )

    return sorted(items, key=sort_key)


def language_of(hass: HomeAssistant, store: ConfigSubentry | None) -> str:
    """Return the language a store was added in, which sets its alphabetical order."""
    # Stores that were added before the language was saved do not have one.
    return (store and store.data.get(CONF_LANGUAGE)) or hass.config.language


def section_of_item(hass: HomeAssistant, store: ConfigSubentry, item: TodoItem) -> str:
    """Return the id of the section an item is in, which is "Other" if not known."""
    section_id = known_section(hass, store, product_of(hass, item.summary))
    if section_id == SECTION_NOT_IN_STORE or any(
        section[CONF_ID] == section_id for section in store.data[CONF_SECTIONS]
    ):
        return section_id
    return SECTION_OTHER


def known_section(
    hass: HomeAssistant, store: ConfigSubentry, product: str
) -> str | None:
    """
    Return the section id known for a product in a store, which can be "Other".

    Corrections of any spelling count before those of the product the AI said it is a
    spelling of, and those before what the AI suggested for any spelling. Common
    products count last.
    """
    knowledge = hass.data[DATA_KNOWLEDGE]
    links = knowledge["links"]
    # Found once, since going through the links for each item adds up in long lists.
    spellings = all_spellings(links, product)
    same_as = knowledge["suggested_spellings"].get(product)
    suggested = all_spellings(links, linked_product(links, same_as)) if same_as else []
    if store_knowledge := knowledge["stores"].get(store.subentry_id):
        corrections = store_knowledge["corrections"]
        section_id = (
            first_known(corrections, spellings)
            or first_known(corrections, suggested)
            or first_known(store_knowledge["suggestions"], spellings)
        )
        if section_id:
            return section_id
    return _section_of_common_product(hass, store, spellings + suggested)


def _section_of_common_product(
    hass: HomeAssistant, store: ConfigSubentry, spellings: list[str]
) -> str | None:
    """
    Return the id of the suggested section of a common product, if the store has it.

    Only a section that still has the suggested name counts, since one that was
    renamed can have become something else.
    """
    name = first_known(common_products(hass, language_of(hass, store)), spellings)
    if name is None:
        return None
    return next(
        (
            section[CONF_ID]
            for section in store.data[CONF_SECTIONS]
            if section[CONF_NAME].casefold() == name
        ),
        None,
    )


def product_of(hass: HomeAssistant, text: str | None) -> str:
    """Return the product key of an item, which is the same for linked spellings."""
    return linked_product(hass.data[DATA_KNOWLEDGE]["links"], spelling_of(hass, text))


def spelling_of(hass: HomeAssistant, text: str | None) -> str:
    """Return the product key of an item as it is written, whatever it is linked to."""
    return product_key(text or "", hass.config.language)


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


def find_checked_off(
    hass: HomeAssistant, entity: TodoListEntity, text: str, uid: str | None = None
) -> TodoItem | None:
    """Find a checked-off item of the same product, the one with the uid if there."""
    product = product_of(hass, text)
    checked_off = [
        item
        for item in entity.todo_items or ()
        if not is_left_to_buy(item) and product_of(hass, item.summary) == product
    ]
    return next(
        (item for item in checked_off if item.uid == uid), next(iter(checked_off), None)
    )


def find_checked_off_matching(
    hass: HomeAssistant, entity: TodoListEntity, text: str, limit: int
) -> list[TodoItem]:
    """
    Find checked-off items whose product has the text, those starting with it first.

    Then alphabetically. Amounts and cleanup are ignored, as everywhere, but not links,
    since the text is matched with what is written.
    """
    typed = spelling_of(hass, text)
    if not typed:
        return []
    store = get_current_store(hass, entity) or next(iter(get_stores(hass)), None)
    language = language_of(hass, store)
    matching = []
    for item in entity.todo_items or ():
        if is_left_to_buy(item):
            continue
        product = spelling_of(hass, item.summary)
        if typed in product:
            starts = product.startswith(typed)
            matching.append((not starts, alphabetical_key(product, language), item))
    matching.sort(key=lambda match: match[:2])
    return [item for *_, item in matching[:limit]]


def _sort_lock(hass: HomeAssistant, entity: TodoListEntity) -> asyncio.Lock:
    """Return the lock that is held while the order of a list is changed."""
    locks = hass.data.setdefault(DATA_SORT_LOCKS, defaultdict(asyncio.Lock))
    return locks[list_id(entity)]


def change_lock(hass: HomeAssistant, entity: TodoListEntity) -> asyncio.Lock:
    """Return the lock that is held while Smart Groceries changes the items."""
    locks = hass.data.setdefault(DATA_CHANGE_LOCKS, defaultdict(asyncio.Lock))
    return locks[list_id(entity)]


def is_left_to_buy(item: TodoItem) -> bool:
    """Return whether an item is not checked off."""
    return item.status == TodoItemStatus.NEEDS_ACTION


def note_of(item: TodoItem) -> str:
    """Return the note of an item, its description, which is empty if there is none."""
    return (item.description or "").strip()


def kind_of(
    hass: HomeAssistant, text: str | None, note: str
) -> tuple[tuple[str, ...], str]:
    """Return what tells items of the same product apart: the amount and the note."""
    return amount_key(text or "", hass.config.language), note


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


def entity_id_of(hass: HomeAssistant, shopping_list: str) -> str:
    """Return the entity id that a list has now, by its list id."""
    entry = er.async_get(hass).entities.get_entry(shopping_list)
    return entry.entity_id if entry else shopping_list


def get_current_store(
    hass: HomeAssistant, entity: TodoListEntity
) -> ConfigSubentry | None:
    """
    Return the store a list was last sorted for, or the only one there is.

    If the list cannot be reordered, it is the one that was last chosen in the card.
    """
    stores = get_stores(hass)
    if len(stores) == 1:
        return stores[0]
    current = hass.data[DATA_KNOWLEDGE]["current_stores"].get(list_id(entity))
    return get_store(hass, current) if current else None


def get_store(hass: HomeAssistant, store_id: str) -> ConfigSubentry | None:
    """Return a store by id, if it still exists."""
    return next(
        (store for store in get_stores(hass) if store.subentry_id == store_id), None
    )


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
    """Find a to-do list that is available right now, or explain that it is not."""
    if entity := get_list(hass, entity_id):
        return entity
    raise HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key="list_not_available",
        translation_placeholders={"list": entity_id},
    )


def get_list(hass: HomeAssistant, entity_id: str) -> TodoListEntity | None:
    """Return a to-do list if it is available right now."""
    entity = hass.data[DATA_COMPONENT].get_entity(entity_id)
    if entity is None or not entity.available or entity.todo_items is None:
        return None
    return entity


def can_delete(entity: TodoListEntity) -> bool:
    """Return whether items can be removed."""
    features = entity.supported_features or 0
    return bool(features & TodoListEntityFeature.DELETE_TODO_ITEM)


def can_change_notes(entity: TodoListEntity) -> bool:
    """Return whether items can be given a note, or have it cleared."""
    features = entity.supported_features or 0
    return bool(features & TodoListEntityFeature.SET_DESCRIPTION_ON_ITEM)


def can_be_sorted(entity: TodoListEntity) -> bool:
    """Return whether the order of the items can be changed."""
    features = entity.supported_features or 0
    return bool(features & TodoListEntityFeature.MOVE_TODO_ITEM)


async def _async_reorder(
    entity: TodoListEntity,
    current: list[TodoItem],
    wanted: list[TodoItem],
    fixed: set[str | None],
) -> None:
    """
    Move items from the current order to the wanted order, in the fewest moves.

    Fixed items, by uid, have the same order in both, and are never moved. The longest
    run of items that is already in order stays, and each other item is moved after
    the item that comes before it.
    """
    staying = _already_in_order(current, wanted, fixed)
    previous = None
    for item in wanted:
        if item.uid not in staying:
            try:
                await entity.async_move_todo_item(item.uid, previous)
            except HomeAssistantError:
                raise
            except Exception as error:
                # Some lists let the errors of what they connect to through.
                raise HomeAssistantError(str(error) or repr(error)) from error
        previous = item.uid


def _already_in_order(
    current: list[TodoItem], wanted: list[TodoItem], fixed: set[str | None]
) -> set[str | None]:
    """
    Return the most items that can stay where they are.

    Those are the fixed items, and others that are in the same order and between the
    same fixed items in both.
    """
    place = {
        item.uid: (fixed_before, index)
        for index, (item, fixed_before) in enumerate(
            zip(current, _fixed_before(current, fixed), strict=True)
        )
    }
    candidates = [
        (item.uid, place[item.uid][1])
        for item, fixed_before in zip(wanted, _fixed_before(wanted, fixed), strict=True)
        if item.uid not in fixed and place[item.uid][0] == fixed_before
    ]
    # Longest increasing run of current places, in wanted order.
    ends: list[int] = []
    end_at: list[int] = []
    before: list[int | None] = []
    for position, (_uid, index) in enumerate(candidates):
        length = bisect_left(ends, index)
        before.append(end_at[length - 1] if length else None)
        if length == len(ends):
            ends.append(index)
            end_at.append(position)
        else:
            ends[length] = index
            end_at[length] = position
    staying = set(fixed)
    position = end_at[-1] if end_at else None
    while position is not None:
        staying.add(candidates[position][0])
        position = before[position]
    return staying


def _fixed_before(items: list[TodoItem], fixed: set[str | None]) -> list[int]:
    """Return how many fixed items come before each item."""
    counts = []
    count = 0
    for item in items:
        counts.append(count)
        if item.uid in fixed:
            count += 1
    return counts
