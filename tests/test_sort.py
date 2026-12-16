"""Sorting a real local to-do list with the sort action."""

from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from homeassistant.components.local_todo.todo import LocalTodoListEntity
from homeassistant.components.todo import TodoListEntityFeature
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

from custom_components.smart_groceries.const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

LIST = "todo.groceries"
OTHER_LIST = "todo.summer_house"


async def set_up_list(hass: HomeAssistant, name: str, key: str) -> None:
    """Set up an empty local to-do list."""
    entry = MockConfigEntry(
        domain="local_todo",
        title=name,
        data={"todo_list_name": name, "storage_key": key},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


@pytest.fixture
async def todo_list(hass: HomeAssistant) -> None:
    """Set up the list that most tests use."""
    await set_up_list(hass, "Groceries", "groceries")


@pytest.fixture
async def other_list(hass: HomeAssistant) -> None:
    """Set up a second list."""
    await set_up_list(hass, "Summer house", "summer_house")


@pytest.fixture
async def stores(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    todo_list: None,  # noqa: ARG001
) -> None:
    """Set up a store with some known products, and a new one without."""
    hass_storage[DOMAIN] = {
        "version": 1,
        "key": DOMAIN,
        "data": {
            "stores": {
                "corner-shop": {
                    "corrections": {
                        "apples": "produce",
                        "bananas": "produce",
                        "bread": "bakery",
                        "cheese": "a-section-since-removed",
                        "milk": "dairy",
                    }
                }
            }
        },
    }
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Smart Groceries",
        subentries_data=[
            {
                "subentry_id": "corner-shop",
                "subentry_type": "store",
                "title": "Corner Shop",
                "unique_id": None,
                "data": {
                    "sections": [
                        {"id": "produce", "name": "Fruit and vegetables"},
                        {"id": "bakery", "name": "Bakery"},
                        {"id": "dairy", "name": "Dairy"},
                    ]
                },
            },
            {
                "subentry_id": "market",
                "subentry_type": "store",
                "title": "Market",
                "unique_id": None,
                "data": {"sections": [{"id": "stalls", "name": "Stalls"}]},
            },
        ],
    )
    entry.add_to_hass(hass)
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED


async def add(hass: HomeAssistant, *items: str, entity_id: str = LIST) -> None:
    """Add items to the end of the list."""
    for item in items:
        await hass.services.async_call(
            "todo", "add_item", {"entity_id": entity_id, "item": item}, blocking=True
        )


async def check_off(hass: HomeAssistant, item: str) -> None:
    """Mark an item as bought."""
    await hass.services.async_call(
        "todo",
        "update_item",
        {"entity_id": LIST, "item": item, "status": "completed"},
        blocking=True,
    )


async def items(hass: HomeAssistant, *status: str, entity_id: str = LIST) -> list[str]:
    """Return the items as the user sees them, in order."""
    response = await hass.services.async_call(
        "todo",
        "get_items",
        {"entity_id": entity_id, "status": list(status) or "needs_action"},
        blocking=True,
        return_response=True,
    )
    return [item["summary"] for item in response[entity_id]["items"]]


def last_saved(hass: HomeAssistant) -> int:
    """Return when the list was last saved."""
    path = Path(hass.config.path(".storage/local_todo.groceries.ics"))
    return path.stat().st_mtime_ns


async def sort(
    hass: HomeAssistant, store: str = "Corner Shop", entity_id: str = LIST
) -> None:
    """Sort the list for a store."""
    await hass.services.async_call(
        DOMAIN, "sort", {"entity_id": entity_id, "store": store}, blocking=True
    )


@pytest.mark.usefixtures("stores")
async def test_items_follow_the_order_of_the_sections(hass: HomeAssistant) -> None:
    """Items end up in the order you walk through the store."""
    await add(hass, "milk", "bread", "apples")

    await sort(hass)

    assert await items(hass) == ["apples", "bread", "milk"]


@pytest.mark.usefixtures("stores", "other_list")
async def test_a_store_can_sort_any_list(hass: HomeAssistant) -> None:
    """Stores are shared, and lists do not have to be set up first."""
    await add(hass, "milk", "bread", "apples")
    await add(hass, "bread", "bananas", entity_id=OTHER_LIST)

    await sort(hass)
    await sort(hass, entity_id=OTHER_LIST)

    assert await items(hass) == ["apples", "bread", "milk"]
    assert await items(hass, entity_id=OTHER_LIST) == ["bananas", "bread"]


@pytest.mark.usefixtures("stores")
async def test_unknown_items_go_last(hass: HomeAssistant) -> None:
    """Items without a section end up last, in alphabetical order."""
    await add(hass, "light bulbs", "milk", "candles", "apples")

    await sort(hass)

    assert await items(hass) == ["apples", "milk", "candles", "light bulbs"]


@pytest.mark.usefixtures("stores")
async def test_items_in_a_section_are_alphabetical(hass: HomeAssistant) -> None:
    """Items in the same section are in alphabetical order."""
    await add(hass, "bread", "bananas", "apples")

    await sort(hass)

    assert await items(hass) == ["apples", "bananas", "bread"]


@pytest.mark.usefixtures("stores")
async def test_items_from_a_removed_section_count_as_unknown(
    hass: HomeAssistant,
) -> None:
    """Removing a section from a store does not break sorting."""
    await add(hass, "cheese", "milk", "bread")

    await sort(hass)

    assert await items(hass) == ["bread", "milk", "cheese"]


@pytest.mark.usefixtures("stores")
async def test_capitals_do_not_affect_the_order(hass: HomeAssistant) -> None:
    """Phones often start the first word with a capital."""
    await add(hass, "Batteries", "candles", "Light bulbs", "aluminium foil")

    await sort(hass)

    assert await items(hass) == [
        "aluminium foil",
        "Batteries",
        "candles",
        "Light bulbs",
    ]


@pytest.mark.usefixtures("stores")
@pytest.mark.parametrize(
    ("language", "expected"),
    [
        ("sv", ["crème fraiche", "curry", "zucchini", "Ål", "ägg", "öl"]),
        ("en", ["ägg", "Ål", "crème fraiche", "curry", "öl", "zucchini"]),
    ],
)
async def test_accented_letters_follow_the_language(
    hass: HomeAssistant, language: str, expected: list[str]
) -> None:
    """In Swedish å, ä and ö come after z. Other accents do not matter."""
    hass.config.language = language
    await add(hass, "öl", "curry", "ägg", "zucchini", "crème fraiche", "Ål")

    await sort(hass)

    assert await items(hass) == expected


@pytest.mark.usefixtures("stores")
async def test_a_new_store_sorts_alphabetically(hass: HomeAssistant) -> None:
    """Nothing is known about a new store, so everything is under "Other"."""
    await add(hass, "milk", "bread", "apples")

    await sort(hass, store="Market")

    assert await items(hass) == ["apples", "bread", "milk"]


@pytest.mark.usefixtures("stores")
async def test_a_sorted_list_is_not_saved_again(hass: HomeAssistant) -> None:
    """Every move is saved, and on an online list that is a slow request."""
    await add(hass, "apples", "bread", "milk")
    saved = last_saved(hass)

    await sort(hass)

    assert last_saved(hass) == saved


@pytest.mark.usefixtures("stores")
@pytest.mark.parametrize(
    ("before", "checked_off", "after"),
    [
        (["milk", "apples", "bread"], ["milk"], ["milk", "apples", "bread"]),
        (["milk", "bread", "apples"], ["milk"], ["milk", "apples", "bread"]),
        (
            ["milk", "cheese", "bread", "candles", "apples"],
            ["cheese", "candles"],
            ["apples", "cheese", "bread", "candles", "milk"],
        ),
    ],
)
async def test_checked_off_items_stay_where_they_are(
    hass: HomeAssistant, before: list[str], checked_off: list[str], after: list[str]
) -> None:
    """Only what is left to buy is sorted, around what is checked off."""
    await add(hass, *before)
    for item in checked_off:
        await check_off(hass, item)

    await sort(hass)

    assert await items(hass, "needs_action", "completed") == after


@pytest.mark.usefixtures("stores")
async def test_unknown_store_is_explained(hass: HomeAssistant) -> None:
    """A misspelled store gives a message that names it."""
    with pytest.raises(ServiceValidationError, match="no store named Corner Shpo"):
        await sort(hass, store="Corner Shpo")


@pytest.mark.usefixtures("stores")
async def test_list_that_is_not_available_is_explained(hass: HomeAssistant) -> None:
    """The list itself can be gone, for example while its integration reloads."""
    [entry] = hass.config_entries.async_entries("local_todo")
    await hass.config_entries.async_unload(entry.entry_id)

    with pytest.raises(HomeAssistantError, match=r"todo\.groceries is not available"):
        await sort(hass)


@pytest.mark.usefixtures("stores")
async def test_list_that_cannot_be_reordered_is_explained(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Some to-do integrations cannot move items."""
    monkeypatch.setattr(
        LocalTodoListEntity,
        "supported_features",
        property(lambda _: TodoListEntityFeature.CREATE_TODO_ITEM),
    )
    await add(hass, "milk", "bread")

    with pytest.raises(ServiceValidationError, match="does not support"):
        await sort(hass)

    assert await items(hass) == ["milk", "bread"]
