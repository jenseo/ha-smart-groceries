"""Sorting a list without naming a store."""

from types import MappingProxyType
from typing import TYPE_CHECKING, Any

import pytest
from homeassistant.config_entries import ConfigSubentry
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.translation import async_get_translations
from homeassistant.setup import async_setup_component

from custom_components.smart_groceries.const import DOMAIN
from custom_components.smart_groceries.storage import DATA_KNOWLEDGE

from .helpers import LIST, OTHER_LIST, add, items, sort

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant


async def message(
    hass: HomeAssistant, error: ServiceValidationError, language: str
) -> str:
    """Return an error as it is shown in a language."""
    texts = await async_get_translations(hass, language, "exceptions", [DOMAIN])
    text = texts[f"component.{DOMAIN}.exceptions.{error.translation_key}.message"]
    return text.format(**error.translation_placeholders)


async def restart(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Start Smart Groceries again with only what is on disk."""
    await hass.config_entries.async_unload(entry.entry_id)
    hass.config.components.remove(DOMAIN)
    del hass.data[DATA_KNOWLEDGE]
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()


@pytest.mark.usefixtures("stores")
async def test_the_store_last_sorted_for_is_used(hass: HomeAssistant) -> None:
    """Naming a store once is enough, until another one is named."""
    await add(hass, "milk", "bread", "apples", "candles")

    await sort(hass, store="Corner Shop")
    await add(hass, "bananas")
    await sort(hass, store=None)

    assert await items(hass) == ["apples", "bananas", "bread", "milk", "candles"]

    await sort(hass, store="Market")
    await add(hass, "aluminium foil")
    await sort(hass, store=None)

    assert await items(hass) == [
        "aluminium foil",
        "apples",
        "bananas",
        "bread",
        "candles",
        "milk",
    ]


async def test_the_only_store_does_not_have_to_be_named(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """There is nothing to choose between, so it works the first time."""
    hass.config_entries.async_remove_subentry(stores, "market")
    await add(hass, "milk", "bread", "apples")

    await sort(hass, store=None)

    assert await items(hass) == ["apples", "bread", "milk"]


@pytest.mark.usefixtures("stores")
@pytest.mark.parametrize(
    ("language", "expected"),
    [
        (
            "en",
            "Choose which store to sort todo.groceries for: Corner Shop, Market.",
        ),
        (
            "sv",
            "Välj vilken butik todo.groceries ska sorteras för: Corner Shop, Market.",
        ),
    ],
)
async def test_a_store_has_to_be_chosen_the_first_time(
    hass: HomeAssistant, language: str, expected: str
) -> None:
    """With several stores we do not guess. The list is left as it was."""
    await add(hass, "milk", "apples")

    with pytest.raises(ServiceValidationError) as error:
        await sort(hass, store=None)

    assert await message(hass, error.value, language) == expected
    assert await items(hass) == ["milk", "apples"]


async def test_having_no_stores_is_explained(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """There is nothing to choose, so the user is told to add a store."""
    for store_id in ("corner-shop", "market"):
        hass.config_entries.async_remove_subentry(stores, store_id)
    await add(hass, "milk")

    with pytest.raises(ServiceValidationError, match="Add a store"):
        await sort(hass, store=None)


@pytest.mark.usefixtures("stores", "other_list")
async def test_lists_have_their_own_current_store(hass: HomeAssistant) -> None:
    """Sorting one list does not change the store of another."""
    await sort(hass, store="Corner Shop")
    await sort(hass, store="Market", entity_id=OTHER_LIST)
    for entity_id in (LIST, OTHER_LIST):
        await add(hass, "milk", "bread", "candles", entity_id=entity_id)

        await sort(hass, store=None, entity_id=entity_id)

    assert await items(hass) == ["bread", "milk", "candles"]
    assert await items(hass, entity_id=OTHER_LIST) == ["bread", "candles", "milk"]


async def test_the_current_store_survives_a_restart(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """It is saved as soon as the list has been sorted."""
    await sort(hass, store="Corner Shop")
    await add(hass, "candles", "milk")

    await restart(hass, stores)
    await sort(hass, store=None)

    assert await items(hass) == ["milk", "candles"]


async def test_the_current_store_survives_new_names(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """Both the store and the list can be renamed."""
    await sort(hass, store="Corner Shop")
    await add(hass, "candles", "milk")

    hass.config_entries.async_update_subentry(
        stores, stores.subentries["corner-shop"], title="Village Shop"
    )
    er.async_get(hass).async_update_entity(LIST, new_entity_id="todo.weekly_shop")
    await hass.async_block_till_done()
    await sort(hass, store=None, entity_id="todo.weekly_shop")

    assert await items(hass, entity_id="todo.weekly_shop") == ["milk", "candles"]


@pytest.mark.usefixtures("other_list")
async def test_a_removed_store_is_no_longer_current(
    hass: HomeAssistant, stores: ConfigEntry, hass_storage: dict[str, Any]
) -> None:
    """The user has to choose again, but only for lists that used that store."""
    hass.config_entries.async_add_subentry(
        stores,
        ConfigSubentry(
            data=MappingProxyType({"sections": []}),
            subentry_type="store",
            title="Bakery",
            unique_id=None,
        ),
    )
    await sort(hass, store="Corner Shop")
    await sort(hass, store="Market", entity_id=OTHER_LIST)

    hass.config_entries.async_remove_subentry(stores, "corner-shop")
    await hass.async_block_till_done()

    with pytest.raises(ServiceValidationError, match="for: Market, Bakery"):
        await sort(hass, store=None)
    await sort(hass, store=None, entity_id=OTHER_LIST)
    current_stores = hass_storage[DOMAIN]["data"]["current_stores"]
    assert list(current_stores.values()) == ["market"]


@pytest.mark.usefixtures("stores")
async def test_an_empty_store_counts_as_none(hass: HomeAssistant) -> None:
    """The field can be cleared instead of removed, and templates can be empty."""
    await sort(hass, store="Corner Shop")
    await add(hass, "candles", "milk")

    await sort(hass, store="")

    assert await items(hass) == ["milk", "candles"]
