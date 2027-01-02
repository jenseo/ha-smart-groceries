"""What the card is told about a list, and what it can ask for."""

from typing import TYPE_CHECKING, Any

import probatio
from homeassistant.auth.permissions.const import POLICY_CONTROL
from homeassistant.components import websocket_api
from homeassistant.components.todo import DOMAIN as TODO_DOMAIN
from homeassistant.components.todo import TodoItemStatus, TodoListEntity
from homeassistant.components.todo.const import ATTR_ITEM
from homeassistant.config_entries import SIGNAL_CONFIG_ENTRY_CHANGED
from homeassistant.const import CONF_ENTITY_ID, CONF_ID, CONF_NAME, CONF_TYPE
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError, Unauthorized
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util.ulid import ulid_now

from .const import ATTR_NOTE, ATTR_SECTION, ATTR_STORE, CONF_SECTIONS, DOMAIN
from .following import async_remove_duplicates
from .lists import (
    async_sort_after_change,
    async_sort_for,
    can_be_sorted,
    change_lock,
    find_checked_off_matching,
    find_list,
    get_current_store,
    get_list,
    get_store,
    get_stores,
    in_store_order,
    is_left_to_buy,
    list_id,
    product_of,
    section_of_item,
    spelling_of,
)
from .meals import all_meals, async_save_meal, find_meals_matching
from .sections import (
    BUILT_IN_SECTIONS,
    SECTION_OTHER,
    async_built_in_ids_by_name,
    mistake_in_section_names,
)
from .services import (
    NOT_EMPTY,
    async_add_item,
    async_add_items,
    async_link,
    async_undo_add_items,
    async_unlink,
    check_items,
    combine_items,
    item_refs,
    note_view,
)
from .storage import (
    DATA_KNOWLEDGE,
    SIGNAL_KNOWLEDGE_CHANGED,
    async_forget_meal,
    async_remember_correction,
    async_remember_current_store,
    async_remember_shopping_list,
    async_restore_corrections,
)
from .suggestions import async_suggest_sections, chosen_ai_task, products_to_ask_about

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from homeassistant.components.todo import TodoItem
    from homeassistant.config_entries import (
        ConfigEntry,
        ConfigEntryChange,
        ConfigSubentry,
    )

ATTR_ADD_TOO = "add_too"
ATTR_REPLACE = "replace"
"""The uid of the item that the user chose to replace."""
ATTR_UNCHECK = "uncheck"
"""The uid of the checked-off item that the user brings back by adding it."""

ATTR_BEFORE = "before"
"""What was known before a move, by spelling. The card sends it back to undo it."""

ATTR_SAME_AS = "same_as"
"""The item that another item is the same product as."""

ATTR_WITH_CHECKED_OFF = "with_checked_off"
"""Whether the card shows the checked-off items, or only how many there are."""

ATTR_TEXT = "text"
"""What is typed in the field for adding."""

ATTR_ITEMS = "items"

ATTR_MEAL = "meal"
"""The id of a meal."""

ATTR_UNDO = "undo"
"""What undoes adding several items. The card sends it back."""

ADDED_AT_ONCE = 100
"""Items that can be added together at most, such as those of several meals."""

ITEMS_IN_MEAL = 50

SEVERAL_ITEMS = probatio.All([NOT_EMPTY], probatio.Length(min=1, max=ADDED_AT_ONCE))

MORE_OF_ITEM = {
    probatio.Required(ATTR_ITEM): NOT_EMPTY,
    # The uid of the item on the list with the same amount.
    probatio.Required(ATTR_REPLACE): cv.string,
    # What to add if that is no longer left to buy.
    probatio.Required("otherwise"): NOT_EMPTY,
}
"""What to add to buy an amount once more, as told when the items were checked."""

MEALS_OFFERED_WHILE_TYPING = 2

OFFERED_WHILE_TYPING = 5
"""Checked-off items offered at most, so that they fit above a phone's keyboard."""


@callback
def async_setup_card_connection(hass: HomeAssistant) -> None:
    """Register what the card can ask for."""
    websocket_api.async_register_command(hass, _async_subscribe)
    websocket_api.async_register_command(hass, _async_use_store)
    websocket_api.async_register_command(hass, _async_move_item)
    websocket_api.async_register_command(hass, _async_undo_move)
    websocket_api.async_register_command(hass, _async_add_section)
    websocket_api.async_register_command(hass, _async_undo_add_section)
    websocket_api.async_register_command(hass, _async_move_section)
    websocket_api.async_register_command(hass, _async_add_item)
    websocket_api.async_register_command(hass, _async_add_items)
    websocket_api.async_register_command(hass, _async_undo_add_items)
    websocket_api.async_register_command(hass, _async_check_items)
    websocket_api.async_register_command(hass, _async_combine_items)
    websocket_api.async_register_command(hass, _async_list_meals)
    websocket_api.async_register_command(hass, _async_save_meal)
    websocket_api.async_register_command(hass, _async_delete_meal)
    websocket_api.async_register_command(hass, _async_find_checked_off)
    websocket_api.async_register_command(hass, _async_suggest_sections)
    websocket_api.async_register_command(hass, _async_link_item)
    websocket_api.async_register_command(hass, _async_unlink_item)


@websocket_api.websocket_command(
    {
        probatio.Required(CONF_TYPE): f"{DOMAIN}/list/subscribe",
        probatio.Required(CONF_ENTITY_ID): cv.entity_domain(TODO_DOMAIN),
        probatio.Optional(ATTR_WITH_CHECKED_OFF, default=False): bool,
    }
)
@websocket_api.async_response
async def _async_subscribe(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Tell the card about a list."""

    @callback
    def send(view: dict[str, Any]) -> None:
        """Tell the card what to show."""
        connection.send_event(msg[CONF_ID], view)

    connection.send_result(msg[CONF_ID])
    shown_list = _ShownList(
        hass, msg[CONF_ENTITY_ID], send, with_checked_off=msg[ATTR_WITH_CHECKED_OFF]
    )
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
    _check_may_change(connection, msg)
    entity = find_list(hass, msg[CONF_ENTITY_ID])
    store = _find_store(hass, msg[ATTR_STORE])
    if can_be_sorted(entity):
        await async_sort_for(hass, entity, store)
    else:
        await async_remember_current_store(hass, list_id(entity), store.subentry_id)
        await async_remember_shopping_list(hass, list_id(entity))
    connection.send_result(msg[CONF_ID])


@websocket_api.websocket_command(
    {
        probatio.Required(CONF_TYPE): f"{DOMAIN}/list/move_item",
        probatio.Required(CONF_ENTITY_ID): cv.entity_domain(TODO_DOMAIN),
        probatio.Required(ATTR_STORE): cv.string,
        probatio.Required(ATTR_ITEM): cv.string,
        probatio.Required(ATTR_SECTION): cv.string,
    }
)
@websocket_api.async_response
async def _async_move_item(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Remember the section of an item in a store, and sort the list if possible."""
    _check_may_change(connection, msg)
    entity = find_list(hass, msg[CONF_ENTITY_ID])
    store = _find_store(hass, msg[ATTR_STORE])
    sections = [section[CONF_ID] for section in store.data[CONF_SECTIONS]]
    if msg[ATTR_SECTION] not in (*sections, *BUILT_IN_SECTIONS):
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="section_removed"
        )
    before = await async_remember_correction(
        hass, store.subentry_id, spelling_of(hass, msg[ATTR_ITEM]), msg[ATTR_SECTION]
    )
    await _async_sort_for_current_or_shown(hass, entity, store)
    connection.send_result(msg[CONF_ID], {ATTR_BEFORE: before})


@websocket_api.websocket_command(
    {
        probatio.Required(CONF_TYPE): f"{DOMAIN}/list/undo_move",
        probatio.Required(CONF_ENTITY_ID): cv.entity_domain(TODO_DOMAIN),
        probatio.Required(ATTR_STORE): cv.string,
        probatio.Required(ATTR_BEFORE): {cv.string: probatio.Any(None, cv.string)},
    }
)
@websocket_api.async_response
async def _async_undo_move(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Restore what was known before a move, and sort the list if possible."""
    _check_may_change(connection, msg)
    entity = find_list(hass, msg[CONF_ENTITY_ID])
    store = _find_store(hass, msg[ATTR_STORE])
    await async_restore_corrections(hass, store.subentry_id, msg[ATTR_BEFORE])
    await _async_sort_for_current_or_shown(hass, entity, store)
    connection.send_result(msg[CONF_ID])


@websocket_api.websocket_command(
    {
        probatio.Required(CONF_TYPE): f"{DOMAIN}/list/add_section",
        probatio.Required(CONF_ENTITY_ID): cv.entity_domain(TODO_DOMAIN),
        probatio.Required(ATTR_STORE): cv.string,
        # From "New section…" in the item's Move to. Not from Edit sections.
        probatio.Optional(ATTR_ITEM): cv.string,
        probatio.Required(CONF_NAME): str,
    }
)
@websocket_api.async_response
async def _async_add_section(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Add a section last in a store, and move an item there if given."""
    _check_may_change(connection, msg)
    store = _find_store(hass, msg[ATTR_STORE])
    name = msg[CONF_NAME].strip()
    built_in_names = await async_built_in_ids_by_name(hass)
    # Read after waiting, so that a section another card just added is kept.
    sections = store.data[CONF_SECTIONS]
    if mistake := mistake_in_section_names(
        [*(section[CONF_NAME] for section in sections), name], built_in_names
    ):
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key=mistake)
    section_id = ulid_now()
    _save_sections(hass, store, [*sections, {CONF_ID: section_id, CONF_NAME: name}])
    before = {}
    # Only an item moved there changes the list's order. An empty section does not.
    if ATTR_ITEM in msg:
        entity = find_list(hass, msg[CONF_ENTITY_ID])
        before = await async_remember_correction(
            hass, store.subentry_id, spelling_of(hass, msg[ATTR_ITEM]), section_id
        )
        await _async_sort_for_current_or_shown(hass, entity, store)
    connection.send_result(
        msg[CONF_ID], {ATTR_SECTION: section_id, ATTR_BEFORE: before}
    )


@websocket_api.websocket_command(
    {
        probatio.Required(CONF_TYPE): f"{DOMAIN}/list/undo_add_section",
        probatio.Required(CONF_ENTITY_ID): cv.entity_domain(TODO_DOMAIN),
        probatio.Required(ATTR_STORE): cv.string,
        probatio.Required(ATTR_SECTION): cv.string,
        probatio.Required(ATTR_BEFORE): {cv.string: probatio.Any(None, cv.string)},
    }
)
@websocket_api.async_response
async def _async_undo_add_section(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Move the item back, remove the section again, and sort the list if possible."""
    _check_may_change(connection, msg)
    entity = find_list(hass, msg[CONF_ENTITY_ID])
    store = _find_store(hass, msg[ATTR_STORE])
    await async_restore_corrections(hass, store.subentry_id, msg[ATTR_BEFORE])
    # Anything else placed in it meanwhile is forgotten, as when removed in the setup.
    _save_sections(
        hass,
        store,
        [
            section
            for section in store.data[CONF_SECTIONS]
            if section[CONF_ID] != msg[ATTR_SECTION]
        ],
    )
    await _async_sort_for_current_or_shown(hass, entity, store)
    connection.send_result(msg[CONF_ID])


@websocket_api.websocket_command(
    {
        probatio.Required(CONF_TYPE): f"{DOMAIN}/list/move_section",
        probatio.Required(CONF_ENTITY_ID): cv.entity_domain(TODO_DOMAIN),
        probatio.Required(ATTR_STORE): cv.string,
        probatio.Required(ATTR_SECTION): cv.string,
        # The section it goes before, or "Other" to go last.
        probatio.Required(ATTR_BEFORE): cv.string,
    }
)
@websocket_api.async_response
async def _async_move_section(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Move a section of a store to another place, and sort the list if possible."""
    _check_may_change(connection, msg)
    entity = find_list(hass, msg[CONF_ENTITY_ID])
    store = _find_store(hass, msg[ATTR_STORE])
    sections = store.data[CONF_SECTIONS]
    # By id rather than place, since someone else can have changed the store meanwhile.
    moved = next((s for s in sections if s[CONF_ID] == msg[ATTR_SECTION]), None)
    others = [section for section in sections if section is not moved]
    ids = [section[CONF_ID] for section in others]
    if moved is None or msg[ATTR_BEFORE] not in (*ids, SECTION_OTHER):
        raise ServiceValidationError(
            translation_domain=DOMAIN, translation_key="section_removed"
        )
    place = (
        len(ids) if msg[ATTR_BEFORE] == SECTION_OTHER else ids.index(msg[ATTR_BEFORE])
    )
    _save_sections(hass, store, [*others[:place], moved, *others[place:]])
    await _async_sort_for_current_or_shown(hass, entity, store)
    connection.send_result(msg[CONF_ID])


@websocket_api.websocket_command(
    {
        probatio.Required(CONF_TYPE): f"{DOMAIN}/list/add_item",
        probatio.Required(CONF_ENTITY_ID): cv.entity_domain(TODO_DOMAIN),
        # The store that is shown. None without stores.
        probatio.Optional(ATTR_STORE): cv.string,
        probatio.Required(ATTR_ITEM): NOT_EMPTY,
        # What the user chose when asked about the same product with another amount
        # or note.
        probatio.Exclusive(ATTR_ADD_TOO, "choice"): True,
        probatio.Exclusive(ATTR_REPLACE, "choice"): cv.string,
        probatio.Optional(ATTR_UNCHECK): cv.string,
        # That of the item to uncheck, which can be gone as a duplicate.
        probatio.Optional(ATTR_NOTE, default=""): probatio.All(cv.string, str.strip),
    }
)
@websocket_api.async_response
async def _async_add_item(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Add an item and sort the list, or tell what is left to buy of it already."""
    _check_may_change(connection, msg)
    entity = find_list(hass, msg[CONF_ENTITY_ID])
    shown = _find_store(hass, msg[ATTR_STORE]) if ATTR_STORE in msg else None
    result, similar = await async_add_item(
        hass,
        entity,
        msg[ATTR_ITEM],
        get_current_store(hass, entity) or shown,
        connection.context(msg),
        add_too=msg.get(ATTR_ADD_TOO, False),
        replace=msg.get(ATTR_REPLACE),
        uncheck=msg.get(ATTR_UNCHECK),
        note=msg[ATTR_NOTE],
    )
    connection.send_result(
        msg[CONF_ID],
        {"result": result, "similar": item_refs(similar)},
    )


@websocket_api.websocket_command(
    {
        probatio.Required(CONF_TYPE): f"{DOMAIN}/list/check_items",
        probatio.Required(CONF_ENTITY_ID): cv.entity_domain(TODO_DOMAIN),
        probatio.Required(ATTR_ITEMS): SEVERAL_ITEMS,
    }
)
@callback
def _async_check_items(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Tell what is left to buy already of several items, before they are added."""
    entity = find_list(hass, msg[CONF_ENTITY_ID])
    connection.send_result(
        msg[CONF_ID],
        {"items": check_items(hass, entity, msg[ATTR_ITEMS])},
    )


@websocket_api.websocket_command(
    {
        probatio.Required(CONF_TYPE): f"{DOMAIN}/list/combine_items",
        probatio.Required(CONF_ENTITY_ID): cv.entity_domain(TODO_DOMAIN),
        # The items of each meal, and those pasted beside them if any.
        probatio.Required("sources"): [[NOT_EMPTY]],
    }
)
@callback
def _async_combine_items(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Combine the items of several meals, and tell the same as when checking them."""
    entity = find_list(hass, msg[CONF_ENTITY_ID])
    texts = combine_items(hass, msg["sources"])
    checked = check_items(hass, entity, texts)
    connection.send_result(
        msg[CONF_ID],
        {
            "items": [
                {"text": text, **answer}
                for text, answer in zip(texts, checked, strict=True)
            ]
        },
    )


@websocket_api.websocket_command(
    {
        probatio.Required(CONF_TYPE): f"{DOMAIN}/list/add_items",
        probatio.Required(CONF_ENTITY_ID): cv.entity_domain(TODO_DOMAIN),
        # The store that is shown. None without stores.
        probatio.Optional(ATTR_STORE): cv.string,
        probatio.Required(ATTR_ITEMS): probatio.All(
            [probatio.Any(NOT_EMPTY, MORE_OF_ITEM)],
            probatio.Length(min=1, max=ADDED_AT_ONCE),
        ),
    }
)
@websocket_api.async_response
async def _async_add_items(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Add several items and sort the list once, or tell how far it got."""
    _check_may_change(connection, msg)
    entity = find_list(hass, msg[CONF_ENTITY_ID])
    shown = _find_store(hass, msg[ATTR_STORE]) if ATTR_STORE in msg else None
    done, error, undo = await async_add_items(
        hass,
        entity,
        msg[ATTR_ITEMS],
        get_current_store(hass, entity) or shown,
        connection.context(msg),
    )
    connection.send_result(
        msg[CONF_ID],
        {
            # From the first, so that the card knows which are left.
            "done": done,
            # In the form of an error that Home Assistant sends.
            "error": error
            and {
                "message": str(error),
                "translation_domain": error.translation_domain,
                "translation_key": error.translation_key,
                "translation_placeholders": error.translation_placeholders,
            },
            # None if it cannot be undone.
            ATTR_UNDO: undo,
        },
    )


@websocket_api.websocket_command(
    {
        probatio.Required(CONF_TYPE): f"{DOMAIN}/list/undo_add_items",
        probatio.Required(CONF_ENTITY_ID): cv.entity_domain(TODO_DOMAIN),
        probatio.Required(ATTR_UNDO): [
            {
                probatio.Required("uid"): cv.string,
                # If it was left to buy before too, with another amount.
                probatio.Optional("left"): True,
                # Only of items that were on the list before.
                probatio.Optional("was"): {
                    probatio.Required("uid"): cv.string,
                    probatio.Required("summary"): cv.string,
                    probatio.Optional(ATTR_NOTE): cv.string,
                },
            }
        ],
    }
)
@websocket_api.async_response
async def _async_undo_add_items(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Take back several items that were added at once."""
    _check_may_change(connection, msg)
    entity = find_list(hass, msg[CONF_ENTITY_ID])
    await async_undo_add_items(hass, entity, msg[ATTR_UNDO], connection.context(msg))
    connection.send_result(msg[CONF_ID])


@websocket_api.websocket_command(
    {
        probatio.Required(CONF_TYPE): f"{DOMAIN}/meal/save",
        # The list that is shown. Meals are for all lists, as stores are.
        probatio.Required(CONF_ENTITY_ID): cv.entity_domain(TODO_DOMAIN),
        # Only when one is changed.
        probatio.Optional(ATTR_MEAL): cv.string,
        probatio.Required(CONF_NAME): NOT_EMPTY,
        probatio.Required(ATTR_ITEMS): probatio.All(
            [NOT_EMPTY], probatio.Length(min=1, max=ITEMS_IN_MEAL)
        ),
    }
)
@websocket_api.async_response
async def _async_save_meal(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Save a new meal or change one. Anyone who may change the list shown can."""
    _check_may_change(connection, msg)
    await async_save_meal(hass, msg[CONF_NAME], msg[ATTR_ITEMS], msg.get(ATTR_MEAL))
    connection.send_result(msg[CONF_ID])


@websocket_api.websocket_command(
    {
        probatio.Required(CONF_TYPE): f"{DOMAIN}/meal/delete",
        probatio.Required(CONF_ENTITY_ID): cv.entity_domain(TODO_DOMAIN),
        probatio.Required(ATTR_MEAL): cv.string,
    }
)
@websocket_api.async_response
async def _async_delete_meal(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Delete a meal. What was added from it stays on the lists."""
    _check_may_change(connection, msg)
    await async_forget_meal(hass, msg[ATTR_MEAL])
    connection.send_result(msg[CONF_ID])


@websocket_api.websocket_command({probatio.Required(CONF_TYPE): f"{DOMAIN}/meal/list"})
@callback
def _async_list_meals(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Tell which meals there are, only when the Meals view is opened."""
    connection.send_result(msg[CONF_ID], {"meals": all_meals(hass)})


@websocket_api.websocket_command(
    {
        probatio.Required(CONF_TYPE): f"{DOMAIN}/list/find_checked_off",
        probatio.Required(CONF_ENTITY_ID): cv.entity_domain(TODO_DOMAIN),
        probatio.Required(ATTR_TEXT): str,
    }
)
@callback
def _async_find_checked_off(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """
    Offer the meals and checked-off items that match what is typed when adding.

    Looked up here, since the card only has the checked-off items while they are shown.
    Named after those, since cards that were opened before an update still ask for it.
    """
    entity = find_list(hass, msg[CONF_ENTITY_ID])
    connection.send_result(
        msg[CONF_ID],
        {
            "meals": find_meals_matching(
                hass, msg[ATTR_TEXT], MEALS_OFFERED_WHILE_TYPING
            ),
            "items": item_refs(
                find_checked_off_matching(
                    hass, entity, msg[ATTR_TEXT], OFFERED_WHILE_TYPING
                )
            ),
        },
    )


@websocket_api.websocket_command(
    {
        probatio.Required(CONF_TYPE): f"{DOMAIN}/list/suggest_sections",
        probatio.Required(CONF_ENTITY_ID): cv.entity_domain(TODO_DOMAIN),
        probatio.Required(ATTR_STORE): cv.string,
    }
)
@websocket_api.async_response
async def _async_suggest_sections(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Ask the AI about products the store that is shown does not know."""
    _check_may_change(connection, msg)
    entity = find_list(hass, msg[CONF_ENTITY_ID])
    store = _find_store(hass, msg[ATTR_STORE])
    await async_suggest_sections(hass, entity, store, connection.context(msg))
    connection.send_result(msg[CONF_ID])


@websocket_api.websocket_command(
    {
        probatio.Required(CONF_TYPE): f"{DOMAIN}/list/link_item",
        probatio.Required(CONF_ENTITY_ID): cv.entity_domain(TODO_DOMAIN),
        # The store that is shown. None without stores.
        probatio.Optional(ATTR_STORE): cv.string,
        probatio.Required(ATTR_ITEM): cv.string,
        probatio.Required(ATTR_SAME_AS): cv.string,
    }
)
@websocket_api.async_response
async def _async_link_item(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Link the spelling of an item to that of another, in all stores."""
    _check_may_change(connection, msg)
    entity = find_list(hass, msg[CONF_ENTITY_ID])
    shown = _find_store(hass, msg[ATTR_STORE]) if ATTR_STORE in msg else None
    await async_link(hass, msg[ATTR_ITEM], msg[ATTR_SAME_AS])
    # They can now be the same product twice, with nothing lost by removing one.
    async with change_lock(hass, entity):
        await async_remove_duplicates(hass, entity)
    await _async_sort_for_current_or_shown(hass, entity, shown)
    connection.send_result(msg[CONF_ID])


@websocket_api.websocket_command(
    {
        probatio.Required(CONF_TYPE): f"{DOMAIN}/list/unlink_item",
        probatio.Required(CONF_ENTITY_ID): cv.entity_domain(TODO_DOMAIN),
        probatio.Optional(ATTR_STORE): cv.string,
        probatio.Required(ATTR_ITEM): cv.string,
    }
)
@websocket_api.async_response
async def _async_unlink_item(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Make the spelling of an item a product of its own again, in all stores."""
    _check_may_change(connection, msg)
    entity = find_list(hass, msg[CONF_ENTITY_ID])
    shown = _find_store(hass, msg[ATTR_STORE]) if ATTR_STORE in msg else None
    await async_unlink(hass, msg[ATTR_ITEM])
    await _async_sort_for_current_or_shown(hass, entity, shown)
    connection.send_result(msg[CONF_ID])


async def _async_sort_for_current_or_shown(
    hass: HomeAssistant, entity: TodoListEntity, shown: ConfigSubentry | None
) -> None:
    """Sort for the current store, which someone else can just have switched."""
    store = get_current_store(hass, entity) or shown
    await async_sort_after_change(hass, entity, store)


def _check_may_change(
    connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Stop those who may not change the list, as Home Assistant's own actions do."""
    if not connection.user.permissions.check_entity(
        msg[CONF_ENTITY_ID], POLICY_CONTROL
    ):
        raise Unauthorized(entity_id=msg[CONF_ENTITY_ID], permission=POLICY_CONTROL)


def _find_store(hass: HomeAssistant, store_id: str) -> ConfigSubentry:
    """Find the store a card shows, or explain that it was just removed."""
    if store := get_store(hass, store_id):
        return store
    raise ServiceValidationError(
        translation_domain=DOMAIN, translation_key="store_removed"
    )


def _save_sections(
    hass: HomeAssistant, store: ConfigSubentry, sections: list[dict[str, str]]
) -> None:
    """Save a store's sections, as the setup screens do. Every card follows."""
    entry = next(
        entry
        for entry in hass.config_entries.async_loaded_entries(DOMAIN)
        if store.subentry_id in entry.subentries
    )
    hass.config_entries.async_update_subentry(
        entry, store, data={**store.data, CONF_SECTIONS: sections}
    )


class _ShownList:
    """A list that is shown in a card, which is told when it should look different."""

    def __init__(
        self,
        hass: HomeAssistant,
        entity_id: str,
        send: Callable[[dict[str, Any]], None],
        *,
        with_checked_off: bool,
    ) -> None:
        """Remember what to show, and how to tell the card."""
        self._hass = hass
        self._entity_id = entity_id
        self._with_checked_off = with_checked_off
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
        view = _view(self._hass, self._entity, with_checked_off=self._with_checked_off)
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
    hass: HomeAssistant, entity: TodoListEntity | None, *, with_checked_off: bool
) -> dict[str, Any]:
    """
    Return everything the card shows, with the items in the order to show them.

    Checked-off items are only counted unless they are shown, as they can be many.
    """
    stores = get_stores(hass)
    store = (entity and get_current_store(hass, entity)) or next(iter(stores), None)
    items = entity.todo_items if entity else None
    checked_off_count = sum(not is_left_to_buy(item) for item in items or ())
    if items and not with_checked_off:
        items = [item for item in items if is_left_to_buy(item)]
    if items and store:
        items = in_store_order(hass, store, items)
    same_as = _same_as(hass, items or ())
    return {
        "stores": [_store_view(store) for store in stores],
        "store": store.subentry_id if store else None,
        # Only then is the button for asking the AI shown.
        "can_suggest": bool(
            entity
            and store
            and chosen_ai_task(hass)
            and products_to_ask_about(hass, store, entity)
        ),
        # Only for the help text in the card, so it is the same in all of them.
        "has_corrections": bool(store and _has_corrections(hass, store)),
        "ai_chosen": bool(chosen_ai_task(hass)),
        "checked_off": checked_off_count,
        "questions": _questions(hass, items or (), same_as),
        # None when the list is not available, which is not the same as empty.
        "items": None
        if items is None
        else [
            {
                "uid": item.uid,
                "summary": item.summary,
                "completed": item.status == TodoItemStatus.COMPLETED,
                "section": section_of_item(hass, store, item) if store else None,
                # Only compared, so that "Same as" offers each other product once.
                "product": product_of(hass, item.summary),
                "same_as": same_as(item),
                # Shown under the item, and sent back to undo checking it off.
                **note_view(item),
            }
            for item in items
        ],
    }


def _has_corrections(hass: HomeAssistant, store: ConfigSubentry) -> bool:
    """Return whether the user has chosen a section for any product in a store."""
    knowledge = hass.data[DATA_KNOWLEDGE]["stores"].get(store.subentry_id)
    return bool(knowledge and knowledge["corrections"])


def _same_as(
    hass: HomeAssistant, items: Iterable[TodoItem]
) -> Callable[[TodoItem], str | None]:
    """
    Return what an item's spelling is linked to, or the AI said it is a spelling of.

    As an item on the list writes it, or else as it was saved.
    """
    knowledge = hass.data[DATA_KNOWLEDGE]
    links, suggested = knowledge["links"], knowledge["suggested_spellings"]
    if not links and not suggested:
        return lambda _: None
    written = {}
    for item in items:
        written.setdefault(spelling_of(hass, item.summary), item.summary)

    def same_as(item: TodoItem) -> str | None:
        """Return what one item is the same as, if its spelling is linked."""
        spelling = spelling_of(hass, item.summary)
        meant = links.get(spelling) or suggested.get(spelling)
        return meant and written.get(meant, meant)

    return same_as


def _questions(
    hass: HomeAssistant,
    items: Iterable[TodoItem],
    same_as: Callable[[TodoItem], str | None],
) -> list[dict[str, str | None]]:
    """
    Return a question for each spelling the AI suggested that is not answered yet.

    Only about items left to buy, so that all cards ask the same.
    """
    knowledge = hass.data[DATA_KNOWLEDGE]
    suggested, links = knowledge["suggested_spellings"], knowledge["links"]
    if not suggested:
        return []
    questions: dict[str, dict[str, str | None]] = {}
    for item in filter(is_left_to_buy, items):
        spelling = spelling_of(hass, item.summary)
        if spelling in suggested and spelling not in links:
            questions.setdefault(
                spelling, {"item": item.summary, "same_as": same_as(item)}
            )
    return list(questions.values())


def _store_view(store: ConfigSubentry) -> dict[str, Any]:
    """Return a store with all its sections, including those that every store has."""
    return {
        "id": store.subentry_id,
        "name": store.title,
        "sections": [
            *store.data[CONF_SECTIONS],
            # Without names, since the card has them in the language of each person.
            *({CONF_ID: section_id} for section_id in BUILT_IN_SECTIONS),
        ],
    }
