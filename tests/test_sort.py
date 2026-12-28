"""Sorting a real local to-do list with the sort action."""

from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from homeassistant.components.local_todo.todo import LocalTodoListEntity
from homeassistant.components.todo import TodoListEntityFeature
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from .helpers import OTHER_LIST, add, check_off, items, sort

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant


def last_saved(hass: HomeAssistant) -> int:
    """Return when the list was last saved."""
    path = Path(hass.config.path(".storage/local_todo.groceries.ics"))
    return path.stat().st_mtime_ns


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
async def test_section_is_found_whatever_form_an_item_is_written_in(
    hass: HomeAssistant,
) -> None:
    """The text on the list is kept exactly as it was written."""
    await add(hass, "candles", "Milk 2 l", "2 x Bread?", "500g  apples")

    await sort(hass)

    assert await items(hass) == ["500g  apples", "2 x Bread?", "Milk 2 l", "candles"]


@pytest.mark.usefixtures("stores")
async def test_items_are_alphabetical_by_product(hass: HomeAssistant) -> None:
    """The same product ends up together, also under "Other"."""
    await add(
        hass,
        "soap",
        "Ice-cream 1 l",
        "2 tea",
        "iced coffee",
        "ice cream",
        "tea",
        "nuts",
    )

    await sort(hass)

    assert await items(hass) == [
        "Ice-cream 1 l",
        "ice cream",
        "iced coffee",
        "nuts",
        "soap",
        "2 tea",
        "tea",
    ]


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
        ("de", ["ägg", "Ål", "crème fraiche", "curry", "öl", "zucchini"]),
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
@pytest.mark.parametrize(
    ("language", "expected"),
    [
        ("es", ["nuez", "nuggets", "ñame", "ñoquis", "oliva"]),
        ("en", ["ñame", "ñoquis", "nuez", "nuggets", "oliva"]),
        ("pl", ["lody", "luksusowa", "łazanki", "łosoś", "mak"]),
        ("pl", ["seler", "syrop", "śledź", "śmietana", "tofu"]),
        ("pl", ["zupa", "źrebięcina", "żelki", "żurek"]),
    ],
)
async def test_some_letters_come_right_after_another(
    hass: HomeAssistant, language: str, expected: list[str]
) -> None:
    """In Spanish ñ comes after n, and Polish has several such letters."""
    hass.config.language = language
    await add(hass, *reversed(expected))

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
async def test_an_item_that_belongs_last_is_moved_alone(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The items after it are already in order, and every move is a slow save."""
    await add(hass, "candles", "apples", "bread", "milk")
    moved = []
    move = LocalTodoListEntity.async_move_todo_item

    async def count_moves(
        entity: LocalTodoListEntity, uid: str, previous_uid: str | None = None
    ) -> None:
        moved.append(uid)
        await move(entity, uid, previous_uid)

    monkeypatch.setattr(LocalTodoListEntity, "async_move_todo_item", count_moves)

    await sort(hass)

    assert await items(hass) == ["apples", "bread", "milk", "candles"]
    assert len(moved) == 1


@pytest.mark.usefixtures("stores")
@pytest.mark.parametrize(
    ("before", "checked_off", "after"),
    [
        (["milk", "apples", "bread"], ["milk"], ["milk", "apples", "bread"]),
        (["milk", "bread", "apples"], ["milk"], ["milk", "apples", "bread"]),
        (["milk", "cheese", "apples"], ["cheese"], ["apples", "cheese", "milk"]),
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
