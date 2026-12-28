"""Items added some other way are moved to their place in the list."""

from datetime import timedelta
from typing import TYPE_CHECKING

import pytest
from homeassistant.components.local_todo.todo import LocalTodoListEntity
from homeassistant.components.todo import TodoListEntityFeature
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from .helpers import (
    LIST,
    OTHER_LIST,
    add,
    add_once,
    check_off,
    choose_ai,
    items,
    restart,
    sort,
)

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant


class Moves:
    """The moves asked of the list, which are slow on an online list."""

    def __init__(self) -> None:
        """Start without any, and with a connection."""
        self.count = 0
        self.fail = False
        self.error: type[Exception] = HomeAssistantError


@pytest.fixture
def moves(monkeypatch: pytest.MonkeyPatch) -> Moves:
    """Count the moves, and let them fail if asked to."""
    moves = Moves()
    move = LocalTodoListEntity.async_move_todo_item

    async def count_moves(
        entity: LocalTodoListEntity, uid: str, previous_uid: str | None = None
    ) -> None:
        moves.count += 1
        if moves.fail:
            # As some lists do also when a change fails.
            entity.async_write_ha_state()
            entity.async_update_listeners()
            msg = "No connection"
            raise moves.error(msg)
        await move(entity, uid, previous_uid)

    monkeypatch.setattr(LocalTodoListEntity, "async_move_todo_item", count_moves)
    return moves


async def a_moment_later(hass: HomeAssistant, seconds: float = 10) -> None:
    """Let some time pass without other changes."""
    await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))
    await hass.async_block_till_done()


async def set_status(hass: HomeAssistant, item: str, status: str) -> None:
    """Check an item off or uncheck it, as in Home Assistant's own list view."""
    await hass.services.async_call(
        "todo",
        "update_item",
        {"entity_id": LIST, "item": item, "status": status},
        blocking=True,
    )


async def drag_first(hass: HomeAssistant, item: str) -> None:
    """Drag an item to the top, as in Home Assistant's own list view."""
    entity = hass.data["todo"].get_entity(LIST)
    [uid] = [known.uid for known in entity.todo_items if known.summary == item]
    await entity.async_move_todo_item(uid)


@pytest.mark.usefixtures("stores")
async def test_a_new_item_is_moved_to_its_place(hass: HomeAssistant) -> None:
    """As when it is added by voice."""
    await add(hass, "apples", "milk")
    await sort(hass)

    await add(hass, "bread")
    await a_moment_later(hass)

    assert await items(hass) == ["apples", "bread", "milk"]


@pytest.mark.usefixtures("stores")
async def test_an_unchecked_item_is_moved_to_its_place(hass: HomeAssistant) -> None:
    """It is left to buy again, wherever it was checked off."""
    await add(hass, "bread", "apples", "milk")
    await check_off(hass, "bread")
    await sort(hass)
    assert await items(hass, "needs_action", "completed") == ["bread", "apples", "milk"]

    await set_status(hass, "bread", "needs_action")
    await a_moment_later(hass)

    assert await items(hass) == ["apples", "bread", "milk"]


@pytest.mark.usefixtures("stores")
async def test_an_order_made_by_hand_is_kept(hass: HomeAssistant) -> None:
    """Only the new item is moved, to right after the one before it in the store."""
    await add(hass, "apples", "bread", "milk")
    await sort(hass)
    await drag_first(hass, "milk")

    await add(hass, "bananas")
    await a_moment_later(hass)

    assert await items(hass) == ["milk", "apples", "bananas", "bread"]


@pytest.mark.usefixtures("stores")
async def test_dragging_moves_nothing_else(hass: HomeAssistant, moves: Moves) -> None:
    """No item is new."""
    await add(hass, "apples", "bread", "milk")
    await sort(hass)

    await drag_first(hass, "milk")
    await a_moment_later(hass)

    assert await items(hass) == ["milk", "apples", "bread"]
    assert moves.count == 1


@pytest.mark.usefixtures("stores")
async def test_the_first_item_in_the_store_goes_first(hass: HomeAssistant) -> None:
    """There is no item to go after."""
    await add(hass, "bread", "milk")
    await sort(hass)

    await add(hass, "apples")
    await a_moment_later(hass)

    assert await items(hass) == ["apples", "bread", "milk"]


@pytest.mark.usefixtures("stores")
async def test_new_items_are_moved_at_once_in_the_fewest_moves(
    hass: HomeAssistant, moves: Moves
) -> None:
    """Those that are already in place are left there."""
    await add(hass, "apples", "milk")
    await sort(hass)

    await add(hass, "candles", "bread", "soap")
    await hass.async_block_till_done()
    assert await items(hass) == ["apples", "milk", "candles", "bread", "soap"]

    await a_moment_later(hass)
    assert await items(hass) == ["apples", "bread", "milk", "candles", "soap"]
    assert moves.count == 1


@pytest.mark.usefixtures("stores")
async def test_checked_off_items_do_not_cause_moves(
    hass: HomeAssistant, moves: Moves
) -> None:
    """The new item is already after the one before it that is left to buy."""
    await add(hass, "apples", "milk")
    await sort(hass)
    await check_off(hass, "milk")

    await add(hass, "bread")
    await a_moment_later(hass)

    assert await items(hass, "needs_action", "completed") == ["apples", "milk", "bread"]
    assert moves.count == 0


@pytest.mark.usefixtures("stores")
async def test_a_duplicate_is_removed_and_not_moved(
    hass: HomeAssistant, moves: Moves
) -> None:
    """The one that was there first stays where it is."""
    await add(hass, "apples", "bread", "milk")
    await sort(hass)

    await add(hass, "Apples")
    await a_moment_later(hass)

    assert await items(hass) == ["apples", "bread", "milk"]
    assert moves.count == 0


@pytest.mark.usefixtures("stores", "other_list")
async def test_other_lists_are_left_alone(hass: HomeAssistant) -> None:
    """Such as chores, until Smart Groceries is used with them."""
    await sort(hass)

    await add(hass, "milk", "apples", entity_id=OTHER_LIST)
    await a_moment_later(hass)

    assert await items(hass, entity_id=OTHER_LIST) == ["milk", "apples"]


@pytest.mark.usefixtures("stores")
async def test_without_a_current_store_nothing_is_moved(hass: HomeAssistant) -> None:
    """It is not known which store to follow, though the list is used for shopping."""
    await add_once(hass, "milk")

    await add(hass, "apples")
    await a_moment_later(hass)

    assert await items(hass) == ["milk", "apples"]


@pytest.mark.usefixtures("stores")
async def test_a_list_that_cannot_be_reordered_is_left_alone(
    hass: HomeAssistant, moves: Moves, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Some to-do integrations cannot move items."""
    await sort(hass)
    monkeypatch.setattr(
        LocalTodoListEntity,
        "supported_features",
        property(lambda _: TodoListEntityFeature.CREATE_TODO_ITEM),
    )

    await add(hass, "milk", "apples")
    await a_moment_later(hass)

    assert await items(hass) == ["milk", "apples"]
    assert moves.count == 0


async def test_nothing_is_moved_after_a_restart_until_the_next_change(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """It is not known what is new. Then only what is new since is moved."""
    await sort(hass)
    await hass.config_entries.async_unload(stores.entry_id)
    await add(hass, "milk", "apples")
    await restart(hass, stores)
    await a_moment_later(hass)
    assert await items(hass) == ["milk", "apples"]

    await add(hass, "bananas")
    await a_moment_later(hass)

    assert await items(hass) == ["milk", "apples", "bananas"]


@pytest.mark.usefixtures("stores")
async def test_nothing_is_moved_after_the_list_is_reloaded(
    hass: HomeAssistant, moves: Moves
) -> None:
    """Also not what was waiting to be moved."""
    await add(hass, "bread", "milk")
    await sort(hass)
    [entry] = hass.config_entries.async_entries("local_todo")

    await add(hass, "apples")
    await hass.async_block_till_done()
    await hass.config_entries.async_reload(entry.entry_id)
    await a_moment_later(hass)

    assert await items(hass) == ["bread", "milk", "apples"]
    assert moves.count == 0


@pytest.mark.usefixtures("stores")
async def test_a_failed_move_is_tried_again_after_the_next_change(
    hass: HomeAssistant, moves: Moves, caplog: pytest.LogCaptureFixture
) -> None:
    """Not before, since a list without a connection would be asked all the time."""
    await add(hass, "bread", "milk")
    await sort(hass)
    moves.fail = True

    await add(hass, "apples")
    await a_moment_later(hass)
    await a_moment_later(hass, seconds=20)
    assert await items(hass) == ["bread", "milk", "apples"]
    assert moves.count == 1
    assert "New items on todo.groceries could not be moved: No connection" in (
        caplog.text
    )

    moves.fail = False
    await add(hass, "soap")
    await a_moment_later(hass, seconds=30)
    assert await items(hass) == ["apples", "bread", "milk", "soap"]


@pytest.mark.usefixtures("stores")
async def test_a_failed_move_is_not_tried_again_once_the_list_is_sorted(
    hass: HomeAssistant, moves: Moves
) -> None:
    """The item has been in its place, so where it is dragged after that is kept."""
    await add(hass, "bread", "milk")
    await sort(hass)
    moves.fail = True
    await add(hass, "apples")
    await a_moment_later(hass)
    moves.fail = False
    await sort(hass)
    await drag_first(hass, "milk")

    await add(hass, "soap")
    await a_moment_later(hass, seconds=20)

    assert await items(hass) == ["milk", "soap", "apples", "bread"]


@pytest.mark.usefixtures("stores")
async def test_a_failed_move_is_tried_again_also_after_an_outage(
    hass: HomeAssistant, moves: Moves, monkeypatch: pytest.MonkeyPatch
) -> None:
    """That is often why it failed. What is new is still known."""
    await add(hass, "bread", "milk")
    await sort(hass)
    moves.fail = True
    await add(hass, "apples")
    await a_moment_later(hass)
    entity = hass.data["todo"].get_entity(LIST)
    with monkeypatch.context() as patched:
        patched.setattr(entity, "_attr_available", False)
        entity.async_write_ha_state()
        assert hass.states.get(LIST).state == "unavailable"
        await a_moment_later(hass, seconds=20)
    moves.fail = False
    entity.async_write_ha_state()

    await add(hass, "soap")
    await a_moment_later(hass, seconds=30)

    assert await items(hass) == ["apples", "bread", "milk", "soap"]


async def test_nothing_is_moved_after_smart_groceries_is_unloaded(
    hass: HomeAssistant, stores: ConfigEntry, moves: Moves
) -> None:
    """Also not what was just added."""
    await add(hass, "bread", "milk")
    await sort(hass)

    await add(hass, "apples")
    await hass.config_entries.async_reload(stores.entry_id)
    await a_moment_later(hass)

    assert await items(hass) == ["bread", "milk", "apples"]
    assert moves.count == 0


@pytest.mark.usefixtures("stores")
async def test_errors_of_the_list_itself_are_logged_too(
    hass: HomeAssistant, moves: Moves, caplog: pytest.LogCaptureFixture
) -> None:
    """Some lists do not turn them into Home Assistant's own."""
    await add(hass, "bread", "milk")
    await sort(hass)
    moves.fail = True
    moves.error = ConnectionError

    await add(hass, "apples")
    await a_moment_later(hass)

    assert "New items on todo.groceries could not be moved: No connection" in (
        caplog.text
    )


async def test_the_ai_is_never_asked(hass: HomeAssistant, stores: ConfigEntry) -> None:
    """Unknown items go last, under "Other", until someone asks it."""
    ai = await choose_ai(hass, stores)
    await add(hass, "milk")
    await sort(hass)

    await add(hass, "soap", "candles")
    await a_moment_later(hass)

    assert await items(hass) == ["milk", "candles", "soap"]
    assert ai.requests == []
