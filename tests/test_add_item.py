"""Adding items without duplicates."""

import asyncio
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock

import probatio
import pytest
from homeassistant.components.local_todo.todo import LocalTodoListEntity
from homeassistant.components.todo import TodoListEntityFeature
from homeassistant.exceptions import HomeAssistantError

from custom_components.smart_groceries.const import DOMAIN

from .helpers import (
    LIST,
    add,
    add_once,
    add_with_note,
    check_off,
    items,
    link,
    notes,
    sort,
)

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant


@pytest.mark.usefixtures("stores")
@pytest.mark.parametrize(
    ("existing", "item"),
    [("Milk", "milk?"), ("oat milk 2 l", "2 L Oat-milk"), ("2 milk", "milk x2")],
)
async def test_the_same_thing_is_not_added_again(
    hass: HomeAssistant, existing: str, item: str
) -> None:
    """The item that was there first keeps its text."""
    await add(hass, existing)

    assert await add_once(hass, item) == (False, [existing])

    assert await items(hass) == [existing]


@pytest.mark.usefixtures("stores")
@pytest.mark.parametrize(
    ("existing", "item"),
    [("milk 1 l", "milk 2 l"), ("milk", "milk 2 l"), ("milk 2 l", "milk")],
)
async def test_another_amount_is_added_beside_the_first(
    hass: HomeAssistant, existing: str, item: str
) -> None:
    """Nothing is replaced or added together. The answer tells what was there."""
    await add(hass, existing)

    assert await add_once(hass, item) == (True, [existing])

    assert await items(hass) == [existing, item]


@pytest.mark.usefixtures("stores")
async def test_other_products_are_not_similar(hass: HomeAssistant) -> None:
    """Looking alike is not enough."""
    await add(hass, "mjölk", "omega 6")

    assert await add_once(hass, "mjöl") == (True, [])
    assert await add_once(hass, "omega 3") == (True, [])


@pytest.mark.usefixtures("stores")
async def test_all_similar_items_are_in_the_answer(hass: HomeAssistant) -> None:
    """Also when one of them is the same thing."""
    await add(hass, "milk 1 l", "bread", "milk 2 l")

    assert await add_once(hass, "2 l milk") == (False, ["milk 1 l", "milk 2 l"])


@pytest.mark.usefixtures("stores")
async def test_a_checked_off_item_is_unchecked_with_the_new_text(
    hass: HomeAssistant,
) -> None:
    """What was bought last time can be needed again, and is never there twice."""
    await add(hass, "milk 1 l")
    await check_off(hass, "milk 1 l")

    assert await add_once(hass, "Milk") == (True, [])

    assert await items(hass) == ["Milk"]
    assert await items(hass, "completed") == []


@pytest.mark.usefixtures("stores")
async def test_a_checked_off_item_is_unchecked_beside_another_amount(
    hass: HomeAssistant,
) -> None:
    """When the user chose to add it too."""
    await add(hass, "milk 1 l", "milk 2 l")
    await check_off(hass, "milk 2 l")

    assert await add_once(hass, "milk 3 l") == (True, ["milk 1 l"])

    assert await items(hass) == ["milk 1 l", "milk 3 l"]
    assert await items(hass, "completed") == []


@pytest.mark.usefixtures("stores")
async def test_an_item_is_added_beside_one_with_a_note(hass: HomeAssistant) -> None:
    """Both kinds should probably be bought. The next one is already there."""
    await add_with_note(hass, "Milk", "lactose-free")

    assert await add_once(hass, "Milk") == (True, ["Milk"])
    assert await add_once(hass, "Milk") == (False, ["Milk", "Milk"])

    assert await notes(hass) == [("Milk", "lactose-free"), ("Milk", "")]


@pytest.mark.usefixtures("stores")
async def test_the_note_of_a_checked_off_item_is_gone_when_it_is_typed_again(
    hass: HomeAssistant,
) -> None:
    """It may have been about last time, such as "for Saturday"."""
    await add_with_note(hass, "Milk", "for Saturday")
    await check_off(hass, "Milk")

    assert await add_once(hass, "Milk") == (True, [])

    assert await notes(hass) == [("Milk", "")]


@pytest.mark.usefixtures("stores")
async def test_linked_spellings_are_the_same_product(hass: HomeAssistant) -> None:
    """Whichever of them is on the list."""
    await link(hass, "tomatoes", "tomato")
    await link(hass, "love apples", "tomato")
    await add(hass, "tomatoes")

    assert await add_once(hass, "tomato") == (False, ["tomatoes"])
    assert await add_once(hass, "love apples") == (False, ["tomatoes"])
    assert await add_once(hass, "tomato 1 kg") == (True, ["tomatoes"])


@pytest.mark.usefixtures("stores")
async def test_the_list_is_sorted_for_its_current_store(hass: HomeAssistant) -> None:
    """The new item ends up in its section, and the rest is sorted too."""
    await sort(hass, store="Corner Shop")
    await add(hass, "candles", "milk")

    assert await add_once(hass, "bread") == (True, [])

    assert await items(hass) == ["bread", "milk", "candles"]


async def test_the_list_is_sorted_for_the_only_store(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """With only one store, that one is always current."""
    hass.config_entries.async_remove_subentry(stores, "market")
    await add(hass, "candles", "milk")

    await add_once(hass, "bread")

    assert await items(hass) == ["bread", "milk", "candles"]


@pytest.mark.usefixtures("stores")
async def test_the_list_is_not_sorted_if_nothing_was_added(
    hass: HomeAssistant,
) -> None:
    """It does not move while someone is arranging it."""
    await sort(hass, store="Corner Shop")
    await add(hass, "candles", "milk")

    await add_once(hass, "milk")

    assert await items(hass) == ["candles", "milk"]


@pytest.mark.usefixtures("stores")
async def test_without_a_current_store_the_item_is_just_added(
    hass: HomeAssistant,
) -> None:
    """With several stores we do not guess, but that is no reason to fail."""
    await add(hass, "candles", "milk")

    assert await add_once(hass, "bread") == (True, [])

    assert await items(hass) == ["candles", "milk", "bread"]


async def test_stores_are_not_needed(hass: HomeAssistant, stores: ConfigEntry) -> None:
    """Duplicates can be avoided before any store is added."""
    for store_id in ("corner-shop", "market"):
        hass.config_entries.async_remove_subentry(stores, store_id)
    await add(hass, "milk")

    assert await add_once(hass, "bread") == (True, [])
    assert await add_once(hass, "Milk") == (False, ["milk"])


@pytest.mark.usefixtures("stores")
async def test_a_list_that_cannot_be_reordered_still_gets_the_item(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Some to-do integrations cannot move items."""
    await sort(hass, store="Corner Shop")
    monkeypatch.setattr(
        LocalTodoListEntity,
        "supported_features",
        property(lambda _: TodoListEntityFeature.CREATE_TODO_ITEM),
    )
    await add(hass, "milk")

    assert await add_once(hass, "bread") == (True, [])

    assert await items(hass) == ["milk", "bread"]


@pytest.mark.usefixtures("stores")
async def test_the_answer_is_given_even_if_sorting_fails(
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """An error would look as if the item was not added."""
    await sort(hass, store="Corner Shop")
    await add(hass, "milk")
    monkeypatch.setattr(
        LocalTodoListEntity,
        "async_move_todo_item",
        AsyncMock(side_effect=HomeAssistantError("No connection")),
    )

    assert await add_once(hass, "bread") == (True, [])

    assert await items(hass) == ["milk", "bread"]
    assert "todo.groceries could not be sorted: No connection" in caplog.text


@pytest.mark.usefixtures("stores")
async def test_the_same_thing_is_added_once_at_the_same_time(
    hass: HomeAssistant,
) -> None:
    """Two people can add it at once, and a button can be pressed twice."""
    answers = await asyncio.gather(add_once(hass, "milk"), add_once(hass, "Milk"))

    assert answers == [(True, []), (False, ["milk"])]
    assert await items(hass) == ["milk"]


@pytest.mark.usefixtures("stores")
async def test_an_item_needs_a_text(hass: HomeAssistant) -> None:
    """Spaces are not enough."""
    with pytest.raises(probatio.Invalid):
        await add_once(hass, "  ")


@pytest.mark.usefixtures("stores")
async def test_the_answer_is_optional(hass: HomeAssistant) -> None:
    """Simple automations do not need it."""
    await hass.services.async_call(
        DOMAIN, "add_item", {"entity_id": LIST, "item": "milk"}, blocking=True
    )

    assert await items(hass) == ["milk"]
