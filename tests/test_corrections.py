"""Choosing which section a product belongs to in a store."""

import asyncio
from typing import TYPE_CHECKING, Any

import probatio
import pytest
from homeassistant.components.local_todo.todo import LocalTodoListEntity
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from custom_components.smart_groceries.const import DOMAIN

from .helpers import OTHER_LIST, add, correct, items, message, restart, sort

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant


@pytest.mark.usefixtures("stores")
@pytest.mark.parametrize("product", ["oat milk", "2 x Oat-milk?"])
async def test_a_product_is_sorted_into_the_chosen_section(
    hass: HomeAssistant, product: str
) -> None:
    """It does not matter how the product is written, here or on the list."""
    await add(hass, "candles", "Oatmilk 1 l", "oat milk", "bread")

    await correct(hass, product, "Dairy and eggs")
    await sort(hass)

    assert await items(hass) == ["bread", "Oatmilk 1 l", "oat milk", "candles"]


@pytest.mark.usefixtures("stores", "other_list")
async def test_a_correction_sorts_the_lists_in_the_order_of_its_store(
    hass: HomeAssistant,
) -> None:
    """Not lists for another store, or that are not used for shopping."""
    await add(hass, "apples", "bread", "milk")
    await sort(hass)
    await add(hass, "milk", "apples", entity_id=OTHER_LIST)

    await correct(hass, "bread", "Stalls", store="Market")
    assert await items(hass) == ["apples", "bread", "milk"]

    await correct(hass, "milk", "Fruit and greens")
    assert await items(hass) == ["apples", "milk", "bread"]
    assert await items(hass, entity_id=OTHER_LIST) == ["milk", "apples"]


@pytest.mark.usefixtures("stores")
async def test_a_correction_does_not_undo_a_switch_to_another_store(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On a slow list, it can come while the list is sorted for the other store."""
    await correct(hass, "milk", "Stalls", store="Market")
    await add(hass, "apples", "bread", "milk")
    await sort(hass)
    move = LocalTodoListEntity.async_move_todo_item
    moving, go_on = asyncio.Event(), asyncio.Event()

    async def move_slowly(*args: Any) -> None:
        """Move an item like a list on the internet does."""
        moving.set()
        await go_on.wait()
        await move(*args)

    monkeypatch.setattr(LocalTodoListEntity, "async_move_todo_item", move_slowly)
    switching = hass.async_create_task(sort(hass, store="Market"))
    await moving.wait()
    correcting = hass.async_create_task(correct(hass, "bread", "Fruit and greens"))
    await asyncio.sleep(0.01)
    go_on.set()
    await asyncio.gather(switching, correcting)

    assert await items(hass) == ["milk", "apples", "bread"]
    await sort(hass, store=None)
    assert await items(hass) == ["milk", "apples", "bread"]


@pytest.mark.usefixtures("stores")
async def test_a_correction_that_changes_nothing_does_not_sort(
    hass: HomeAssistant,
) -> None:
    """The order is not outdated, so one made by hand is kept."""
    await add(hass, "bread", "milk")
    await sort(hass)
    await add(hass, "apples", "soap")

    await correct(hass, "milk", "Dairy and eggs")
    await correct(hass, "soap", "Other")

    assert await items(hass) == ["bread", "milk", "apples", "soap"]


@pytest.mark.usefixtures("stores")
async def test_a_correction_is_remembered_also_if_the_list_cannot_be_sorted_now(
    hass: HomeAssistant,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Such as when a list on the internet has no connection."""
    await add(hass, "apples", "bread", "milk")
    await sort(hass)

    async def no_connection(*_: Any) -> None:
        """Fail like a list on the internet can do."""
        msg = "No connection"
        raise HomeAssistantError(msg)

    with monkeypatch.context() as patched:
        patched.setattr(LocalTodoListEntity, "async_move_todo_item", no_connection)
        await correct(hass, "milk", "Fruit and greens")
    assert "todo.groceries could not be sorted: No connection" in caplog.text

    await sort(hass)
    assert await items(hass) == ["apples", "milk", "bread"]


@pytest.mark.usefixtures("stores")
async def test_a_correction_only_applies_to_its_store(hass: HomeAssistant) -> None:
    """Stores keep the same product in different places."""
    await add(hass, "apples", "candles", "oat milk")
    await correct(hass, "oat milk", "Dairy and eggs", store="Corner Shop")

    await correct(hass, "oat milk", "Stalls", store="Market")

    await sort(hass, store="Market")
    assert await items(hass) == ["oat milk", "apples", "candles"]
    await sort(hass, store="Corner Shop")
    assert await items(hass) == ["apples", "oat milk", "candles"]


@pytest.mark.usefixtures("stores")
async def test_a_new_correction_replaces_the_earlier_one(hass: HomeAssistant) -> None:
    """The user can change their mind, also by writing the product differently."""
    await add(hass, "apples", "bread", "oat milk")
    await correct(hass, "oat milk", "Dairy and eggs")

    await correct(hass, "Oat-milk 1 l", "Fruit and greens")
    await sort(hass)

    assert await items(hass) == ["apples", "oat milk", "bread"]


@pytest.mark.usefixtures("stores")
@pytest.mark.parametrize(
    ("language", "other"),
    [
        ("en", "Other"),
        ("sv", "Övrigt"),
        ("en", "Övrigt"),
        ("sv", "Other"),
        ("de", "Sonstiges"),
        ("nl", "Overig"),
        ("fr", "Autres"),
        ("it", "Altro"),
        ("es", "Otros"),
        ("pl", "Inne"),
    ],
)
async def test_other_can_be_chosen(
    hass: HomeAssistant, language: str, other: str
) -> None:
    """It is in no store's own sections, but every store ends with it."""
    hass.config.language = language
    await add(hass, "apples", "oat milk", "bread")
    await correct(hass, "oat milk", "Fruit and greens")

    await correct(hass, "oat milk", other)
    await sort(hass)

    assert await items(hass) == ["apples", "bread", "oat milk"]


@pytest.mark.usefixtures("stores")
@pytest.mark.parametrize(
    ("language", "not_in_store"),
    [
        ("en", "Not in this store"),
        ("sv", "Finns inte i butiken"),
        ("en", "Finns inte i butiken"),
        ("sv", "Not in this store"),
        ("de", "Nicht in diesem Geschäft"),
        ("nl", "Niet in deze winkel"),
        ("fr", "Pas dans ce magasin"),
        ("it", "Non in questo negozio"),
        ("es", "No está en esta tienda"),
        ("pl", "Nie w tym sklepie"),
    ],
)
async def test_a_product_the_store_does_not_sell_goes_after_other(
    hass: HomeAssistant, language: str, not_in_store: str
) -> None:
    """Only in that store. In another one, it is in its usual section."""
    hass.config.language = language
    await add(hass, "bread", "soap", "candles")
    await correct(hass, "bread", "Stalls", store="Market")

    await correct(hass, "bread", not_in_store)

    await sort(hass)
    assert await items(hass) == ["candles", "soap", "bread"]
    await sort(hass, store="Market")
    assert await items(hass) == ["bread", "candles", "soap"]


async def test_that_a_store_does_not_sell_a_product_survives_a_restart(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """The section is not saved with the store, but what is in it is remembered."""
    await add(hass, "bread", "soap")
    await correct(hass, "bread", "Not in this store")

    await restart(hass, stores)
    await sort(hass)

    assert await items(hass) == ["soap", "bread"]


async def test_corrections_survive_a_restart(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """They are saved right away."""
    await add(hass, "candles", "oat milk", "bread")
    await correct(hass, "oat milk", "Dairy and eggs")

    await restart(hass, stores)
    await sort(hass)

    assert await items(hass) == ["bread", "oat milk", "candles"]


async def test_a_correction_to_other_is_remembered(
    hass: HomeAssistant, stores: ConfigEntry, hass_storage: dict[str, Any]
) -> None:
    """
    It is still there after a restart, and after the store is renamed.

    Looks at what is saved, since unknown products are sorted the same way.
    """

    def saved_section() -> str | None:
        """Return the section id saved for the product."""
        knowledge = hass_storage[DOMAIN]["data"]["stores"]["corner-shop"]
        return knowledge["corrections"].get("candles")

    await correct(hass, "candles", "Other")
    await restart(hass, stores)
    await correct(hass, "oat milk", "Dairy and eggs")
    assert saved_section() == "other"

    hass.config_entries.async_update_subentry(
        stores, stores.subentries["corner-shop"], title="Village Shop"
    )
    await hass.async_block_till_done()
    await correct(hass, "soap", "Dairy and eggs", store="Village Shop")
    assert saved_section() == "other"


@pytest.mark.usefixtures("stores")
@pytest.mark.parametrize(
    ("language", "section", "store", "expected"),
    [
        ("en", "Dairy and eggs", "Corner Shpo", "There is no store named Corner Shpo."),
        (
            "sv",
            "Dairy and eggs",
            "Corner Shpo",
            "Det finns ingen butik som heter Corner Shpo.",
        ),
        (
            "en",
            "Diary",
            "Corner Shop",
            (
                "Corner Shop has no section named Diary. "
                "Choose one of these: Fruit and greens, Bakery, Dairy and eggs, Other, "
                "Not in this store."
            ),
        ),
        (
            "sv",
            "Mejeri",
            "Corner Shop",
            (
                "Corner Shop har ingen avdelning som heter Mejeri. "
                "Välj någon av dessa: Fruit and greens, Bakery, Dairy and eggs, "
                "Övrigt, Finns inte i butiken."
            ),
        ),
    ],
)
async def test_unknown_store_or_section_is_explained(
    hass: HomeAssistant, language: str, section: str, store: str, expected: str
) -> None:
    """The message names what is wrong, and which sections there are."""
    hass.config.language = language

    with pytest.raises(ServiceValidationError) as error:
        await correct(hass, "oat milk", section, store=store)

    assert await message(hass, error.value, language) == expected


@pytest.mark.usefixtures("stores")
async def test_a_product_is_needed(hass: HomeAssistant) -> None:
    """A template can turn out empty, and then there is nothing to remember."""
    with pytest.raises(probatio.Invalid):
        await correct(hass, " ", "Dairy and eggs")


async def test_corrections_saved_with_accents_are_still_found(
    hass: HomeAssistant, stores: ConfigEntry, hass_storage: dict[str, Any]
) -> None:
    """They were saved before some accents were ignored."""
    saved = hass_storage[DOMAIN]
    saved["minor_version"] = 1
    corner_shop = saved["data"]["stores"]["corner-shop"]
    corner_shop["corrections"]["crèmefraiche"] = "dairy"
    corner_shop["suggestions"]["purée"] = "produce"
    await restart(hass, stores)
    await add(hass, "candles", "puree", "creme fraiche", "bread")

    await sort(hass)

    assert await items(hass) == ["puree", "bread", "creme fraiche", "candles"]


async def test_corrections_saved_with_curly_apostrophes_are_still_found(
    hass: HomeAssistant, stores: ConfigEntry, hass_storage: dict[str, Any]
) -> None:
    """They were saved before the two kinds of apostrophes were the same."""
    saved = hass_storage[DOMAIN]
    saved["minor_version"] = 2
    corner_shop = saved["data"]["stores"]["corner-shop"]
    corner_shop["corrections"]["goat\N{RIGHT SINGLE QUOTATION MARK}scheese"] = "dairy"
    await restart(hass, stores)
    await add(hass, "candles", "goat's cheese", "bread")

    await sort(hass)

    assert await items(hass) == ["bread", "goat's cheese", "candles"]
