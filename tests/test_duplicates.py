"""One product once: checked-off items as history, and duplicate cleanup."""

from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

from custom_components.smart_groceries.storage import DATA_KNOWLEDGE

from .helpers import (
    OTHER_LIST,
    add,
    add_once,
    add_with_note,
    check_off,
    choose_ai,
    items,
    link,
    notes,
    restart,
    sort,
    suggest,
)


@pytest.mark.usefixtures("stores")
async def test_checking_off_removes_an_older_checked_off_item(
    hass: HomeAssistant,
) -> None:
    """The one checked off last stays, written as it was."""
    await sort(hass)
    await add(hass, "milk", "bread", "Milk 2 l")
    await check_off(hass, "milk")

    await check_off(hass, "Milk 2 l")
    await hass.async_block_till_done()

    assert await items(hass, "completed") == ["Milk 2 l"]
    assert await items(hass) == ["bread"]


@pytest.mark.usefixtures("stores")
async def test_the_same_amount_added_twice_is_kept_once(hass: HomeAssistant) -> None:
    """As when it is added by voice. The item that was there first stays."""
    await sort(hass)
    await add(hass, "2 l milk")

    await add(hass, "bread", "Milk 2 L")
    await hass.async_block_till_done()

    assert await items(hass) == ["2 l milk", "bread"]


@pytest.mark.usefixtures("stores")
async def test_a_checked_off_item_goes_when_its_product_is_added(
    hass: HomeAssistant,
) -> None:
    """A product is never both left to buy and checked off."""
    await sort(hass)
    await add(hass, "milk 1 l")
    await check_off(hass, "milk 1 l")

    await add(hass, "Milk")
    await hass.async_block_till_done()

    assert await items(hass) == ["Milk"]
    assert await items(hass, "completed") == []


@pytest.mark.usefixtures("stores")
async def test_different_amounts_left_to_buy_are_left_alone(
    hass: HomeAssistant,
) -> None:
    """That is what "Add too" makes."""
    await sort(hass)

    await add(hass, "milk 1 l", "milk 2 l", "milk")
    await hass.async_block_till_done()

    assert await items(hass) == ["milk 1 l", "milk 2 l", "milk"]


@pytest.mark.usefixtures("stores")
async def test_amounts_follow_the_language_of_home_assistant(
    hass: HomeAssistant,
) -> None:
    """An amount with a unit of only that language is not lost."""
    hass.config.language = "de"
    await sort(hass)

    await add(hass, "Senf", "1 Tube Senf", "Senf 1 Tube")
    await hass.async_block_till_done()

    assert await items(hass) == ["Senf", "1 Tube Senf"]


@pytest.mark.usefixtures("stores")
async def test_different_notes_left_to_buy_are_left_alone(hass: HomeAssistant) -> None:
    """Both kinds should probably be bought. No note is also a difference."""
    await sort(hass)

    await add(hass, "Milk")
    await add_with_note(hass, "Milk", "lactose-free")
    await add_with_note(hass, "milk", "for Saturday")
    await hass.async_block_till_done()

    assert await notes(hass) == [
        ("Milk", ""),
        ("Milk", "lactose-free"),
        ("milk", "for Saturday"),
    ]


@pytest.mark.usefixtures("stores")
async def test_the_same_note_is_kept_once(hass: HomeAssistant) -> None:
    """An empty note is no note."""
    await sort(hass)

    await add_with_note(hass, "Milk", "lactose-free")
    await add_with_note(hass, "milk", "lactose-free")
    await add(hass, "bread")
    await add_with_note(hass, "Bread", " ")
    await hass.async_block_till_done()

    assert await notes(hass) == [("Milk", "lactose-free"), ("bread", "")]


@pytest.mark.usefixtures("stores")
async def test_one_checked_off_item_is_kept_whatever_the_note(
    hass: HomeAssistant,
) -> None:
    """They are only history, as with different amounts."""
    await sort(hass)
    await add_with_note(hass, "Milk", "lactose-free")
    await add(hass, "milk 2 l")
    await check_off(hass, "Milk")

    await check_off(hass, "milk 2 l")
    await hass.async_block_till_done()

    assert await notes(hass, "completed") == [("milk 2 l", "")]


@pytest.mark.usefixtures("stores")
async def test_adding_with_smart_groceries_makes_a_list_shopping(
    hass: HomeAssistant,
) -> None:
    """Also without a current store, when nothing is sorted."""
    await add_once(hass, "bread")

    await add(hass, "milk", "milk")
    await hass.async_block_till_done()

    assert await items(hass) == ["bread", "milk"]


@pytest.mark.usefixtures("stores", "other_list")
async def test_other_lists_are_not_touched(hass: HomeAssistant) -> None:
    """Such as chores, until Smart Groceries is used with them."""
    await sort(hass)

    await add(hass, "water plants", "water plants", entity_id=OTHER_LIST)
    await hass.async_block_till_done()

    assert await items(hass, entity_id=OTHER_LIST) == ["water plants", "water plants"]


async def test_shopping_lists_are_remembered(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """Also after a restart."""
    await sort(hass)
    await restart(hass, stores)

    await add(hass, "milk", "milk")
    await hass.async_block_till_done()

    assert await items(hass) == ["milk"]


@pytest.mark.usefixtures("stores")
async def test_linked_spellings_are_the_same_product(hass: HomeAssistant) -> None:
    """Whichever of them was added."""
    await sort(hass)
    await link(hass, "tomatoes", "tomato")

    await add(hass, "tomato", "Tomatoes")
    await hass.async_block_till_done()

    assert await items(hass) == ["tomato"]


async def test_spellings_the_ai_suggested_are_not_the_same_product(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """They only count for sorting."""
    ai = await choose_ai(hass, stores)
    ai.spellings = {"whole milk": "milk"}
    await sort(hass)
    await add(hass, "milk", "whole milk")
    await suggest(hass)
    assert hass.data[DATA_KNOWLEDGE]["suggested_spellings"] == {"wholemilk": "milk"}

    await add(hass, "bread")
    await hass.async_block_till_done()

    assert sorted(await items(hass)) == ["bread", "milk", "whole milk"]
