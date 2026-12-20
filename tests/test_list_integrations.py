"""Smart Groceries on to-do lists from integrations other than Local To-do."""

from typing import TYPE_CHECKING

import pytest
from pytest_homeassistant.common import MockConfigEntry

from .helpers import add, add_once, check_off, items, sort

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

SHOPPING_LIST = "todo.shopping_list"


@pytest.fixture
async def shopping_list(hass: HomeAssistant) -> None:
    """Set up the built-in Shopping List, empty."""
    entry = MockConfigEntry(domain="shopping_list")
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


@pytest.mark.usefixtures("stores", "shopping_list")
async def test_shopping_list_can_be_sorted(hass: HomeAssistant) -> None:
    """Items end up in the order you walk through the store."""
    await add(hass, "milk", "bread", "apples", entity_id=SHOPPING_LIST)

    await sort(hass, entity_id=SHOPPING_LIST)

    assert await items(hass, entity_id=SHOPPING_LIST) == ["apples", "bread", "milk"]


@pytest.mark.usefixtures("stores", "shopping_list")
async def test_shopping_list_duplicates_are_cleaned_up(hass: HomeAssistant) -> None:
    """As when the same item is added twice by voice, and checked off twice."""
    await sort(hass, entity_id=SHOPPING_LIST)
    await add(hass, "2 l milk", "bread", entity_id=SHOPPING_LIST)
    await check_off(hass, "bread", entity_id=SHOPPING_LIST)
    await add(hass, "Milk 2 L", "bread", entity_id=SHOPPING_LIST)
    await hass.async_block_till_done()
    await check_off(hass, "bread", entity_id=SHOPPING_LIST)
    await hass.async_block_till_done()

    assert await items(hass, entity_id=SHOPPING_LIST) == ["2 l milk"]
    assert await items(hass, "completed", entity_id=SHOPPING_LIST) == ["bread"]


@pytest.mark.usefixtures("stores", "shopping_list")
async def test_shopping_list_items_are_added_in_their_section(
    hass: HomeAssistant,
) -> None:
    """In the order of the store, and the same thing is not added again."""
    await sort(hass, entity_id=SHOPPING_LIST)
    await add(hass, "milk", "apples", entity_id=SHOPPING_LIST)

    assert await add_once(hass, "bread", entity_id=SHOPPING_LIST) == (True, [])
    assert await add_once(hass, "Milk", entity_id=SHOPPING_LIST) == (
        False,
        ["milk"],
    )

    assert await items(hass, entity_id=SHOPPING_LIST) == ["apples", "bread", "milk"]
